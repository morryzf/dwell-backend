import SwiftUI

// MARK: - 读一篇

/// 一篇故事：版头、标题、纸条、朗读条、正文。写着的时候每秒来看一次（字一段段出来），
/// 版头画着的时候几秒看一次。正在读的那段淡淡染一层粉；长按一段从那里读。
struct BedtimeStoryView: View {
    let storyID: String
    @Binding var path: [BedtimeRoute]
    @ObservedObject private var player = StoryPlayer.shared
    @Environment(\.dismiss) private var dismiss
    @State private var story: Story?
    @State private var failed: String?
    @State private var retrying = false
    @State private var pressing = -1

    @State private var bookImage: UIImage?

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
                guard let story, story.isBusy || story.isPainting else { break }
                try? await Task.sleep(nanoseconds: story.isBusy ? 1_000_000_000 : 3_000_000_000)
            }
        }
        .task(id: story.map { "\($0.artVersion)|\($0.isPainting)|\($0.status)" } ?? "") {
            guard let story, story.status == "done" else { return }
            if let image = await BedtimeHeadpiece.fetch(story) { bookImage = image }
        }
    }

    // MARK: 写完了：一本书

    private func book(_ story: Story) -> some View {
        GeometryReader { geo in
            let safe = geo.safeAreaInsets
            ZStack {
                StoryBookView(
                    story: story,
                    header: header(story),
                    insets: UIEdgeInsets(top: safe.top + 52, left: 0, bottom: safe.bottom + 92, right: 0),
                    readingPara: player.isCurrent(story.id) ? player.para : -1,
                    readingFraction: player.isCurrent(story.id) ? player.paraFraction : 0,
                    onLongPress: { para in Task { await player.start(story, from: para) } }
                )
                .ignoresSafeArea()
                VStack(spacing: 0) {
                    topBar
                    Spacer()
                    playerBar(story)
                        .padding(.horizontal, 16)
                        .padding(.bottom, 8)
                }
            }
        }
    }

    private func header(_ story: Story) -> StoryBookHeader {
        let showImage = story.artVersion > 0 && (story.isPainting || story.artStatus == "done")
        var caption = story.isPainting ? story.artProgressText : (story.artStatus == "done" ? story.artNote : "")
        if !story.artError.isEmpty {
            caption += (caption.isEmpty ? "" : "\n") + (story.artStatus == "error" ? "版头没画成：" : "") + story.artError
        }
        return StoryBookHeader(
            image: showImage ? bookImage : nil,
            imageDimmed: story.isPainting,
            caption: caption,
            title: story.title.isEmpty ? "没有标题" : story.title,
            subtitle: subtitle(story),
            slip: story.slipText.isEmpty ? "箱子空了，这篇是他自己挑的" : "纸条：" + story.slipText)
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
                    if story.status == "done" { playerBar(story).padding(.top, 16) }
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

    private func playerBar(_ story: Story) -> some View {
        let current = player.isCurrent(story.id)
        let icon = current && player.loading ? "ellipsis" : (current && player.playing ? "pause.fill" : "play.fill")
        return HStack(spacing: 12) {
            Button { player.toggle(story) } label: {
                Image(systemName: icon)
                    .font(.system(size: 16))
                    .foregroundStyle(Theme.background)
                    .frame(width: 42, height: 42)
                    .background(Circle().fill(Theme.text))
            }
            .buttonStyle(BedtimePressStyle())
            .accessibilityLabel(current && player.playing ? "暂停" : "朗读")
            VStack(alignment: .leading, spacing: 7) {
                Text(lineText(story, current: current))
                    .font(.system(size: 13).monospacedDigit())
                    .foregroundStyle(Theme.dim)
                GeometryReader { geo in
                    ZStack(alignment: .leading) {
                        Capsule().fill(Theme.dim.opacity(0.18))
                        Capsule().fill(Theme.accent)
                            .frame(width: geo.size.width * (current ? player.progress : 0))
                    }
                }
                .frame(height: 3)
            }
        }
        .padding(12)
        .background(RoundedRectangle(cornerRadius: 18, style: .continuous).fill(Theme.bubble))
    }

    private func lineText(_ story: Story, current: Bool) -> String {
        guard current else { return "朗读" }
        if player.loading && player.chunks == 0 { return "在念…" }
        let count = story.paragraphs.count
        if player.para >= 0 && count > 0 { return "读到第 \(player.para + 1) / \(count) 段" }
        return player.chunks > 1 ? "第 \(player.index + 1) / \(player.chunks) 部分" : "朗读"
    }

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

/// 右上角进来：版头（继续修改 / 重画）、这篇写的时候带了什么、删掉。
struct BedtimeStorySettings: View {
    let storyID: String
    @Binding var path: [BedtimeRoute]
    @Environment(\.dismiss) private var dismiss
    @State private var story: Story?
    @State private var wish = ""
    @State private var busy = false
    @State private var note: String?
    @State private var confirmDelete = false

    var body: some View {
        PageScaffold(title: story?.title.isEmpty == false ? story!.title : "这一篇", subtitle: "") {
            if let story {
                if story.status == "done" { headpiece(story) }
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
        .task {
            do { story = try await StoryAPI.story(storyID) } catch { note = error.localizedDescription }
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
