import SwiftUI

// MARK: - 读一篇

/// 一篇故事：版头、标题、纸条、朗读条、正文。写着的时候每秒来看一次（字一段段出来），
/// 版头画着的时候几秒看一次。正在读的那段淡淡染一层粉；长按一段从那里读。
struct BedtimeStoryView: View {
    @AppStorage(ReadingSettingsSheet.appearanceKey) private var bookAppearance = "system"
    @Environment(\.colorScheme) private var scheme
    private var bookScheme: ColorScheme? {
        switch bookAppearance {
        case "light": return .light
        case "dark": return .dark
        default: return nil
        }
    }
    let storyID: String
    @Binding var path: [BedtimeRoute]
    @ObservedObject private var player = StoryPlayer.shared
    @ObservedObject private var capitals = CapitalStyles.shared
    @Environment(\.dismiss) private var dismiss
    @State private var story: Story?
    @State private var failed: String?
    @State private var retrying = false
    @State private var pressing = -1

    @State private var bookImage: UIImage?
    /// 小物件的图：第几件 → 昼、夜两张。
    @State private var spotImages: [Int: BookSpotImages] = [:]

    var body: some View {
        Group {
            if let story, story.status == "done" {
                book(story)
            } else {
                scroll
            }
        }
        .alert("没放出来", isPresented: Binding(get: { player.error != nil }, set: { if !$0 { player.error = nil } })) {
            Button("好", role: .cancel) {}
        } message: {
            Text(player.error ?? "")
        }
        .task(id: storyID) {
            while !Task.isCancelled {
                await load()
                guard let story, story.isBusy || story.isPainting || story.isDrawingSpots || story.isWritingNotes else { break }
                try? await Task.sleep(nanoseconds: story.isBusy ? 1_000_000_000 : 3_000_000_000)
            }
        }
        .task(id: story.map { "\($0.artVersion)|\($0.isPainting)|\($0.status)" } ?? "") {
            guard let story, story.status == "done" else { return }
            if let image = await BedtimeHeadpiece.fetch(story) { bookImage = image }
        }
        .task(id: story.map { $0.spots.map { "\($0.index):\($0.version)" }.joined(separator: ",") } ?? "") {
            guard let story, story.status == "done" else { return }
            await loadSpots(story)
        }
    }

    // MARK: 写完了：一本书

    /// 整屏都是书：点中间叫出 ✕ 和菜单，朗读是书上的悬浮球。
    private func book(_ story: Story) -> some View {
        GeometryReader { geo in
            StoryBookView(
                story: story,
                header: header(story),
                spots: bookSpots(story),
                capital: capitals.style(story.id),
                insets: UIEdgeInsets(top: geo.safeAreaInsets.top, left: 0, bottom: geo.safeAreaInsets.bottom, right: 0),
                readingPara: player.isCurrent(story.id) ? player.para : -1,
                readingFraction: player.isCurrent(story.id) ? player.paraFraction : 0,
                readingNote: player.isCurrent(story.id) ? player.note : -1,
                onLongPress: { para in Task { await player.start(story, from: para) } },
                onClose: { dismiss() },
                onSettings: { path.append(.storySettings(storyID)) }
            )
            .ignoresSafeArea()
            // 书的日 / 夜（菜单里那个按钮）：放在 SwiftUI 这层才压得过 app 整体的明暗设置。
            .environment(\.colorScheme, bookScheme ?? scheme)
        }
        .toolbar(.hidden, for: .navigationBar)
    }

    private func header(_ story: Story) -> StoryBookHeader {
        let showImage = story.artVersion > 0 && (story.isPainting || story.artStatus == "done")
        var caption = story.isPainting ? story.artProgressText : (story.artStatus == "done" ? story.artNote : "")
        if !story.artError.isEmpty {
            caption += (caption.isEmpty ? "" : "\n") + (story.artStatus == "error" ? "版头没画成：" : "") + story.artError
        }
        if story.isDrawingSpots {
            caption += (caption.isEmpty ? "" : "\n") + story.spotsProgressText
        }
        return StoryBookHeader(
            image: showImage ? bookImage : nil,
            imageDimmed: story.isPainting,
            caption: caption,
            title: story.title.isEmpty ? "没有标题" : story.title,
            subtitle: subtitle(story),
            slip: story.slipText.isEmpty ? "箱子空了，这篇是他自己挑的" : "纸条：" + story.slipText)
    }

