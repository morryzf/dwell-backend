import Foundation

/// 睡前故事的数据，接口跟网页同一套（/api/stories/…）。

enum StoryText {
    /// 上下文板块，顺序跟网页一样。
    static let chips: [(key: String, name: String)] = [
        ("voice", "指令"), ("summary", "摘要"), ("recent", "聊天记录"),
        ("memory", "记忆卡"), ("book", "书房"), ("previous", "连载"),
    ]
    static let languages: [(key: String, name: String)] = [("zh", "中文"), ("en", "English")]
    static let efforts: [(key: String, name: String)] = [
        ("low", "Low"), ("medium", "Medium"), ("high", "High"), ("xhigh", "Extra"), ("max", "Max"),
    ]
    static let status = ["queued": "排队中", "outlining": "正在构思", "writing": "正在写", "error": "没写成"]
    static let artStage = ["shape": "外形", "proof": "试看稿", "final": "成稿"]

    static func chipName(_ key: String) -> String { chips.first { $0.key == key }?.name ?? key }
    static func language(_ key: String) -> String { languages.first { $0.key == key }?.name ?? key }
    static func effort(_ key: String) -> String { efforts.first { $0.key == key }?.name ?? (key.isEmpty ? "High" : key) }

    static func date(_ ts: Double) -> String {
        let d = Date(timeIntervalSince1970: ts)
        let c = HomeClock.calendar
        return "\(c.component(.month, from: d))月\(c.component(.day, from: d))日"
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
    }

    static func == (a: Story, b: Story) -> Bool {
        a.id == b.id && a.title == b.title && a.status == b.status && a.body == b.body && a.artStatus == b.artStatus
            && a.artStage == b.artStage && a.artVersion == b.artVersion && a.artRound == b.artRound
            && a.artError == b.artError && a.artNote == b.artNote && a.artRevisable == b.artRevisable
            && a.spots == b.spots && a.spotsStatus == b.spotsStatus && a.spotsError == b.spotsError
            && a.notes == b.notes && a.notesStatus == b.notesStatus && a.notesError == b.notesError
    }

    var isBusy: Bool { ["queued", "outlining", "writing"].contains(status) }
    var isPainting: Bool { ["queued", "painting"].contains(artStatus) }
    var isDrawingSpots: Bool { ["queued", "picking", "drawing"].contains(spotsStatus) }
    var isWritingNotes: Bool { ["queued", "writing"].contains(notesStatus) }

    /// 小物件画着的时候，书的第一页图下面那一行（跟版头的那行接在一起）。
    var spotsProgressText: String {
        switch spotsStatus {
        case "queued": return "小物件排着队…"
        case "picking": return "他在挑要画的小物件…"
        case "drawing":
            if let now = spots.firstIndex(where: { $0.status == "drawing" }) {
                return "他在画小物件 · \(spots[now].name)（\(now + 1) / \(spots.count)）"
            }
            return "他在画小物件…"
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

struct StorySlip: Identifiable, Hashable {
    let id: String
    var text: String
    var language: String
    var context: StoryContext
    var pinned: Bool

    init(json: [String: Any]) {
        id = json["id"] as? String ?? ""
        text = json["text"] as? String ?? ""
        language = json["language"] as? String ?? "zh"
        context = StoryContext(json: json["context"] as? [String: Any])
        pinned = json["pinned"] as? Bool ?? false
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
        take(lists: json)
        chats = (json["chats"] as? [[String: Any]] ?? []).map {
            StoryChat(id: $0["id"] as? String ?? "", name: $0["name"] as? String ?? "对话",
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

    /// 一条留言的语音（用他的声音、加了语气）。
    static func noteAudio(_ id: String, index: Int) async throws -> Data {
        try await api.data("api/stories/\(id)/notes/\(index)/audio")
    }

    static func redrawSpots(_ id: String) async throws {
        _ = try await api.request("POST", "api/stories/\(id)/spots", body: [:])
    }

    static func slips(into config: inout StoryConfig) async throws -> [StorySlip] {
        let json = try await api.request("GET", "api/stories/slips")
        config.take(lists: json)
        return (json["items"] as? [[String: Any]] ?? []).map(StorySlip.init)
    }

    static func saveSlip(id: String?, text: String, language: String, context: StoryContext, pinned: Bool) async throws -> StorySlip {
        let body: [String: Any] = ["text": text, "language": language, "context": context.json, "pinned": pinned]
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
                        budget: Int? = nil, chatID: String? = nil) async throws -> StoryPreview {
        var body: [String: Any] = ["context": context.json, "language": language, "text": text]
        if let budget { body["budget"] = budget }
        if let chatID { body["chat_id"] = chatID }
        return StoryPreview(json: try await api.request("POST", "api/stories/preview", body: body))
    }

    static func studio() async throws -> (ready: Bool, fast: Bool, spots: Bool, missing: [String]) {
        let json = try await api.request("GET", "api/stories/studio")
        return (json["ready"] as? Bool ?? false, json["fast"] as? Bool ?? true, json["spots"] as? Bool ?? false,
                json["missing"] as? [String] ?? [])
    }

    /// 朗读分几段、每段管哪几个自然段（[[段号, 从第几个字, 多长], …]）。
    /// notes：念完第几段停下来念哪条留言（nil 是没有）。
    static func audioInfo(_ id: String) async throws -> (chunks: Int, chars: [Int], parts: [[[Int]]], notes: [Int?]) {
        let json = try await api.request("GET", "api/stories/\(id)/audio")
        let parts = (json["parts"] as? [[[NSNumber]]] ?? []).map { $0.map { $0.map(\.intValue) } }
        let notes = (json["notes"] as? [Any] ?? []).map { ($0 as? NSNumber)?.intValue }
        return ((json["chunks"] as? NSNumber)?.intValue ?? 0, (json["chars"] as? [NSNumber] ?? []).map(\.intValue), parts, notes)
    }

    static func audioChunk(_ id: String, index: Int) async throws -> Data {
        try await api.data("api/stories/\(id)/audio/\(index)")
    }
}
