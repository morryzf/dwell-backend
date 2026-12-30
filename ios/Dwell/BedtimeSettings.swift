import SwiftUI

/// 设置分成四章，默认设置、纸条都按这四章排：目录一页，点进去改一章。
enum BedtimeChapter: Int, CaseIterable, Identifiable, Hashable {
    case telling = 1, pictures, marginalia, reading

    var id: Int { rawValue }
    var numeral: String { ["I", "II", "III", "IV"][rawValue - 1] }
    var title: String { ["The Telling", "Pictures", "Marginalia", "Reading Aloud"][rawValue - 1] }

    /// 这一章管的那几项（默认设置里一章只存自己的这几项）。
    var keys: [String] {
        switch self {
        case .telling: return ["chat_id", "effort", "minutes", "budget", "language", "context"]
        case .pictures: return ["paint_rounds", "paint_provider_id", "paint_model_id", "paint_effort",
                                "spots_on", "spot_rounds", "spot_provider_id", "spot_model_id", "spot_effort"]
        case .marginalia: return ["notes_on", "note_provider_id", "note_model_id", "note_effort"]
        case .reading: return ["voice", "body_tone", "note_tone"]
        }
    }

    /// 目录里章名下面那一行：现在选的是什么。aloud 只有默认设置有。
    func summary(_ c: StoryConfig, aloud: Bool? = nil) -> String {
        switch self {
        case .telling:
            return [BedtimeSettingsForm.chatName(c), c.effort.isEmpty ? "As chat" : StoryText.effort(c.effort),
                    "\(c.minutes) min", StoryText.language(c.language)].joined(separator: " · ")
        case .pictures:
            return "Headpiece in \(c.paintRounds) drafts · specimens " + (c.spotsOn ? "on" : "off")
        case .marginalia:
            guard c.notesOn else { return "Not written" }
            return (aloud == true ? "Written · read aloud" : "Written")
                + (c.noteModelID.isEmpty ? "" : " · " + c.noteModelID)
        case .reading:
            return [BedtimeVoicePicker.voiceName(c.voice, voices: c.voices, follow: c.followVoiceName),
                    StoryText.tone(c.bodyTone).lowercased() + " narration",
                    StoryText.tone(c.noteTone).lowercased() + " marginalia"].joined(separator: " · ")
        }
    }
}

// MARK: - 默认设置：目录

/// 默认设置：一页目录，四章。新纸条先照这一套填，箱子空了的时候也照它。
struct BedtimeSettings: View {
    @EnvironmentObject private var store: BedtimeStore
    @AppStorage(StoryPlayer.notesAloudKey) private var notesAloud = true
    @State private var open: BedtimeChapter?
    @State private var failed = false

    static func fields(of c: StoryConfig) -> [String: Any] {
        c.settings.merging(["language": c.language, "context": c.context.json]) { a, _ in a }
    }

    var body: some View {
        BookPage(title: "Defaults", ornament: .headband) {
            if store.loaded {
                ForEach(BedtimeChapter.allCases) { chapter in
                    BookChapterRow(numeral: chapter.numeral, title: chapter.title,
                                   summary: chapter.summary(store.config, aloud: notesAloud),
                                   last: chapter == .reading) { open = chapter }
                }
            } else {
                BookMeta(text: failed ? "Couldn't load" : "…")
            }
        }
        .navigationDestination(item: $open) { chapter in
            BedtimeSettingsChapter(chapter: chapter)
                .toolbar(.hidden, for: .navigationBar)
        }
        .task {
            await store.reload()
            failed = !store.loaded
        }
    }
}

/// 默认设置的一章：改的先记在 draft 里，最下面 Save 只存这一章的那几项。
struct BedtimeSettingsChapter: View {
    let chapter: BedtimeChapter
    @EnvironmentObject private var store: BedtimeStore
    @AppStorage(StoryPlayer.notesAloudKey) private var notesAloud = true
    @State private var draft = StoryConfig()
    @State private var aloud = true
    @State private var ready = false
    @State private var note: String?
    @State private var budgetText = ""
    @State private var refresh = 0
    @State private var studio: (ready: Bool, fast: Bool, spots: Bool, missing: [String])?