    /// 画好、图也拿到了的那几件，交给书去排。
    private func bookSpots(_ story: Story) -> [BookSpot] {
        story.spots.compactMap { spot in
            guard spot.drawn, let images = spotImages[spot.index], images.version == spot.version else { return nil }
            return BookSpot(index: spot.index, version: spot.version, name: spot.name, para: spot.para, at: spot.at,
                            quote: spot.quote, size: CGSize(width: spot.width, height: spot.height), rows: spot.rows,
                            day: images.day, night: images.night)
        }
    }

    private func loadSpots(_ story: Story) async {
        for spot in story.spots where spot.drawn && spotImages[spot.index]?.version != spot.version {
            guard let dayData = try? await StoryAPI.spot(story.id, index: spot.index, version: spot.version, night: false),
                  let nightData = try? await StoryAPI.spot(story.id, index: spot.index, version: spot.version, night: true),
                  let day = UIImage(data: dayData), let night = UIImage(data: nightData) else { continue }
            spotImages[spot.index] = BookSpotImages(version: spot.version, day: day, night: night)
        }
    }

    private var topBar: some View {
        HStack {
            Button { dismiss() } label: {
                Image(systemName: "chevron.left")
                    .font(.system(size: 18, weight: .semibold))
                    .foregroundStyle(Theme.text)
                    .frame(width: 40, height: 40)
            }
            .accessibilityLabel("返回")
            Spacer()
            BedtimeCornerButton { path.append(.storySettings(storyID)) }
        }
        .padding(.horizontal, 12)
    }

    // MARK: 还在写：往下长

    private var scroll: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 0) {
                if let story {
                    BedtimeHeadpiece(story: story)
                    Text(story.title.isEmpty ? (story.isBusy ? "正在构思…" : "没写成的一篇") : story.title)
                        .font(.system(size: 26, weight: .regular, design: .serif))
                        .foregroundStyle(Theme.text)
                    Text(subtitle(story))
                        .font(.system(size: 12.5))
                        .foregroundStyle(Theme.dim)
                        .padding(.top, 2)
                    Text(story.slipText.isEmpty ? "箱子空了，这篇是他自己挑的" : "纸条：" + story.slipText)
                        .font(.system(size: 13))
                        .foregroundStyle(Theme.dim)
                        .padding(.top, 12)
                    if story.status == "error" { errorBlock(story) }
                    bodyText(story).padding(.top, 22)
                } else {
                    Text(failed ?? "翻到这一页…")
                        .font(.system(size: 14))
                        .foregroundStyle(Theme.dim)
                        .padding(.top, 40)
                }
            }
            .padding(.horizontal, 20)
            .padding(.bottom, 60)
        }
        .background(PaperBackground())
        .safeAreaInset(edge: .top, spacing: 0) { topBar }
    }

    private func subtitle(_ story: Story) -> String {
        [StoryText.date(story.made), StoryText.language(story.language), StoryText.status[story.status] ?? ""]
            .filter { !$0.isEmpty }.joined(separator: " · ")
    }

    private func load() async {
        do {
            let fresh = try await StoryAPI.story(storyID)
            if fresh != story { story = fresh }
            failed = nil
        } catch {
            failed = error.localizedDescription
        }
    }

    // MARK: 朗读条

    private func errorBlock(_ story: Story) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            Text(story.error.isEmpty ? "没写成" : story.error)
                .font(.system(size: 14))
                .foregroundStyle(Theme.dim)
            BedtimeButton(title: "再讲一次", kind: .primary, busy: retrying) {
                Task {
                    retrying = true
                    defer { retrying = false }
                    do {
                        try await StoryAPI.retry(story.id)
                        await load()
                    } catch {
                        failed = error.localizedDescription
                    }
                }
            }
        }
        .padding(.top, 18)
    }

    // MARK: 正文

    @ViewBuilder private func bodyText(_ story: Story) -> some View {
        let paragraphs = story.paragraphs
        if paragraphs.isEmpty && story.isBusy {
            Text(story.status == "queued" ? "他来了…" : "他在想这个故事讲什么、怎么收尾…")
                .font(.system(size: 14))
                .foregroundStyle(Theme.dim)
        } else {
            VStack(alignment: .leading, spacing: 10) {
                ForEach(Array(paragraphs.enumerated()), id: \.offset) { index, text in
                    paragraph(story, index: index, text: text,
                              last: index == paragraphs.count - 1 && story.isBusy)
                }
            }
        }
    }

    private func paragraph(_ story: Story, index: Int, text: String, last: Bool) -> some View {
        let reading = player.isCurrent(story.id) && player.para == index
        let held = pressing == index
        let fill = held ? Theme.accent.opacity(0.34) : (reading ? Theme.accent.opacity(0.22) : .clear)
        return Text(text + (last ? " ▍" : ""))
            .font(story.language == "zh" ? .system(size: 17) : .system(size: 17, design: .serif))
            .lineSpacing(story.language == "zh" ? 9 : 7)
            .foregroundStyle(Theme.text)
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(.horizontal, 8)
            .padding(.vertical, 4)
            .background(RoundedRectangle(cornerRadius: 10, style: .continuous).fill(fill))
            .padding(.horizontal, -8)
            .animation(held ? .linear(duration: 0.52) : .easeOut(duration: 0.42), value: fill)
            .contentShape(Rectangle())
            .onLongPressGesture(minimumDuration: 0.52, maximumDistance: 10) {
                guard story.status == "done" else { return }
                pressing = -1
                UIImpactFeedbackGenerator(style: .light).impactOccurred()
                Task { await player.start(story, from: index) }
            } onPressingChanged: { down in
                guard story.status == "done" else { return }
                pressing = down ? index : -1
            }
    }
}

