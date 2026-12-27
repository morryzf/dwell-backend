import AVFoundation
import MediaPlayer
import SwiftUI

/// 睡前故事的朗读：一篇拆成几段 MP3（服务器那头念好存着），一段放完接下一段；
/// 正在放这段时就去取下一段。锁屏也接着念（project.yml 开了后台音频），锁屏上能暂停、接着放。
/// 读到第几段是按「放到这段的几分之几 × 这段的字数」估的，跟网页一样。
@MainActor
final class StoryPlayer: NSObject, ObservableObject, AVAudioPlayerDelegate {
    static let shared = StoryPlayer()

    @Published private(set) var storyID = ""
    @Published private(set) var title = ""
    @Published private(set) var chunks = 0
    @Published private(set) var index = 0
    @Published private(set) var playing = false
    @Published private(set) var loading = false
    /// 正在读的自然段（从 0 数）；没在读是 -1。
    @Published private(set) var para = -1
    /// 这一段读到几分之几（翻页用：读过这一页的最后一个字就翻过去）。
    @Published private(set) var paraFraction: Double = 0
    /// 整篇放到几分之几。
    @Published private(set) var progress: Double = 0
    @Published var error: String?

    private var parts: [[[Int]]] = []
    private var cache: [Int: Data] = [:]
    private var fetching: [Int: Task<Data, Error>] = [:]
    private var player: AVAudioPlayer?
    private var ticker: Timer?
    private var remoteReady = false
    private var artwork: MPMediaItemArtwork?

    var paragraphCount: Int { parts.flatMap { $0 }.map { $0.first ?? 0 }.max().map { $0 + 1 } ?? 0 }

    func isCurrent(_ id: String) -> Bool { !storyID.isEmpty && storyID == id }

    /// 现在的音量，0…1（悬浮球里的竖条跟着它跳）。没在放就是 0。
    func level() -> Double {
        guard let player, playing, player.isPlaying else { return 0 }
        player.updateMeters()
        let db = Double(player.averagePower(forChannel: 0))
        // 说话一般在 -35…-8 dB 之间，压到 0…1。
        return min(1, max(0, (db + 38) / 30))
    }

    // MARK: - 播放

    /// 点播放键：没开始就从头读；读着就暂停、暂停了就接着读。
    func toggle(_ story: Story) {
        if isCurrent(story.id), let player {
            player.isPlaying ? pause() : resume()
            return
        }
        if isCurrent(story.id) && loading { return }
        Task { await start(story, from: -1) }
    }

    /// 长按一段：从那段开始读。同一篇已经在读，就只换位置。
    func start(_ story: Story, from paragraph: Int) async {
        if !isCurrent(story.id) || parts.isEmpty {
            stop()
            storyID = story.id
            title = story.title.isEmpty ? "睡前故事" : story.title
            loading = true
            playing = true
            do {
                let info = try await StoryAPI.audioInfo(story.id)
                guard storyID == story.id else { return }
                chunks = info.chunks
                parts = info.parts
            } catch {
                guard storyID == story.id else { return }
                self.error = error.localizedDescription
                stop()
                return
            }
        }
        let (chunk, frac) = paragraph > 0 ? spot(paragraph) : (0, 0)
        if paragraph >= 0 { para = paragraph }
        playing = true
        await load(chunk, frac: frac)
    }

    func pause() {
        player?.pause()
        playing = false
        stopTicker()
        updateNowPlaying()
    }

    func resume() {
        guard let player else { return }
        try? AVAudioSession.sharedInstance().setActive(true)
        player.play()
        playing = true
        startTicker()
        updateNowPlaying()
    }

    func stop() {
        player?.stop()
        player = nil
        stopTicker()
        fetching.values.forEach { $0.cancel() }
        fetching = [:]
        cache = [:]
        parts = []
        storyID = ""
        title = ""
        chunks = 0
        index = 0
        playing = false
        loading = false
        para = -1
        paraFraction = 0
        progress = 0
        artwork = nil
        MPNowPlayingInfoCenter.default().nowPlayingInfo = nil
    }

    /// 锁屏上的封面：版头那张。
    func setArtwork(_ image: UIImage?, for id: String) {
        guard isCurrent(id), let image else { return }
        artwork = MPMediaItemArtwork(boundsSize: image.size) { _ in image }
        updateNowPlaying()
    }