    /// 这一章里跟存着的不一样的那几项。
    private var changes: [String: Any] {
        let now = BedtimeSettings.fields(of: draft), saved = BedtimeSettings.fields(of: store.config)
        var out: [String: Any] = [:]
        for key in chapter.keys where !NSDictionary(dictionary: [key: now[key]!]).isEqual(to: [key: saved[key]!]) {
            out[key] = now[key]
        }
        return out
    }

    private var dirty: Bool { ready && (!changes.isEmpty || (chapter == .marginalia && aloud != notesAloud)) }

    var body: some View {
        BookPage(title: chapter.title, subtitle: "Chapter \(chapter.numeral) of the Defaults") {
            if ready {
                if let note { BookMeta(text: note, warn: true).padding(.bottom, 14) }
                BedtimeSettingsForm(chapter: chapter, draft: $draft, budgetText: $budgetText, refresh: refresh,
                                    aloud: $aloud, studio: studio)
            }
        }
        .saveBar(dirty: dirty, saveTitle: "Save", english: true, save: save)
        .task {
            guard !ready else { return }
            store.config.context = store.config.tidied(store.config.context)
            draft = store.config
            aloud = notesAloud
            budgetText = String(store.config.budget)
            ready = store.loaded
            if chapter == .pictures { studio = try? await StoryAPI.studio() }
        }
    }

    private func save() async -> Bool {
        let patch = changes
        if draft.context["book"] && draft.context.bookID.isEmpty {
            note = "Pick a book for the Study"
            return false
        }
        do {
            if !patch.isEmpty {
                store.config = try await StoryAPI.saveSettings(patch)
            }
            if chapter == .marginalia { notesAloud = aloud }
            draft = store.config
            budgetText = String(store.config.budget)
            note = nil
            refresh += 1
            return true
        } catch {
            note = error.localizedDescription
            return false
        }
    }
}

// MARK: - 一章的表

/// 一章的表：默认设置和纸条共用。值在 draft 里，改了记回 draft；列表（聊天、模型、音色）也在 draft 里。
/// aloud 给了才有「Read aloud」（存在这台设备上，只在默认设置里）；studio 给了 Headpiece 下面写画室装没装好。
/// text 是纸条上写的字，算上下文要用。
struct BedtimeSettingsForm: View {
    let chapter: BedtimeChapter
    @Binding var draft: StoryConfig
    @Binding var budgetText: String
    var refresh = 0
    var aloud: Binding<Bool>? = nil
    var studio: (ready: Bool, fast: Bool, spots: Bool, missing: [String])? = nil
    var text = ""
    @Environment(\.colorScheme) private var scheme

    private var cfg: StoryConfig { draft }

    var body: some View {
        switch chapter {
        case .telling: telling
        case .pictures: pictures
        case .marginalia: marginalia
        case .reading:
            BedtimeVoicePicker(voices: cfg.voices, followName: cfg.followVoiceName, tagsSupported: cfg.tagsSupported,
                               taggerReady: cfg.taggerReady, voice: $draft.voice, bodyTone: $draft.bodyTone,
                               noteTone: $draft.noteTone)
        }
    }

    // MARK: I. The Telling

    @ViewBuilder private var telling: some View {
        BookField(label: "Chat", note: cfg.storyChat.map { chat in
            (chat.modelID.isEmpty ? "no model yet" : chat.modelID) + " · " + StoryText.effort(cfg.effort.isEmpty ? chat.effort : cfg.effort)
        } ?? "") {
            BookMenu(value: Self.chatName(cfg)) {
                let current = cfg.chats.first { $0.id == cfg.currentChatID }
                Button("Current chat" + (current.map { " · " + $0.name } ?? "")) { setChat("") }
                ForEach(cfg.chats) { chat in
                    Button(chat.name + (chat.archived ? " (archived)" : "")) { setChat(chat.id) }
                }
            }
        }
        BookField(label: "Effort") {
            BookPicker(options: [("", "As chat")] + StoryText.efforts.map { ($0.key, $0.name) }, selected: cfg.effort,
                       note: cfg.effort.isEmpty ? cfg.storyChat.map { "(\(StoryText.effort($0.effort)))" } ?? "" : "") {
                draft.effort = $0
            }
        }
        BookField(label: "Length", note: lengthText) {
            BookPicker(options: minuteChoices.map { ($0, "\($0) minutes") }, selected: cfg.minutes) { draft.minutes = $0 }
        }
        BookField(label: "Language") {
            BookChoices(options: StoryText.languages.map { ($0.key, $0.name) }, selected: cfg.language) {
                draft.language = $0
            }
        }
        BedtimeContextPicker(context: $draft.context, language: cfg.language, text: text, refresh: refresh,
                             budget: draft.budget, chatID: draft.chatID, minutes: draft.minutes) {
            budgetRow
        }
    }

