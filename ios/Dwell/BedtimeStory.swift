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
        .alert("Couldn't play", isPresented: Binding(get: { player.error != nil }, set: { if !$0 { player.error = nil } })) {
            Button("OK", role: .cancel) {}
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
            caption += (caption.isEmpty ? "" : "\n") + (story.artStatus == "error" ? "Headpiece failed: " : "") + story.artError
        }
        if story.isDrawingSpots {
            caption += (caption.isEmpty ? "" : "\n") + story.spotsProgressText
        }
        return StoryBookHeader(
            image: showImage ? bookImage : nil,
            imageDimmed: story.isPainting,
            caption: caption,
            title: story.title.isEmpty ? "Untitled" : story.title,
            subtitle: subtitle(story),
            slip: story.slipText.isEmpty ? "His own pick" : "Slip: " + story.slipText)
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
            .accessibilityLabel("Back")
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
                    Text(story.title.isEmpty ? (story.isBusy ? "Outlining…" : "Unfinished") : story.title)
                        .font(.system(size: 26, weight: .regular, design: .serif))
                        .foregroundStyle(Theme.text)
                    Text(subtitle(story))
                        .font(.system(size: 12.5))
                        .foregroundStyle(Theme.dim)
                        .padding(.top, 2)
                    Text(story.slipText.isEmpty ? "His own pick" : "Slip: " + story.slipText)
                        .font(.system(size: 13))
                        .foregroundStyle(Theme.dim)
                        .padding(.top, 12)
                    if story.status == "error" { errorBlock(story) }
                    bodyText(story).padding(.top, 22)
                } else {
                    Text(failed ?? "Opening…")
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
        [story.seriesText, StoryText.date(story.made), StoryText.language(story.language),
         StoryText.status[story.status] ?? ""]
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
            Text(story.error.isEmpty ? "Didn't finish" : story.error)
                .font(.system(size: 14))
                .foregroundStyle(Theme.dim)
            BedtimeButton(title: "Tell it again", kind: .primary, busy: retrying) {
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
            Text(story.status == "queued" ? "On his way…" : "Thinking it through…")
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
                .accessibilityLabel(story.headpiece.isEmpty ? "Headpiece" : story.headpiece)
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
                caption((story.artStatus == "error" ? "Headpiece failed: " : "") + story.artError)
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
        if artStatus == "queued" { return "Headpiece queued…" }
        if artStage == "reload" { return "Looking at the current one…" }
        if artRounds == 1 { return "Revising the headpiece…" }
        if let stage = StoryText.artStage[artStage], artRound > 0 {
            return "Painting the headpiece · draft \(artRound) / \(max(artRounds, 3)): \(stage)"
        }
        return "Painting the headpiece…"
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
    @State private var open: BedtimeChapter?
    var book = BookTone()

    var body: some View {
        BookPage(title: story.map { $0.title.isEmpty ? "Untitled" : $0.title } ?? "This Story", subtitle: "This Story") {
            if let story {
                let list = chapters(story)
                ForEach(list) { chapter in
                    BookChapterRow(numeral: chapter.numeral, title: chapter.title, summary: summary(chapter, story),
                                   last: chapter == list.last) { open = chapter }
                }
                if let note, open == nil { BookMeta(text: note, warn: true).padding(.top, 14) }
                VStack(spacing: 12) {
                    if story.status == "done" {
                        BookButton(title: "Continue this story") { path.append(.sequel(story.id)) }
                    }
                    BookButton(title: "Delete this story", kind: .danger) { confirmDelete = true }
                }
                .frame(width: 250)
                .frame(maxWidth: .infinity)
                .padding(.top, 38)
            } else {
                BookMeta(text: note ?? "…", warn: note != nil)
            }
        }
        .navigationDestination(item: $open) { chapter in
            BookPage(title: chapter.title, subtitle: "Chapter \(chapter.numeral) of this Story") {
                if let story { chapterBody(chapter, story) }
                if let note { BookMeta(text: note, warn: true).padding(.top, 14) }
            }
            .confirmationDialog("Delete this reading?",
                                isPresented: Binding(get: { dropping != nil }, set: { if !$0 { dropping = nil } }),
                                titleVisibility: .visible, presenting: dropping) { item in
                Button("Delete", role: .destructive) {
                    Task { await readingAction { try await StoryAPI.deleteReading(storyID, reading: item.id) } }
                }
            }
            .toolbar(.hidden, for: .navigationBar)
        }
        .confirmationDialog("Delete this story?", isPresented: $confirmDelete, titleVisibility: .visible) {
            Button("Delete", role: .destructive) { Task { await remove() } }
        }
        .task {
            do { story = try await StoryAPI.story(storyID) } catch { note = error.localizedDescription }
            if story?.status == "done", let fresh = try? await StoryAPI.readings(storyID) { take(fresh) }
        }
        .onChange(of: open) { _, _ in note = nil }
    }

    // MARK: 目录

    /// 没写完的只有 I；写完了四章都有（中文故事没有首字，Pictures 里就是版头和小物件）。
    private func chapters(_ story: Story) -> [BedtimeChapter] {
        story.status == "done" ? BedtimeChapter.allCases : [.telling]
    }

    private func summary(_ chapter: BedtimeChapter, _ story: Story) -> String {
        switch chapter {
        case .telling:
            let total = (story.report["total"] as? NSNumber)?.intValue ?? 0
            return ([story.minutes > 0 ? "\(story.minutes) min" : "", total > 0 ? "\(total.formatted()) tokens" : "",
                     StoryText.language(story.language)].filter { !$0.isEmpty }).joined(separator: " · ")
        case .pictures:
            let head = story.isPainting ? "Painting…" : story.artStatus.isEmpty ? "No headpiece" : "Headpiece"
            let drawn = story.spots.filter(\.drawn).count
            let spots = story.isDrawingSpots ? "drawing specimens…" : drawn == 0 ? "no specimens"
                : "\(drawn) specimen" + (drawn == 1 ? "" : "s")
            return head + " · " + spots
        case .marginalia:
            if story.isWritingNotes { return "Writing…" }
            let n = story.notes.count
            return n == 0 ? "None" : "\(n) note" + (n == 1 ? "" : "s")
        case .reading:
            guard let readings else { return "" }
            guard let on = readings.items.first(where: \.active) else { return "Not read yet" }
            var bits = [on.known ? (on.voiceName.isEmpty ? "Voice" : on.voiceName) : "Unknown settings"]
            if on.known, !on.tone.isEmpty { bits.append(StoryText.tone(on.tone).lowercased() + " narration") }
            if let mark = readings.noteItems.first(where: \.active), mark.known, !mark.tone.isEmpty {
                bits.append(StoryText.tone(mark.tone).lowercased() + " marginalia")
            }
            return bits.joined(separator: " · ")
        }
    }

    @ViewBuilder private func chapterBody(_ chapter: BedtimeChapter, _ story: Story) -> some View {
        switch chapter {
        case .telling:
            facts(story)
        case .pictures:
            headpiece(story)
            spots(story)
            // 首字只给英文故事选（中文照旧是粉底方框）。
            if story.language != "zh", let first = story.paragraphs.first?.first, first.isLetter || first.isNumber {
                BookHeading(text: "Initial")
                CapitalPicker(storyID: storyID, letter: String(first))
            }
        case .marginalia:
            notes(story)
        case .reading:
            readingChapter(story)
        }
    }

    /// 一段里的几个按钮：居中，一样宽。
    private func actions<Content: View>(@ViewBuilder _ content: () -> Content) -> some View {
        VStack(spacing: 10) { content() }
            .frame(width: 250)
            .frame(maxWidth: .infinity)
            .padding(.top, 6)
    }

    // MARK: IV. 朗读

    /// 正文和留言各存几份：点一份就播那份；再念一份旧的留着。
    /// 正文可以另选音色和语气；留言只选语气，声音跟正文在播的那份。
    @ViewBuilder private func readingChapter(_ story: Story) -> some View {
        if let readings {
            BookHeading(text: "Narration", top: 0)
            readingList(readings.items)
            BedtimeVoicePicker(voices: readings.voices, followName: readings.followVoiceName,
                               tagsSupported: readings.tagsSupported, taggerReady: readings.taggerReady,
                               voice: $pickVoice, bodyTone: $pickBody, noteTone: $pickNote, parts: .narration)
            actions {
                BookButton(title: readings.items.isEmpty ? "Read it like this" : "Read another", busy: busy) {
                    Task {
                        await readingAction {
                            try await StoryAPI.addReading(storyID, kind: "story", voice: pickVoice, tone: pickBody)
                        }
                    }
                }
            }
            if !story.notes.isEmpty {
                BookHeading(text: "Marginalia")
                readingList(readings.noteItems)
                BedtimeVoicePicker(voices: readings.voices, followName: readings.followVoiceName,
                                   tagsSupported: readings.tagsSupported, taggerReady: readings.taggerReady,
                                   voice: $pickVoice, bodyTone: $pickBody, noteTone: $pickNote, parts: .marginalia)
                actions {
                    BookButton(title: readings.noteItems.isEmpty ? "Read it like this" : "Read another", busy: busy) {
                        Task { await readingAction { try await StoryAPI.addReading(storyID, kind: "note", tone: pickNote) } }
                    }
                }
            }
        } else {
            BookMeta(text: "…")
        }
    }

    @ViewBuilder private func readingList(_ items: [StoryReading]) -> some View {
        if !items.isEmpty {
            VStack(spacing: 0) {
                ForEach(Array(items.reversed().enumerated()), id: \.element.id) { index, item in
                    readingRow(item)
                    if index < items.count - 1 { PenLine() }
                }
            }
            .padding(.bottom, 14)
        }
    }

    private func readingRow(_ item: StoryReading) -> some View {
        HStack(alignment: .firstTextBaseline, spacing: 10) {
            VStack(alignment: .leading, spacing: 2) {
                Text(item.known ? (item.voiceName.isEmpty ? "Voice" : item.voiceName) + " · "
                        + (item.modelName.isEmpty ? item.modelID : item.modelName) : "Unknown settings")
                    .font(BookFont.body(17))
                BookMeta(text: readingDetail(item)).padding(.top, -3)
            }
            Spacer(minLength: 8)
            PenTick(on: item.active)
            Button("Delete") { dropping = item }
                .font(BookFont.italic(14.5))
                .foregroundStyle(book.colors.dim)
                .buttonStyle(.plain)
                .padding(.leading, 4)
        }
        .padding(.vertical, 10)
        .contentShape(Rectangle())
        .onTapGesture {
            guard !item.active else { return }
            Task { await readingAction { try await StoryAPI.useReading(storyID, reading: item.id) } }
        }
        .accessibilityAddTraits(item.active ? .isSelected : [])
    }

    /// 语气 · 念好了多少（加语气的小模型、日期不摆）。
    private func readingDetail(_ item: StoryReading) -> String {
        var bits: [String] = []
        if item.known, !item.tone.isEmpty { bits.append(StoryText.tone(item.tone).lowercased()) }
        if item.kind == "note" {
            bits.append(item.notesDone >= item.notes ? "complete" : "\(item.notesDone)/\(item.notes) notes")
        } else {
            bits.append(item.done >= item.chunks ? "complete" : "\(item.done)/\(item.chunks) parts")
        }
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
        BookHeading(text: "Headpiece", top: 0, trailing: story.isPainting ? "Painting…" : "")
        if !story.isPainting {
            if story.artRevisable {
                BookTextField(placeholder: "What to change (optional)", text: $wish, lines: 2...6)
                    .padding(.bottom, 12)
            }
            actions {
                if story.artRevisable {
                    BookButton(title: "Keep revising", kind: .primary, busy: busy) { Task { await paint(revise: true) } }
                }
                BookButton(title: story.artStatus.isEmpty ? "Paint a headpiece" : "Repaint", busy: busy) {
                    Task { await paint(revise: false) }
                }
            }
        }
    }

    @ViewBuilder private func spots(_ story: Story) -> some View {
        BookHeading(text: "Specimens", trailing: story.isDrawingSpots ? "Drawing…" : "")
        if !story.isDrawingSpots {
            let names = story.spots.filter(\.drawn).map(\.name)
            if !names.isEmpty {
                Text(names.joined(separator: " · ")).font(BookFont.body(16.5)).foregroundStyle(book.colors.dim)
                    .padding(.bottom, 10)
            }
            actions {
                BookButton(title: story.spotsStatus.isEmpty ? "Draw specimens" : "Redraw", busy: busy) {
                    Task { await redrawSpots() }
                }
            }
        }
    }

    @ViewBuilder private func notes(_ story: Story) -> some View {
        BookHeading(text: "Marginalia", top: 0, trailing: story.isWritingNotes ? "Writing…" : "")
        if !story.isWritingNotes {
            if !story.notes.isEmpty {
                VStack(alignment: .leading, spacing: 8) {
                    ForEach(story.notes, id: \.index) { item in
                        HStack(alignment: .firstTextBaseline, spacing: 7) {
                            NoteStarMark().alignmentGuide(.firstTextBaseline) { $0[.bottom] - 2 }
                            Text(item.note)
                        }
                    }
                }
                .font(BookFont.body(16.5)).foregroundStyle(book.colors.dim).padding(.bottom, 10)
            } else if !story.notesError.isEmpty {
                BookMeta(text: story.notesError, warn: true).padding(.bottom, 10)
            }
            actions {
                BookButton(title: story.notes.isEmpty ? "Write marginalia" : "Rewrite", busy: busy) {
                    Task { await notesAction { try await StoryAPI.rewriteNotes(storyID) } }
                }
                if !story.notes.isEmpty {
                    BookButton(title: "No marginalia", busy: busy) {
                        Task { await notesAction { try await StoryAPI.clearNotes(storyID) } }
                    }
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
        let total = (story.report["total"] as? NSNumber)?.intValue ?? 0
        let budget = (story.report["budget"] as? NSNumber)?.intValue ?? 0
        if !chips.isEmpty || total > 0 || story.minutes > 0 {
            BookHeading(text: "As Told", top: 0)
            if !chips.isEmpty {
                BookField(label: "Context", stacked: true) {
                    Text(chips.map { key in
                        let recent = key == "recent" ? recentText(story.report) : ""
                        return StoryText.chipName(key) + (recent.isEmpty ? "" : " (\(recent))")
                    }.joined(separator: " · "))
                    .font(BookFont.body(17))
                }
            }
            if total > 0 {
                BookField(label: "Tokens") {
                    Text("\(total.formatted()) of \(budget.formatted())").font(BookFont.body(17).monospacedDigit())
                }
            }
            if story.minutes > 0 {
                BookField(label: "Length") { Text("\(story.minutes) minutes").font(BookFont.body(17)) }
            }
        }
    }

    private func recentText(_ report: [String: Any]) -> String {
        guard report["recent_total"] != nil else { return "" }
        let kept = (report["recent_kept"] as? NSNumber)?.intValue ?? 0
        let dropped = (report["recent_dropped"] as? NSNumber)?.intValue ?? 0
        return "\(kept)" + (dropped > 0 ? ", \(dropped) left out" : "")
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