// MARK: - 版头

/// 版头：画好了放成稿；画着的时候放草稿（还没有草稿就先放现在这张），下面一行画到第几稿。
struct BedtimeHeadpiece: View {
    let story: Story
    @State private var image: UIImage?
    @State private var loadedKey = ""

    private var key: String { "\(story.id)|\(story.artVersion)|\(story.isPainting)" }

    var body: some View {
        VStack(spacing: 8) {
            if story.artVersion > 0 && (story.isPainting || story.artStatus == "done") {
                Group {
                    if let image {
                        Image(uiImage: image)
                            .resizable()
                            .scaledToFit()
                            .opacity(story.isPainting ? 0.55 : 1)
                            .transition(.opacity)
                    } else {
                        Color.clear
                    }
                }
                .frame(maxWidth: .infinity)
                .frame(height: 170)
                .accessibilityLabel(story.headpiece.isEmpty ? "版头" : story.headpiece)
            } else if story.isPainting {
                Color.clear.frame(height: 40)
            }
            if story.isPainting {
                caption(progressText)
            } else if story.artStatus == "done" && !story.artNote.isEmpty {
                Text(story.artNote)
                    .font(.system(size: 14).italic())
                    .foregroundStyle(Theme.dim)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
            if !story.artError.isEmpty {
                caption((story.artStatus == "error" ? "版头没画成：" : "") + story.artError)
            }
        }
        .padding(.bottom, story.artVersion > 0 || story.isPainting || !story.artError.isEmpty ? 14 : 0)
        .task(id: key) { await load() }
    }

    private func caption(_ text: String) -> some View {
        Text(text)
            .font(.system(size: 12.5))
            .foregroundStyle(Theme.dim)
            .frame(maxWidth: .infinity)
            .multilineTextAlignment(.center)
    }

    private var progressText: String { story.artProgressText }

    private func load() async {
        guard story.artVersion > 0, loadedKey != key else { return }
        guard let fresh = await Self.fetch(story) else { return }
        withAnimation(.easeOut(duration: 0.3)) { image = fresh }
        loadedKey = key
    }

    /// 画着的时候取草稿（还没有草稿就取现在这张），画好了取成稿；成稿顺手给锁屏当封面。
    static func fetch(_ story: Story) async -> UIImage? {
        guard story.artVersion > 0 else { return nil }
        var data: Data?
        if story.isPainting {
            data = try? await StoryAPI.art(story.id, version: story.artVersion, draft: true)
        }
        if data == nil {
            data = try? await StoryAPI.art(story.id, version: story.artVersion, draft: false)
        }
        guard let data, let image = UIImage(data: data) else { return nil }
        if !story.isPainting { StoryPlayer.shared.setArtwork(image, for: story.id) }
        return image
    }
}

extension Story {
    /// 版头画着的时候，图下面那一行。
    var artProgressText: String {
        if artStatus == "queued" { return "版头排着队…" }
        if artStage == "reload" { return "他在看现在这张…" }
        if artRounds == 1 { return "他在改版头…" }
        if let stage = StoryText.artStage[artStage], artRound > 0 {
            return "他在画版头 · 第 \(artRound) / \(max(artRounds, 3)) 稿：\(stage)"
        }
        return "他在画版头…"
    }
}

// MARK: - 这一篇的设置

/// 右上角进来：版头（继续修改 / 重画）、小物件（重画）、这篇写的时候带了什么、删掉。
struct BedtimeStorySettings: View {
    let storyID: String
    @Binding var path: [BedtimeRoute]
    @Environment(\.dismiss) private var dismiss
    @State private var story: Story?
    @State private var wish = ""
    @State private var busy = false
    @State private var note: String?
    @State private var confirmDelete = false
    @State private var readings: StoryReadings?
    @State private var pickVoice = ""
    @State private var pickBody = "tags"
    @State private var pickNote = "tags"
    @State private var dropping: StoryReading?