    private var budgetRow: some View {
        BookField(label: "Budget", noteInset: 0) {
            HStack(alignment: .firstTextBaseline, spacing: 6) {
                BookPenIcon().alignmentGuide(.firstTextBaseline) { $0[.bottom] - 4 }
                TextField("", text: $budgetText)
                    .keyboardType(.numberPad)
                    .multilineTextAlignment(.trailing)
                    .font(BookFont.body(17.5).monospacedDigit())
                    .fixedSize()
                    .padding(.horizontal, 4)
                    .onChange(of: budgetText) { _, text in
                        if let value = Int(text.filter(\.isNumber)) { draft.budget = value }
                    }
                Text("tokens").font(BookFont.italic(14.5)).foregroundStyle(scheme.book.meta)
            }
        }
    }

    // MARK: II. Pictures

    @ViewBuilder private var pictures: some View {
        BookHeading(text: "Headpiece", top: 0,
                    trailing: studio.map { $0.ready ? "Studio ready" + ($0.fast ? "" : " · no C filter") + ($0.spots ? "" : " · no specimen")
                                                    : "Studio missing" } ?? "",
                    warn: studio?.ready == false)
        if let studio, !studio.ready {
            BookMeta(text: studio.missing.joined(separator: ", "), warn: true).padding(.top, -4).padding(.bottom, 4)
        }
        BookField(label: "Drafts",
                  note: cfg.paintRounds <= 3 ? "shape → proof → final" : "shape → proof ×\(cfg.paintRounds - 2) → final") {
            let low = cfg.paintRoundsRange.first ?? 3, high = cfg.paintRoundsRange.last ?? 6
            BookPicker(options: Array(low...max(low, high)).map { ($0, "\($0) drafts") }, selected: cfg.paintRounds) {
                draft.paintRounds = $0
            }
        }
        modelFields("paint", modelID: cfg.paintModelID, effort: cfg.paintEffort)

        BookHeading(text: "Specimens")
        BookTickRow(title: "Draw when written", on: cfg.spotsOn) { draft.spotsOn.toggle() }
        BookField(label: "Revisions") {
            let low = cfg.spotRoundsRange.first ?? 0, high = cfg.spotRoundsRange.last ?? 3
            BookPicker(options: Array(low...max(low, high)).map { ($0, $0 == 0 ? "None" : $0 == 1 ? "1 round" : "\($0) rounds") },
                       selected: cfg.spotRounds) { draft.spotRounds = $0 }
        }
        modelFields("spot", modelID: cfg.spotModelID, effort: cfg.spotEffort)
    }

    /// 画版头 / 小物件 / 写留言各自的模型和 effort；空着是跟写故事一样。prefix 是 paint、spot 或 note。
    @ViewBuilder private func modelFields(_ prefix: String, modelID: String, effort: String) -> some View {
        let same = "As story"
        let storyModel = cfg.storyChat.map { $0.modelID.isEmpty ? "" : "(\($0.modelID))" } ?? ""
        BookField(label: "Model") {
            BookMenu(value: modelID.isEmpty ? same : modelID, note: modelID.isEmpty ? storyModel : "") {
                Button(same + (storyModel.isEmpty ? "" : " " + storyModel)) { setModel(prefix, provider: "", model: "") }
                ForEach(providers, id: \.self) { provider in
                    Section(cfg.models.first { $0.providerID == provider }?.providerName ?? "") {
                        ForEach(cfg.models.filter { $0.providerID == provider }) { model in
                            Button(model.modelID) { setModel(prefix, provider: model.providerID, model: model.modelID) }
                        }
                    }
                }
            }
        }
        BookField(label: "Effort") {
            BookPicker(options: [("", same)] + StoryText.efforts.map { ($0.key, $0.name) }, selected: effort) { id in
                switch prefix {
                case "paint": draft.paintEffort = id
                case "note": draft.noteEffort = id
                default: draft.spotEffort = id
                }
            }
        }
    }

