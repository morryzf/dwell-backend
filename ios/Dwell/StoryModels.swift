import Foundation

/// 睡前故事的数据，接口跟网页同一套（/api/stories/…）。

enum StoryText {
    /// 上下文板块，顺序跟网页一样。
    static let chips: [(key: String, name: String)] = [
        ("voice", "Instructions"), ("summary", "Summary"), ("recent", "Chat log"),
        ("memory", "Memory cards"), ("book", "Study"),
    ]
    /// 想听哪种：固定这一套，键跟服务器一样。
    static let tags: [(key: String, name: String)] = [
        ("fairy_tale", "Fairy tale"), ("myth", "Myth & legend"), ("fable", "Fable"), ("adventure", "Adventure"),
        ("mystery", "Mystery"), ("fantasy", "Fantasy"), ("scifi", "Sci-fi"), ("eerie", "Eerie"),
        ("romance", "Romance"), ("comedy", "Comedy"), ("slice", "Slice of life"), ("bittersweet", "Bittersweet"),
        ("us", "Us"),
    ]
    static func roman(_ n: Int) -> String {
        let all = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"]
        return n >= 0 && n < all.count ? all[n] : String(n)
    }
    static let languages: [(key: String, name: String)] = [("zh", "Chinese"), ("en", "English")]
    static let tones: [(key: String, name: String)] = [("tags", "Expressive"), ("soft", "Soft"), ("none", "Plain")]
    static let efforts: [(key: String, name: String)] = [
        ("low", "Low"), ("medium", "Medium"), ("high", "High"), ("xhigh", "Extra"), ("max", "Max"),
    ]
    static let status = ["queued": "Queued", "outlining": "Outlining", "writing": "Writing", "error": "Didn't finish"]
    static let artStage = ["shape": "shape", "proof": "proof", "final": "final"]

    static func chipName(_ key: String) -> String { chips.first { $0.key == key }?.name ?? key }
    static func language(_ key: String) -> String { languages.first { $0.key == key }?.name ?? key }
    static func effort(_ key: String) -> String { efforts.first { $0.key == key }?.name ?? (key.isEmpty ? "High" : key) }
    static func tone(_ key: String) -> String { tones.first { $0.key == key }?.name ?? key }

    static func date(_ ts: Double) -> String {
        let d = Date(timeIntervalSince1970: ts)
        let c = HomeClock.calendar
        let months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
        return months[c.component(.month, from: d) - 1] + " \(c.component(.day, from: d))"
    }
}

/// 这篇带哪些上下文。instructionIDs 是 nil：跟着聊天里挂着的那几条。
struct StoryContext: Hashable {
    var on: [String: Bool] = [:]
    var bookID = ""
    var instructionIDs: [String]?

    init() {}

    init(json: [String: Any]?) {
        let json = json ?? [:]
        for chip in StoryText.chips { on[chip.key] = json[chip.key] as? Bool ?? false }
        bookID = json["book_id"] as? String ?? ""
        instructionIDs = json["instruction_ids"] as? [String]
    }

    subscript(key: String) -> Bool {
        get { on[key] ?? false }
        set { on[key] = newValue }
    }

    var json: [String: Any] {
        var out: [String: Any] = [:]
        for chip in StoryText.chips { out[chip.key] = on[chip.key] ?? false }
        out["book_id"] = bookID
        if let instructionIDs { out["instruction_ids"] = instructionIDs } else { out["instruction_ids"] = NSNull() }
        return out
    }
}

/// 故事里的一件小物件：放在第几段第几个字，画好了有图的宽高和外形（每行左右边，0–1；空行是 nil）。
struct StorySpot: Identifiable, Equatable {
    var id: Int { index }
    let index: Int
    let name: String
    let quote: String
    let para: Int
    let at: Int
    let status: String
    let version: Int
    let width: Int
    let height: Int
    let rows: [ClosedRange<Double>?]