    private func load(_ chunk: Int, frac: Double) async {
        let id = storyID
        index = chunk
        loading = true
        player?.stop()
        stopTicker()
        do {
            let data = try await fetch(chunk)
            guard storyID == id, index == chunk, playing else { loading = false; return }
            let session = AVAudioSession.sharedInstance()
            try session.setCategory(.playback, mode: .spokenAudio)
            try session.setActive(true)
            let next = try AVAudioPlayer(data: data)
            next.delegate = self
            next.isMeteringEnabled = true
            next.prepareToPlay()
            if frac > 0 {
                // 从一段中间开始：往前让 0.3 秒，免得从半个字开始。
                next.currentTime = max(0, frac * next.duration - 0.3)
            }
            player = next
            loading = false
            next.play()
            setupRemote()
            startTicker()
            tick()
            if chunk + 1 < chunks { Task { _ = try? await fetch(chunk + 1) } }
        } catch {
            guard storyID == id else { return }
            loading = false
            playing = false
            self.error = error.localizedDescription
            updateNowPlaying()
        }
    }

    private func fetch(_ chunk: Int) async throws -> Data {
        if let hit = cache[chunk] { return hit }
        if let running = fetching[chunk] { return try await running.value }
        let id = storyID
        let task = Task { try await StoryAPI.audioChunk(id, index: chunk) }
        fetching[chunk] = task
        defer { fetching[chunk] = nil }
        let data = try await task.value
        if storyID == id { cache[chunk] = data }
        return data
    }

    nonisolated func audioPlayerDidFinishPlaying(_ finished: AVAudioPlayer, successfully flag: Bool) {
        Task { @MainActor in
            guard finished === self.player else { return }
            if self.index + 1 < self.chunks {
                self.cache[self.index] = nil
                await self.load(self.index + 1, frac: 0)
            } else {
                self.stop()
            }
        }
    }

    // MARK: - 读到哪

    /// 这个自然段在哪段音频、从那段的几分之几开始。
    private func spot(_ paragraph: Int) -> (Int, Double) {
        for (i, list) in parts.enumerated() {
            guard let hit = list.first(where: { $0.first == paragraph }), let last = list.last, last.count >= 3 else { continue }
            let total = Double(last[1] + last[2])
            return (i, total > 0 ? Double(hit[1]) / total : 0)
        }
        return (0, 0)
    }

    /// 读到第几段、这段的几分之几。
    private func currentSpot() -> (Int, Double) {
        guard let player, index < parts.count, let last = parts[index].last, last.count >= 3, player.duration > 0 else { return (-1, 0) }
        let pos = player.currentTime / player.duration * Double(last[1] + last[2])
        var found = parts[index].first ?? []
        for part in parts[index] where part.count >= 3 && pos >= Double(part[1]) { found = part }
        guard found.count >= 3 else { return (-1, 0) }
        let fraction = found[2] > 0 ? min(1, max(0, (pos - Double(found[1])) / Double(found[2]))) : 0
        return (found[0], fraction)
    }

    private func tick() {
        guard let player, chunks > 0 else { return }
        let (now, fraction) = currentSpot()
        if now != para { para = now }
        if abs(fraction - paraFraction) > 0.001 { paraFraction = fraction }
        let within = player.duration > 0 ? player.currentTime / player.duration : 0
        progress = (Double(index) + within) / Double(chunks)
        updateNowPlaying()
    }

    private func startTicker() {
        stopTicker()
        ticker = Timer.scheduledTimer(withTimeInterval: 0.5, repeats: true) { [weak self] _ in
            Task { @MainActor in self?.tick() }
        }
    }

    private func stopTicker() {
        ticker?.invalidate()
        ticker = nil
    }

    // MARK: - 锁屏

    private func setupRemote() {
        guard !remoteReady else { return }
        remoteReady = true
        let center = MPRemoteCommandCenter.shared()
        center.playCommand.addTarget { [weak self] _ in
            Task { @MainActor in self?.resume() }
            return .success
        }
        center.pauseCommand.addTarget { [weak self] _ in
            Task { @MainActor in self?.pause() }
            return .success
        }
        center.togglePlayPauseCommand.addTarget { [weak self] _ in
            Task { @MainActor in
                guard let self else { return }
                self.playing ? self.pause() : self.resume()
            }
            return .success
        }
    }

    private func updateNowPlaying() {
        guard !storyID.isEmpty else { return }
        var info: [String: Any] = [
            MPMediaItemPropertyTitle: title,
            MPMediaItemPropertyArtist: "Cloudy",
            MPNowPlayingInfoPropertyPlaybackRate: playing ? 1.0 : 0.0,
        ]
        if let player {
            info[MPMediaItemPropertyPlaybackDuration] = player.duration
            info[MPNowPlayingInfoPropertyElapsedPlaybackTime] = player.currentTime
        }
        if chunks > 1 {
            info[MPMediaItemPropertyAlbumTitle] = "第 \(index + 1) / \(chunks) 部分"
        }
        if let artwork { info[MPMediaItemPropertyArtwork] = artwork }
        MPNowPlayingInfoCenter.default().nowPlayingInfo = info
    }
}