    // MARK: III. Marginalia

    @ViewBuilder private var marginalia: some View {
        BookTickRow(title: "Write when done", on: cfg.notesOn) { draft.notesOn.toggle() }
        if let aloud {
            BookTickRow(title: "Read aloud", on: aloud.wrappedValue) { aloud.wrappedValue.toggle() }
        }
        modelFields("note", modelID: cfg.noteModelID, effort: cfg.noteEffort)
    }

    // MARK: 小工具

    private var minuteChoices: [Int] {
        var out = [10, 15, 20, 25, 30]
        if !out.contains(cfg.minutes) { out.append(cfg.minutes); out.sort() }
        return out
    }

    private var providers: [String] {
        var seen: [String] = []
        for model in cfg.models where !seen.contains(model.providerID) { seen.append(model.providerID) }
        return seen
    }

    static func chatName(_ c: StoryConfig) -> String {
        if c.chatID.isEmpty { return "Current chat" }
        return c.chats.first { $0.id == c.chatID }?.name ?? "Deleted chat"
    }

    private var lengthText: String {
        let m = Double(cfg.minutes)
        let zh = Int(((cfg.pace["zh"] ?? 200) * m / 100).rounded()) * 100
        let en = Int(((cfg.pace["en"] ?? 133) * m / 100).rounded()) * 100
        return "about \(zh.formatted()) Chinese characters · \(en.formatted()) English words"
    }

    private func setChat(_ id: String) {
        draft.chatID = id
        draft.storyChatID = id.isEmpty ? draft.currentChatID : id
    }

    private func setModel(_ prefix: String, provider: String, model: String) {
        switch prefix {
        case "paint": draft.paintProviderID = provider; draft.paintModelID = model
        case "note": draft.noteProviderID = provider; draft.noteModelID = model
        default: draft.spotProviderID = provider; draft.spotModelID = model
        }
    }
}

// MARK: - 朗读

/// 朗读：音色（跟着语音服务，或音色库里固定一个）、正文和留言各加哪档语气。
/// 默认设置、纸条、本篇设置里「Read another」都用它。
struct BedtimeVoicePicker: View {
    let voices: [StoryVoice]
    let followName: String
    let tagsSupported: Bool
    let taggerReady: Bool
    @Binding var voice: String
    @Binding var bodyTone: String
    @Binding var noteTone: String
    /// 摆哪几项：默认设置和纸条三项都摆；本篇重念正文只要音色和正文语气，重念留言只要留言语气。
    var parts: Parts = .all

    enum Parts { case all, narration, marginalia }

    static func voiceName(_ voice: String, voices: [StoryVoice], follow: String) -> String {
        if voice.isEmpty { return follow.isEmpty ? "Voice service" : follow }
        return voices.first { $0.id == voice }?.name ?? "Missing voice"
    }

    var body: some View {
        if parts != .marginalia { voiceField }
        if parts != .marginalia { tone("Narration", $bodyTone) }
        if parts != .narration { tone("Marginalia", $noteTone) }
    }

    private var voiceField: some View {
        BookField(label: "Voice") {
            BookMenu(value: voice.isEmpty ? "As voice service" : Self.voiceName(voice, voices: voices, follow: followName),
                     note: voice.isEmpty && !followName.isEmpty ? "(\(followName))" : "") {
                Button("As voice service" + (followName.isEmpty ? "" : " (\(followName))")) { voice = "" }
                ForEach(voices) { item in
                    Button(item.name) { voice = item.id }
                }
            }
        }
    }

    @ViewBuilder private func tone(_ title: String, _ value: Binding<String>) -> some View {
        let hint = !tagsSupported ? "voice model ignores tags · read as written"
            : value.wrappedValue == "tags" && !taggerReady ? "no tagger model · read softly" : ""
        BookField(label: title, note: hint, noteInset: 0) {
            BookChoices(options: StoryText.tones.map { ($0.key, $0.name) }, selected: value.wrappedValue) {
                value.wrappedValue = $0
            }
        }
    }
}

// MARK: - 上下文