    init(json: [String: Any]) {
        index = (json["index"] as? NSNumber)?.intValue ?? 0
        name = json["name"] as? String ?? ""
        quote = json["quote"] as? String ?? ""
        para = (json["para"] as? NSNumber)?.intValue ?? 0
        at = (json["at"] as? NSNumber)?.intValue ?? 0
        status = json["status"] as? String ?? ""
        version = (json["version"] as? NSNumber)?.intValue ?? 0
        width = (json["width"] as? NSNumber)?.intValue ?? 0
        height = (json["height"] as? NSNumber)?.intValue ?? 0
        rows = (json["rows"] as? [Any] ?? []).map { row in
            guard let pair = row as? [NSNumber], pair.count == 2, pair[0].doubleValue <= pair[1].doubleValue else { return nil }
            return pair[0].doubleValue...pair[1].doubleValue
        }
    }

    var drawn: Bool { version > 0 && width > 0 && height > 0 }
}

/// 留言：他在这段第 at 个字后面停下来说的一两句。
struct StoryNote: Equatable, Hashable {
    let index: Int
    let note: String
    let para: Int
    let at: Int

    init(json: [String: Any]) {
        index = (json["index"] as? NSNumber)?.intValue ?? 0
        note = json["note"] as? String ?? ""
        para = (json["para"] as? NSNumber)?.intValue ?? 0
        at = (json["at"] as? NSNumber)?.intValue ?? 0
    }
}

struct Story: Identifiable, Equatable {
    let id: String
    var title: String
    var synopsis: String
    var language: String
    var status: String
    var error: String
    var body: String
    var headpiece: String
    var slipText: String
    var made: Double
    var minutes: Int
    var report: [String: Any]
    var artStatus: String
    var artStage: String
    var artError: String
    var artNote: String
    var artVersion: Int
    var artRound: Int
    var artRounds: Int
    var artRevisable: Bool
    var spots: [StorySpot]
    var spotsStatus: String
    var spotsError: String
    var notes: [StoryNote]
    var notesStatus: String
    var notesError: String
    var tags: [String]
    var seriesID: String
    var seriesTitle: String
    var part: Int
    var nights: Int
    var final: Bool

    init(json: [String: Any]) {
        id = json["id"] as? String ?? ""
        title = json["title"] as? String ?? ""
        synopsis = json["synopsis"] as? String ?? ""
        language = json["language"] as? String ?? "zh"
        status = json["status"] as? String ?? ""
        error = json["error"] as? String ?? ""
        body = json["body"] as? String ?? ""
        headpiece = json["headpiece"] as? String ?? ""
        slipText = json["slip_text"] as? String ?? ""
        made = (json["made"] as? NSNumber)?.doubleValue ?? 0
        minutes = (json["minutes"] as? NSNumber)?.intValue ?? 0
        report = json["report"] as? [String: Any] ?? [:]
        artStatus = json["art_status"] as? String ?? ""
        artStage = json["art_stage"] as? String ?? ""
        artError = json["art_error"] as? String ?? ""
        artNote = json["art_note"] as? String ?? ""
        artVersion = (json["art_version"] as? NSNumber)?.intValue ?? 0
        artRound = (json["art_round"] as? NSNumber)?.intValue ?? 0
        artRounds = (json["art_rounds"] as? NSNumber)?.intValue ?? 0
        artRevisable = json["art_revisable"] as? Bool ?? false
        spots = (json["spots"] as? [[String: Any]] ?? []).map(StorySpot.init)
        spotsStatus = json["spots_status"] as? String ?? ""
        spotsError = json["spots_error"] as? String ?? ""
        notes = (json["notes"] as? [[String: Any]] ?? []).map(StoryNote.init)
        notesStatus = json["notes_status"] as? String ?? ""
        notesError = json["notes_error"] as? String ?? ""
        tags = json["tags"] as? [String] ?? []
        seriesID = json["series_id"] as? String ?? ""
        seriesTitle = json["series_title"] as? String ?? ""
        part = (json["part"] as? NSNumber)?.intValue ?? 0
        nights = (json["nights"] as? NSNumber)?.intValue ?? 0
        final = json["final"] as? Bool ?? false
    }

    /// 长篇的第几夜：「系列名 · Part II」；第一夜只写「Part I」；不是长篇空着。
    var seriesText: String {
        guard !seriesID.isEmpty, part > 0 else { return "" }
        let numeral = "Part " + StoryText.roman(part)
        return part > 1 && !seriesTitle.isEmpty ? seriesTitle + " · " + numeral : numeral
    }