    var body: some View {
        PageScaffold(title: story?.title.isEmpty == false ? story!.title : "这一篇", subtitle: "") {
            if let story {
                if story.status == "done" {
                    headpiece(story)
                    spots(story)
                    notes(story)
                    readingSection
                }
                // 首字只给英文故事选（中文照旧是粉底方框）。
                if story.language != "zh", let first = story.paragraphs.first?.first, first.isLetter || first.isNumber {
                    PageSection(text: "首字")
                    CapitalPicker(storyID: storyID, letter: String(first))
                }
                facts(story)
                if let note {
                    Text(note).font(.system(size: 13)).foregroundStyle(Color(hex: 0xC0392B)).padding(.top, 12)
                }
                BedtimeButton(title: "删掉这篇", kind: .danger) { confirmDelete = true }
                    .padding(.top, 38)
            } else {
                Text(note ?? "…").font(.system(size: 14)).foregroundStyle(Theme.dim).padding(.top, 20)
            }
        }
        .confirmationDialog("删掉这篇故事吗？", isPresented: $confirmDelete, titleVisibility: .visible) {
            Button("删掉", role: .destructive) { Task { await remove() } }
        }
        .confirmationDialog("删掉这份朗读吗？", isPresented: Binding(get: { dropping != nil }, set: { if !$0 { dropping = nil } }),
                            titleVisibility: .visible, presenting: dropping) { item in
            Button("删掉", role: .destructive) {
                Task { await readingAction { try await StoryAPI.deleteReading(storyID, reading: item.id) } }
            }
        }
        .task {
            do { story = try await StoryAPI.story(storyID) } catch { note = error.localizedDescription }
            if story?.status == "done", let fresh = try? await StoryAPI.readings(storyID) { take(fresh) }
        }
    }

    // MARK: 朗读

    /// 这篇的几份朗读：点一份就播那份；再念一份可以另选音色和语气，旧的留着。
    @ViewBuilder private var readingSection: some View {
        if let readings {
            PageSection(text: "朗读")
            if !readings.items.isEmpty {
                PageGroup {
                    ForEach(Array(readings.items.reversed().enumerated()), id: \.element.id) { index, item in
                        if index > 0 { PageDivider() }
                        readingRow(item)
                    }
                }
            }
            BedtimeVoicePicker(voices: readings.voices, followName: readings.followVoiceName,
                               tagsSupported: readings.tagsSupported, taggerReady: readings.taggerReady,
                               voice: $pickVoice, bodyTone: $pickBody, noteTone: $pickNote)
            BedtimeButton(title: readings.items.isEmpty ? "按这样念" : "再念一份", busy: busy) {
                Task {
                    await readingAction {
                        try await StoryAPI.addReading(storyID, voice: pickVoice, bodyTone: pickBody, noteTone: pickNote)
                    }
                }
            }
            .padding(.top, 10)
        }
    }