/// 带哪些上下文：每块一行，右边大约多少 tokens，带上的最右一个钢笔勾；指令一条一行缩进一级；
/// 书房勾上要挑一本书；最下面一道线，写合计。
struct BedtimeContextPicker<Budget: View>: View {
    @Binding var context: StoryContext
    let language: String
    var text = ""
    /// 预算或聊天换了，外面改这个数让它重算。
    var refresh = 0
    /// 设置页还没存的预算和聊天，带去一起算。
    var budget: Int? = nil
    var chatID: String? = nil
    var minutes: Int? = nil
    /// 标题下面、第一块上面：预算那一行。
    @ViewBuilder var budgetRow: Budget
    @EnvironmentObject private var store: BedtimeStore
    @Environment(\.colorScheme) private var scheme
    @State private var preview: StoryPreview?
    @State private var lastPicked: [String] = []

    private var instructions: [StoryInstruction] { store.config.instructions }

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            BookHeading(text: "Context", trailing: preview.map { _ in totalText } ?? "", warn: preview?.ok == false)
            budgetRow
            ForEach(StoryText.chips, id: \.key) { chip in
                BookTickRow(title: chip.name, detail: valueText(chip.key), on: context[chip.key]) {
                    set(chip.key, !context[chip.key])
                }
                if chip.key == "voice" { instructionRows }
                if chip.key == "book" && context["book"] { bookPicker }
            }
        }
        .task(id: previewKey) {
            try? await Task.sleep(nanoseconds: 250_000_000)
            guard !Task.isCancelled else { return }
            if let fresh = try? await StoryAPI.preview(context: context, language: language, text: text,
                                                       budget: budget, chatID: chatID, minutes: minutes) {
                preview = fresh
            }
        }
        .onAppear {
            lastPicked = picked()
            if lastPicked.isEmpty { lastPicked = valid(store.config.chatInstructionIDs) }
            if context["voice"] && picked().isEmpty { context["voice"] = false }
        }
    }

    private var previewKey: String {
        "\(context.hashValue)|\(language)|\(text.count)|\(refresh)|\(budget ?? 0)|\(chatID ?? "-")|\(minutes ?? 0)"
    }

    @ViewBuilder private var instructionRows: some View {
        if instructions.isEmpty {
            BookMeta(text: "no instructions yet").padding(.leading, 18).padding(.bottom, 6)
        }
        ForEach(instructions) { item in
            BookTickRow(title: item.name, on: context["voice"] && picked().contains(item.id), child: true) { flip(item.id) }
        }
    }

    private var bookPicker: some View {
        let book = store.config.books.first { $0.id == context.bookID }
        return BookMenu(value: book.map { "《\($0.title)》" } ?? (store.config.books.isEmpty ? "No books in the Study" : "Pick a book")) {
            ForEach(store.config.books) { book in
                Button("《\(book.title)》" + (book.author.isEmpty ? "" : " " + book.author)) { context.bookID = book.id }
            }
        }
        .padding(.leading, 18)
        .padding(.bottom, 8)
    }

    private func valid(_ ids: [String]) -> [String] {
        instructions.map(\.id).filter { ids.contains($0) }
    }

    private func picked() -> [String] {
        valid(context.instructionIDs ?? store.config.chatInstructionIDs)
    }

    private func set(_ key: String, _ on: Bool) {
        if key == "voice" {
            if on {
                if lastPicked.isEmpty { lastPicked = instructions.map(\.id) }
                context.instructionIDs = lastPicked
                context["voice"] = !lastPicked.isEmpty
            } else {
                context["voice"] = false
            }
            return
        }
        context[key] = on
    }

    private func flip(_ id: String) {
        let now = context["voice"] ? picked() : []
        let next = now.contains(id) ? now.filter { $0 != id } : valid(now + [id])
        context.instructionIDs = next
        context["voice"] = !next.isEmpty
        if !next.isEmpty { lastPicked = next }
    }

    private func valueText(_ key: String) -> String {
        guard context[key], let preview, let n = preview.parts[key] else { return "" }
        var out = "≈ " + n.formatted()
        if key == "recent" && preview.recentTotal > 0 { out += " · \(preview.recentKept)/\(preview.recentTotal)" }
        return out
    }

    private var totalText: String {
        guard let preview else { return " " }
        if !preview.ok { return preview.detail.isEmpty ? "can't estimate" : preview.detail }
        return "≈ \(preview.total.formatted()) of \(preview.budget.formatted()) tokens"
    }
}