    static func == (a: Story, b: Story) -> Bool {
        a.id == b.id && a.title == b.title && a.status == b.status && a.body == b.body && a.artStatus == b.artStatus
            && a.artStage == b.artStage && a.artVersion == b.artVersion && a.artRound == b.artRound
            && a.artError == b.artError && a.artNote == b.artNote && a.artRevisable == b.artRevisable
            && a.spots == b.spots && a.spotsStatus == b.spotsStatus && a.spotsError == b.spotsError
            && a.notes == b.notes && a.notesStatus == b.notesStatus && a.notesError == b.notesError
            && a.tags == b.tags && a.seriesID == b.seriesID && a.part == b.part
    }

    var isBusy: Bool { ["queued", "outlining", "writing"].contains(status) }
    var isPainting: Bool { ["queued", "painting"].contains(artStatus) }
    var isDrawingSpots: Bool { ["queued", "picking", "drawing"].contains(spotsStatus) }
    var isWritingNotes: Bool { ["queued", "writing"].contains(notesStatus) }

    /// 小物件画着的时候，书的第一页图下面那一行（跟版头的那行接在一起）。
    var spotsProgressText: String {
        switch spotsStatus {
        case "queued": return "Specimens queued…"
        case "picking": return "Choosing specimens…"
        case "drawing":
            if let now = spots.firstIndex(where: { $0.status == "drawing" }) {
                return "Drawing specimens · \(spots[now].name) (\(now + 1) / \(spots.count))"
            }
            return "Drawing specimens…"
        default: return ""
        }
    }

    /// 跟服务器 stories.paragraphs 一样切：空行或换行分段，去掉空的。
    var paragraphs: [String] {
        body.components(separatedBy: "\n")
            .map { $0.trimmingCharacters(in: .whitespacesAndNewlines) }
            .filter { !$0.isEmpty }
    }
}

/// 纸条上的「想听哪种、长篇、接着讲」：tags 可以多选；serial 是长篇第一夜，nights 0 是不定；
/// continueID 是接着讲哪篇（接在那一串最后一夜后面），final 是这夜讲完。
struct StoryPlan: Equatable, Hashable {
    var tags: [String] = []
    var serial = false
    var nights = 0
    var continueID = ""
    var final = false

    init() {}

    init(json: [String: Any]?) {
        let json = json ?? [:]
        tags = json["tags"] as? [String] ?? []
        serial = json["serial"] as? Bool ?? false
        nights = (json["nights"] as? NSNumber)?.intValue ?? 0
        continueID = json["continue_id"] as? String ?? ""
        final = json["final"] as? Bool ?? false
    }

    var json: [String: Any] {
        ["tags": tags, "serial": serial, "nights": nights, "continue_id": continueID, "final": final]
    }

    /// 多选里点一下：有就去掉，没有就按固定那套的顺序加进去。
    mutating func toggle(tag: String) {
        if tags.contains(tag) { tags.removeAll { $0 == tag } }
        else { tags = StoryText.tags.map(\.key).filter { $0 == tag || tags.contains($0) } }
    }
}

struct StorySlip: Identifiable, Hashable {
    let id: String
    var text: String
    var language: String
    var context: StoryContext
    var pinned: Bool
    /// 纸条自己那一整套（StoryConfig.settingKeys 那几项）。
    var settings: [String: Any]
    var plan: StoryPlan

    init(json: [String: Any]) {
        id = json["id"] as? String ?? ""
        text = json["text"] as? String ?? ""
        language = json["language"] as? String ?? "zh"
        context = StoryContext(json: json["context"] as? [String: Any])
        pinned = json["pinned"] as? Bool ?? false
        settings = json["settings"] as? [String: Any] ?? [:]
        plan = StoryPlan(json: json["plan"] as? [String: Any])
    }

    static func == (a: StorySlip, b: StorySlip) -> Bool {
        a.id == b.id && a.text == b.text && a.language == b.language && a.context == b.context
            && a.pinned == b.pinned && a.plan == b.plan && NSDictionary(dictionary: a.settings).isEqual(to: b.settings)
    }