    private func readingRow(_ item: StoryReading) -> some View {
        PageRow {
            VStack(alignment: .leading, spacing: 2) {
                Text(item.known ? (item.voiceName.isEmpty ? "音色" : item.voiceName) + " · "
                        + (item.modelName.isEmpty ? item.modelID : item.modelName) : "设置不详")
                    .foregroundStyle(Theme.text)
                Text(readingDetail(item))
                    .font(.system(size: 12))
                    .foregroundStyle(Theme.dim)
                    .fixedSize(horizontal: false, vertical: true)
            }
            Spacer(minLength: 8)
            if item.active {
                Image(systemName: "checkmark").font(.system(size: 14, weight: .semibold)).foregroundStyle(Theme.send)
            }
            Button("删掉") { dropping = item }
                .font(.system(size: 13))
                .foregroundStyle(Theme.dim)
                .buttonStyle(.plain)
                .padding(.leading, 6)
        }
        .contentShape(Rectangle())
        .onTapGesture {
            guard !item.active else { return }
            Task { await readingAction { try await StoryAPI.useReading(storyID, reading: item.id) } }
        }
    }

    private func readingDetail(_ item: StoryReading) -> String {
        var bits: [String] = []
        if item.known {
            bits.append("正文" + item.bodyToneName)
            bits.append("留言" + item.noteToneName)
            if !item.tagModelName.isEmpty { bits.append(item.tagModelName) }
        }
        let day = Date(timeIntervalSince1970: item.made)
        let parts = Calendar.current.dateComponents([.month, .day], from: day)
        bits.append(String(format: "%d-%02d", parts.month ?? 0, parts.day ?? 0))
        bits.append(item.done >= item.chunks ? "念完了" : "念好 \(item.done)/\(item.chunks) 段")
        return bits.joined(separator: " · ")
    }

    private func take(_ fresh: StoryReadings) {
        let first = readings == nil
        readings = fresh
        if first {
            pickVoice = fresh.voice
            pickBody = fresh.bodyTone
            pickNote = fresh.noteTone
        }
    }

    /// 换了播哪份、再念一份、删掉一份：正在播这篇就先停下，下次播从新的那份开始。
    private func readingAction(_ work: () async throws -> StoryReadings) async {
        busy = true
        note = nil
        defer { busy = false }
        do {
            let fresh = try await work()
            if StoryPlayer.shared.isCurrent(storyID) { StoryPlayer.shared.stop() }
            take(fresh)
        } catch {
            note = error.localizedDescription
        }
    }

    @ViewBuilder private func headpiece(_ story: Story) -> some View {
        PageSection(text: "版头")
        if story.isPainting {
            Text("在画").font(.system(size: 14)).foregroundStyle(Theme.dim).padding(.horizontal, 4)
        } else {
            VStack(spacing: 8) {
                if story.artRevisable {
                    TextField("想改哪里（可以不写）", text: $wish, axis: .vertical)
                        .lineLimit(2...6)
                        .font(.system(size: 16))
                        .foregroundStyle(Theme.text)
                        .padding(.horizontal, 15)
                        .padding(.vertical, 13)
                        .background(RoundedRectangle(cornerRadius: 15, style: .continuous).fill(Theme.bubble))
                    BedtimeButton(title: "继续修改", kind: .primary, busy: busy) {
                        Task { await paint(revise: true) }
                    }
                }
                BedtimeButton(title: story.artStatus.isEmpty ? "画一张版头" : "重画版头", busy: busy) {
                    Task { await paint(revise: false) }
                }
            }
        }
    }

    @ViewBuilder private func spots(_ story: Story) -> some View {
        PageSection(text: "小物件")
        if story.isDrawingSpots {
            Text("在画").font(.system(size: 14)).foregroundStyle(Theme.dim).padding(.horizontal, 4)
        } else {
            let names = story.spots.filter(\.drawn).map(\.name)
            if !names.isEmpty {
                Text(names.joined(separator: " · "))
                    .font(.system(size: 14)).foregroundStyle(Theme.dim).padding(.horizontal, 4).padding(.bottom, 8)
            }
            BedtimeButton(title: story.spotsStatus.isEmpty ? "画小物件" : "重画小物件", busy: busy) {
                Task { await redrawSpots() }
            }
        }
    }