    func hash(into hasher: inout Hasher) {
        hasher.combine(id)
        hasher.combine(text)
        hasher.combine(pinned)
    }
}

struct StoryVoice: Identifiable, Equatable {
    let id: String
    let name: String
}

/// 一篇的一份朗读：念的时候用的是什么、念好了几段。正文（kind story）和留言（kind note）各是一串。
struct StoryReading: Identifiable, Equatable {
    let id: String
    var kind = "story"
    var tone = ""
    var notes = 0
    var notesDone = 0
    var known = true
    var voiceName = ""
    var modelID = ""
    var modelName = ""
    var bodyTone = ""
    var noteTone = ""
    var bodyToneName = ""
    var noteToneName = ""
    var tagModelName = ""
    var made: Double = 0
    var chunks = 0
    var done = 0
    var active = false

    init(json: [String: Any]) {
        id = json["id"] as? String ?? ""
        kind = json["kind"] as? String ?? "story"
        tone = json["tone"] as? String ?? ""
        notes = (json["notes"] as? NSNumber)?.intValue ?? 0
        notesDone = (json["notes_done"] as? NSNumber)?.intValue ?? 0
        known = json["known"] as? Bool ?? true
        voiceName = json["voice_name"] as? String ?? ""
        modelID = json["model_id"] as? String ?? ""
        modelName = json["model_name"] as? String ?? ""
        bodyTone = json["body_tone"] as? String ?? ""
        noteTone = json["note_tone"] as? String ?? ""
        bodyToneName = json["body_tone_name"] as? String ?? ""
        noteToneName = json["note_tone_name"] as? String ?? ""
        tagModelName = json["tag_model_name"] as? String ?? ""
        made = (json["made"] as? NSNumber)?.doubleValue ?? 0
        chunks = (json["chunks"] as? NSNumber)?.intValue ?? 0
        done = (json["done"] as? NSNumber)?.intValue ?? 0
        active = json["active"] as? Bool ?? false
    }
}

/// 本篇设置里的「朗读」：几份朗读，和再念一份时能选的音色、语气（照这篇的设置填好）。
struct StoryReadings {
    var items: [StoryReading] = []
    var active = ""
    var noteItems: [StoryReading] = []
    var noteActive = ""
    var voices: [StoryVoice] = []
    var followVoiceName = ""
    var tagsSupported = true
    var taggerReady = true
    var voice = ""
    var bodyTone = "tags"
    var noteTone = "tags"

    init() {}

    init(json: [String: Any]) {
        items = (json["items"] as? [[String: Any]] ?? []).map(StoryReading.init)
        active = json["active"] as? String ?? ""
        noteItems = (json["note_items"] as? [[String: Any]] ?? []).map(StoryReading.init)
        noteActive = json["note_active"] as? String ?? ""
        voices = StoryConfig.voiceList(json)
        followVoiceName = json["follow_voice_name"] as? String ?? ""
        tagsSupported = json["tags_supported"] as? Bool ?? true
        taggerReady = json["tagger_ready"] as? Bool ?? true
        let defaults = json["defaults"] as? [String: Any] ?? [:]
        voice = defaults["voice"] as? String ?? ""
        bodyTone = defaults["body_tone"] as? String ?? "tags"
        noteTone = defaults["note_tone"] as? String ?? "tags"
    }
}

struct StoryInstruction: Identifiable, Equatable {
    let id: String
    let name: String
    let preview: String
}

struct StoryBook: Identifiable, Equatable {
    let id: String
    let title: String
    let author: String
}

struct StoryChat: Identifiable, Equatable {
    let id: String
    let name: String
    let archived: Bool
    let modelID: String
    let effort: String
}

struct StoryModel: Identifiable, Equatable {
    var id: String { providerID + "\n" + modelID }
    let providerID: String
    let providerName: String
    let modelID: String
}

/// 默认设置那一页要的全部：/api/stories/settings 的回话。
struct StoryConfig {
    var language = "zh"
    var minutes = 15
    var budget = 24000
    var budgetRange = [12000, 80000]
    var pace: [String: Double] = ["zh": 200, "en": 133]
    var context = StoryContext()
    var chatID = ""
    var effort = ""
    var paintRounds = 3
    var paintRoundsRange = [3, 6]
    var paintProviderID = ""
    var paintModelID = ""
    var paintEffort = ""
    var spotsOn = true
    var notesOn = true
    var spotRounds = 1
    var spotRoundsRange = [0, 3]
    var spotProviderID = ""
    var spotModelID = ""
    var spotEffort = ""
    var noteProviderID = ""
    var noteModelID = ""
    var noteEffort = ""
    var voice = ""
    var bodyTone = "tags"
    var noteTone = "tags"
    var voices: [StoryVoice] = []
    var followVoiceName = ""
    var tagsSupported = true
    var taggerReady = true
    var books: [StoryBook] = []
    var instructions: [StoryInstruction] = []
    var chatInstructionIDs: [String] = []
    var chats: [StoryChat] = []
    var currentChatID = ""
    var storyChatID = ""
    var models: [StoryModel] = []

    init() {}

    init(json: [String: Any]) {
        language = json["language"] as? String ?? "zh"
        minutes = (json["minutes"] as? NSNumber)?.intValue ?? 15
        budget = (json["budget"] as? NSNumber)?.intValue ?? 24000
        budgetRange = (json["budget_range"] as? [NSNumber])?.map(\.intValue) ?? budgetRange
        if let raw = json["pace"] as? [String: NSNumber] { pace = raw.mapValues(\.doubleValue) }
        context = StoryContext(json: json["context"] as? [String: Any])
        chatID = json["chat_id"] as? String ?? ""
        effort = json["effort"] as? String ?? ""
        paintRounds = (json["paint_rounds"] as? NSNumber)?.intValue ?? 3
        paintRoundsRange = (json["paint_rounds_range"] as? [NSNumber])?.map(\.intValue) ?? paintRoundsRange
        paintProviderID = json["paint_provider_id"] as? String ?? ""
        paintModelID = json["paint_model_id"] as? String ?? ""
        paintEffort = json["paint_effort"] as? String ?? ""
        spotsOn = json["spots_on"] as? Bool ?? true
        notesOn = json["notes_on"] as? Bool ?? true
        spotRounds = (json["spot_rounds"] as? NSNumber)?.intValue ?? 1
        spotRoundsRange = (json["spot_rounds_range"] as? [NSNumber])?.map(\.intValue) ?? spotRoundsRange
        spotProviderID = json["spot_provider_id"] as? String ?? ""
        spotModelID = json["spot_model_id"] as? String ?? ""
        spotEffort = json["spot_effort"] as? String ?? ""
        noteProviderID = json["note_provider_id"] as? String ?? ""
        noteModelID = json["note_model_id"] as? String ?? ""
        noteEffort = json["note_effort"] as? String ?? ""
        voice = json["voice"] as? String ?? ""
        bodyTone = json["body_tone"] as? String ?? "tags"
        noteTone = json["note_tone"] as? String ?? "tags"
        voices = Self.voiceList(json)
        followVoiceName = json["follow_voice_name"] as? String ?? ""
        tagsSupported = json["tags_supported"] as? Bool ?? true
        taggerReady = json["tagger_ready"] as? Bool ?? true
        take(lists: json)
        chats = (json["chats"] as? [[String: Any]] ?? []).map {
            StoryChat(id: $0["id"] as? String ?? "", name: $0["name"] as? String ?? "Chat",
                      archived: $0["archived"] as? Bool ?? false, modelID: $0["model_id"] as? String ?? "",
                      effort: $0["effort"] as? String ?? "")
        }
        currentChatID = json["current_chat_id"] as? String ?? ""
        storyChatID = json["story_chat_id"] as? String ?? ""
        models = (json["models"] as? [[String: Any]] ?? []).map {
            StoryModel(providerID: $0["provider_id"] as? String ?? "", providerName: $0["provider_name"] as? String ?? "",
                       modelID: $0["model_id"] as? String ?? "")
        }
    }