    @ViewBuilder private func notes(_ story: Story) -> some View {
        PageSection(text: "留言")
        if story.isWritingNotes {
            Text("在写").font(.system(size: 14)).foregroundStyle(Theme.dim).padding(.horizontal, 4)
        } else {
            if !story.notes.isEmpty {
                VStack(alignment: .leading, spacing: 6) {
                    ForEach(story.notes, id: \.index) { item in
                        HStack(alignment: .firstTextBaseline, spacing: 6) {
                            NoteStarMark().alignmentGuide(.firstTextBaseline) { $0[.bottom] - 2 }
                            Text(item.note)
                        }
                    }
                }
                .font(.system(size: 14)).foregroundStyle(Theme.dim).padding(.horizontal, 4).padding(.bottom, 8)
            } else if !story.notesError.isEmpty {
                Text(story.notesError)
                    .font(.system(size: 14)).foregroundStyle(Theme.dim).padding(.horizontal, 4).padding(.bottom, 8)
            }
            BedtimeButton(title: story.notes.isEmpty ? "写留言" : "重写留言", busy: busy) {
                Task { await notesAction { try await StoryAPI.rewriteNotes(storyID) } }
            }
            if !story.notes.isEmpty {
                BedtimeButton(title: "不要留言", busy: busy) {
                    Task { await notesAction { try await StoryAPI.clearNotes(storyID) } }
                }
            }
        }
    }

    private func notesAction(_ work: () async throws -> Void) async {
        busy = true
        note = nil
        defer { busy = false }
        do {
            try await work()
            dismiss()
        } catch {
            note = error.localizedDescription
        }
    }

    private func redrawSpots() async {
        busy = true
        note = nil
        defer { busy = false }
        do {
            try await StoryAPI.redrawSpots(storyID)
            dismiss()
        } catch {
            note = error.localizedDescription
        }
    }

    @ViewBuilder private func facts(_ story: Story) -> some View {
        let chips = story.report["chips"] as? [String] ?? []
        if !chips.isEmpty {
            PageSection(text: "上下文")
            PageGroup {
                ForEach(Array(chips.enumerated()), id: \.offset) { index, key in
                    if index > 0 { PageDivider() }
                    PageRow {
                        Text(StoryText.chipName(key)).foregroundStyle(Theme.text)
                        Spacer()
                        Text(key == "recent" ? recentText(story.report) : "")
                            .font(.system(size: 14).monospacedDigit())
                            .foregroundStyle(Theme.dim)
                    }
                }
            }
        }
        let total = (story.report["total"] as? NSNumber)?.intValue ?? 0
        let budget = (story.report["budget"] as? NSNumber)?.intValue ?? 0
        if total > 0 || story.minutes > 0 {
            PageSection(text: "写的时候")
            PageGroup {
                if total > 0 {
                    PageRow {
                        Text("Tokens").foregroundStyle(Theme.text)
                        Spacer()
                        Text("\(total.formatted()) / \(budget.formatted())")
                            .font(.system(size: 14).monospacedDigit()).foregroundStyle(Theme.dim)
                    }
                }
                if total > 0 && story.minutes > 0 { PageDivider() }
                if story.minutes > 0 {
                    PageRow {
                        Text("听多久").foregroundStyle(Theme.text)
                        Spacer()
                        Text("\(story.minutes) 分钟").font(.system(size: 14)).foregroundStyle(Theme.dim)
                    }
                }
            }
        }
    }

    private func recentText(_ report: [String: Any]) -> String {
        guard report["recent_total"] != nil else { return "" }
        let kept = (report["recent_kept"] as? NSNumber)?.intValue ?? 0
        let dropped = (report["recent_dropped"] as? NSNumber)?.intValue ?? 0
        return "\(kept) 条" + (dropped > 0 ? " · 省掉 \(dropped)" : "")
    }

    private func paint(revise: Bool) async {
        busy = true
        note = nil
        defer { busy = false }
        do {
            try await StoryAPI.paint(storyID, revise: revise, wish: wish.trimmingCharacters(in: .whitespacesAndNewlines))
            dismiss()
        } catch {
            note = error.localizedDescription
        }
    }

    private func remove() async {
        do {
            if StoryPlayer.shared.isCurrent(storyID) { StoryPlayer.shared.stop() }
            try await StoryAPI.delete(storyID)
            path = []
        } catch {
            note = error.localizedDescription
        }
    }
}