    /// 书、指令库、聊天里挂着的指令：/slips 的回话也带这几样。
    mutating func take(lists json: [String: Any]) {
        if let raw = json["books"] as? [[String: Any]] {
            books = raw.map { StoryBook(id: $0["id"] as? String ?? "", title: $0["title"] as? String ?? "",
                                        author: $0["author"] as? String ?? "") }
        }
        if let raw = json["instructions"] as? [[String: Any]] {
            instructions = raw.map { StoryInstruction(id: $0["id"] as? String ?? "", name: $0["name"] as? String ?? "",
                                                      preview: $0["preview"] as? String ?? "") }
        }
        if let raw = json["chat_instruction_ids"] as? [String] { chatInstructionIDs = raw }
    }

    var storyChat: StoryChat? { chats.first { $0.id == storyChatID } }

    static func voiceList(_ json: [String: Any]) -> [StoryVoice] {
        (json["voices"] as? [[String: Any]] ?? []).map {
            StoryVoice(id: $0["id"] as? String ?? "", name: $0["name"] as? String ?? "")
        }
    }

    /// 纸条和每篇故事自己也带一份的那几项（语言和上下文另算）。
    static let settingKeys = ["chat_id", "effort", "minutes", "budget", "paint_rounds", "paint_provider_id",
                              "paint_model_id", "paint_effort", "spots_on", "notes_on", "spot_rounds",
                              "spot_provider_id", "spot_model_id", "spot_effort", "note_provider_id", "note_model_id",
                              "note_effort", "voice", "body_tone", "note_tone"]

    var settings: [String: Any] {
        ["chat_id": chatID, "effort": effort, "minutes": minutes, "budget": budget, "paint_rounds": paintRounds,
         "paint_provider_id": paintProviderID, "paint_model_id": paintModelID, "paint_effort": paintEffort,
         "spots_on": spotsOn, "notes_on": notesOn, "spot_rounds": spotRounds, "spot_provider_id": spotProviderID,
         "spot_model_id": spotModelID, "spot_effort": spotEffort, "note_provider_id": noteProviderID,
         "note_model_id": noteModelID, "note_effort": noteEffort, "voice": voice, "body_tone": bodyTone,
         "note_tone": noteTone]
    }

    /// 一张纸条存着的那套换进来（列表还是默认设置里的）。
    mutating func apply(settings json: [String: Any]) {
        if let v = json["chat_id"] as? String { chatID = v; storyChatID = v.isEmpty ? currentChatID : v }
        if let v = json["effort"] as? String { effort = v }
        if let v = json["minutes"] as? NSNumber { minutes = v.intValue }
        if let v = json["budget"] as? NSNumber { budget = v.intValue }
        if let v = json["paint_rounds"] as? NSNumber { paintRounds = v.intValue }
        if let v = json["paint_provider_id"] as? String { paintProviderID = v }
        if let v = json["paint_model_id"] as? String { paintModelID = v }
        if let v = json["paint_effort"] as? String { paintEffort = v }
        if let v = json["spots_on"] as? Bool { spotsOn = v }
        if let v = json["notes_on"] as? Bool { notesOn = v }
        if let v = json["spot_rounds"] as? NSNumber { spotRounds = v.intValue }
        if let v = json["spot_provider_id"] as? String { spotProviderID = v }
        if let v = json["spot_model_id"] as? String { spotModelID = v }
        if let v = json["spot_effort"] as? String { spotEffort = v }
        if let v = json["note_provider_id"] as? String { noteProviderID = v }
        if let v = json["note_model_id"] as? String { noteModelID = v }
        if let v = json["note_effort"] as? String { noteEffort = v }
        if let v = json["voice"] as? String { voice = v }
        if let v = json["body_tone"] as? String { bodyTone = v }
        if let v = json["note_tone"] as? String { noteTone = v }
    }

    /// 上下文开关里「指令」开着、却一条能用的指令都没挑时，当它关着（跟上下文开关打开时的处理一样），
    /// 免得一打开页面就像改过了。
    func tidied(_ context: StoryContext) -> StoryContext {
        var out = context
        let ids = context.instructionIDs ?? chatInstructionIDs
        if out["voice"] && !instructions.contains(where: { ids.contains($0.id) }) { out["voice"] = false }
        return out
    }
}

/// 上下文预览：每块大约多少 tokens、合计。
struct StoryPreview {
    var ok = true
    var detail = ""
    var parts: [String: Int] = [:]
    var total = 0
    var budget = 0
    var recentKept = 0
    var recentTotal = 0
    var recentDropped = 0

    init() {}

    init(json: [String: Any]) {
        ok = json["ok"] as? Bool ?? false
        detail = json["detail"] as? String ?? ""
        parts = (json["parts"] as? [String: NSNumber] ?? [:]).mapValues(\.intValue)
        total = (json["total"] as? NSNumber)?.intValue ?? 0
        budget = (json["budget"] as? NSNumber)?.intValue ?? 0
        recentKept = (json["recent_kept"] as? NSNumber)?.intValue ?? 0
        recentTotal = (json["recent_total"] as? NSNumber)?.intValue ?? 0
        recentDropped = (json["recent_dropped"] as? NSNumber)?.intValue ?? 0
    }
}

struct StoryHome {
    var items: [Story] = []
    var active: Story?
    var nextSlip: StorySlip?
    var slips = 0
}

enum StoryAPI {
    private static var api: API { API.shared }

    static func home() async throws -> StoryHome {
        let json = try await api.request("GET", "api/stories", remember: true)
        return home(json)
    }

    static func rememberedHome() -> StoryHome? {
        api.remembered("api/stories").map(home)
    }

    private static func home(_ json: [String: Any]) -> StoryHome {
        StoryHome(items: (json["items"] as? [[String: Any]] ?? []).map(Story.init),
                  active: (json["active"] as? [String: Any]).map(Story.init),
                  nextSlip: (json["next_slip"] as? [String: Any]).map(StorySlip.init),
                  slips: (json["slips"] as? NSNumber)?.intValue ?? 0)
    }

    static func story(_ id: String) async throws -> Story {
        Story(json: try await api.request("GET", "api/stories/\(id)")["item"] as? [String: Any] ?? [:])
    }

    static func tell(slipID: String = "") async throws -> Story {
        let json = try await api.request("POST", "api/stories/tell", body: slipID.isEmpty ? [:] : ["slip_id": slipID])
        return Story(json: json["item"] as? [String: Any] ?? [:])
    }

    static func retry(_ id: String) async throws {
        _ = try await api.request("POST", "api/stories/\(id)/retry", body: [:])
    }

    static func delete(_ id: String) async throws {
        _ = try await api.request("DELETE", "api/stories/\(id)")
    }

    static func paint(_ id: String, revise: Bool = false, wish: String = "") async throws {
        var body: [String: Any] = [:]
        if revise { body = ["revise": true, "wish": wish] }
        _ = try await api.request("POST", "api/stories/\(id)/paint", body: body)
    }

    static func art(_ id: String, version: Int, draft: Bool) async throws -> Data {
        var query = ["v": String(version)]
        if draft { query["draft"] = "1" }
        return try await api.data("api/stories/\(id)/art", query: query)
    }

    /// 一件小物件的图：day / night，透明底。地址带着版本号，换一版就是新地址。
    static func spot(_ id: String, index: Int, version: Int, night: Bool) async throws -> Data {
        try await api.data("api/stories/\(id)/spots/\(index)", query: ["v": String(version), "side": night ? "night" : "day"])
    }

    static func rewriteNotes(_ id: String) async throws {
        _ = try await api.request("POST", "api/stories/\(id)/notes", body: [:])
    }

    static func clearNotes(_ id: String) async throws {
        _ = try await api.request("DELETE", "api/stories/\(id)/notes")
    }

    /// 一条留言的语音（用他的声音、加了语气）。reading 空着是这篇在播的那份。
    static func noteAudio(_ id: String, index: Int, reading: String = "") async throws -> Data {
        try await api.data("api/stories/\(id)/notes/\(index)/audio", query: reading.isEmpty ? [:] : ["reading": reading])
    }

    static func redrawSpots(_ id: String) async throws {
        _ = try await api.request("POST", "api/stories/\(id)/spots", body: [:])
    }

    static func slips(into config: inout StoryConfig) async throws -> [StorySlip] {
        let json = try await api.request("GET", "api/stories/slips")
        config.take(lists: json)
        return (json["items"] as? [[String: Any]] ?? []).map(StorySlip.init)
    }

    static func saveSlip(id: String?, text: String, language: String, context: StoryContext, pinned: Bool,
                         settings: [String: Any], plan: StoryPlan) async throws -> StorySlip {
        let body: [String: Any] = ["text": text, "language": language, "context": context.json, "pinned": pinned,
                                   "settings": settings, "plan": plan.json]
        let json: [String: Any]
        if let id {
            json = try await api.request("PUT", "api/stories/slips/\(id)", body: body)
        } else {
            json = try await api.request("POST", "api/stories/slips", body: body)
        }
        return StorySlip(json: json["item"] as? [String: Any] ?? [:])
    }

    static func deleteSlip(_ id: String) async throws {
        _ = try await api.request("DELETE", "api/stories/slips/\(id)")
    }

    static func settings() async throws -> StoryConfig {
        StoryConfig(json: try await api.request("GET", "api/stories/settings"))
    }

    static func saveSettings(_ body: [String: Any]) async throws -> StoryConfig {
        StoryConfig(json: try await api.request("POST", "api/stories/settings", body: body))
    }

    static func preview(context: StoryContext, language: String, text: String,
                        budget: Int? = nil, chatID: String? = nil, minutes: Int? = nil) async throws -> StoryPreview {
        var body: [String: Any] = ["context": context.json, "language": language, "text": text]
        if let budget { body["budget"] = budget }
        if let minutes { body["minutes"] = minutes }
        if let chatID { body["chat_id"] = chatID }
        return StoryPreview(json: try await api.request("POST", "api/stories/preview", body: body))
    }

    static func studio() async throws -> (ready: Bool, fast: Bool, spots: Bool, missing: [String]) {
        let json = try await api.request("GET", "api/stories/studio")
        return (json["ready"] as? Bool ?? false, json["fast"] as? Bool ?? true, json["spots"] as? Bool ?? false,
                json["missing"] as? [String] ?? [])
    }

    /// 朗读分几段、每段管哪几个自然段（[[段号, 从第几个字, 多长], …]）。
    /// notes：念完第几段停下来念哪条留言（nil 是没有）。reading / noteReading：正文、留言各播哪份朗读。
    static func audioInfo(_ id: String) async throws -> (chunks: Int, chars: [Int], parts: [[[Int]]], notes: [Int?], reading: String,
                                                         noteReading: String) {
        let json = try await api.request("GET", "api/stories/\(id)/audio")
        let parts = (json["parts"] as? [[[NSNumber]]] ?? []).map { $0.map { $0.map(\.intValue) } }
        let notes = (json["notes"] as? [Any] ?? []).map { ($0 as? NSNumber)?.intValue }
        return ((json["chunks"] as? NSNumber)?.intValue ?? 0, (json["chars"] as? [NSNumber] ?? []).map(\.intValue), parts, notes,
                json["reading_id"] as? String ?? "", json["note_reading_id"] as? String ?? "")
    }

    static func audioChunk(_ id: String, index: Int, reading: String = "") async throws -> Data {
        try await api.data("api/stories/\(id)/audio/\(index)", query: reading.isEmpty ? [:] : ["reading": reading])
    }

    static func readings(_ id: String) async throws -> StoryReadings {
        StoryReadings(json: try await api.request("GET", "api/stories/\(id)/readings"))
    }

    /// 再念一份：只记下设置，播到哪段才念哪段。正文选音色和语气；留言只选语气，声音跟正文在播的那份。
    static func addReading(_ id: String, kind: String, voice: String = "", tone: String) async throws -> StoryReadings {
        var body: [String: Any] = ["kind": kind, "tone": tone]
        if kind == "story" { body["voice"] = voice }
        return StoryReadings(json: try await api.request("POST", "api/stories/\(id)/readings", body: body))
    }

    static func useReading(_ id: String, reading: String) async throws -> StoryReadings {
        StoryReadings(json: try await api.request("POST", "api/stories/\(id)/readings/\(reading)/use", body: [:]))
    }

    static func deleteReading(_ id: String, reading: String) async throws -> StoryReadings {
        StoryReadings(json: try await api.request("DELETE", "api/stories/\(id)/readings/\(reading)"))
    }
}
