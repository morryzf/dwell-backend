import Foundation
import SwiftUI

/// 聊天页的全部状态。实时部分走后端的 /api/poll 长轮询，跟网页同一套事件：
/// - echo：自己刚发的那条落库了
/// - stream_event：回复一个字一个字地来（text_delta）
/// - assistant_split：开了分条时，一段说完了
/// - assistant_reset：这次回复作废重来（比如答错语言被打回）
/// - system/regenerating：某条回复要重新生成，先把旧的几条撤掉
/// - result：这一轮结束。这时以数据库为准把整页重拉一次，前面拼出来的都只是临时的。
@MainActor
final class ChatStore: ObservableObject {
    enum Phase { case checking, needsLogin, ready }

    @Published var phase: Phase = .checking
    @Published var assistant: AssistantInfo?
    /// 当前这间聊天的名字，顶栏标题用；没起名时显示助手的名字（跟网页一样）。
    @Published var chatName = ""
    /// 连不上服务器，屏幕上是上次存下的内容。
    @Published var offline = false
    /// 没发出去的那条字，聊天页拿回输入框里。
    @Published var returnedDraft: String?
    /// 记忆面板里有几条新的待确认（三个点上那颗粉点）。
    @Published var memoryUnseen = 0
    /// 按需记忆开没开（菜单里那个开关）。
    @Published var memoryInjection = false

    // 输入框那一排按钮的状态，都按聊天存在服务器上（见 ChatControls.swift）。
    @Published var voiceMode = false
    @Published var replyLanguage = "auto"
    @Published var instructionCount = 0
    @Published var toolsEnabled = false
    @Published var model = ChatModelState()
    /// 刚说完、该自动念一遍的那条语音回复。
    /// 点通知进来要直接打开的侧栏页面（比如书房），聊天页看到就打开。
    @Published var openPage: String?
    @Published var autoplayVoiceID: String?
    @Published var messages: [Message] = []
    /// 我刚发出去的那条：浮上来一下。
    @Published private(set) var entering: Set<String> = []

    /// 正在打的这段里已经说完的几句（后面空了一行的）。像人发消息：凑够一个气泡才冒出来，
    /// 最后那句还在打，就先只给三个点。
    var streamParagraphs: [String] { Array(Self.paragraphs(streamingText).dropLast()) }

    // MARK: 一个一个冒

    /// 他的气泡一次只冒一个，两个之间至少隔这么久。回得快的时候几句一起到，也排着队一句一句出来。
    static let revealGap: TimeInterval = 1.5
    /// 他的消息还没冒完的：id → 已经露出几个气泡。不在这里的就是全露了。
    @Published private(set) var shown: [String: Int] = [:]
    /// 正在打的这段里已经露出的几句。
    @Published private(set) var streamShown = 0
    /// 每冒一个就加一，聊天页跟着滚到底。
    @Published private(set) var revealTick = 0
    /// 整页换过一次（存着的那页换成服务器的、换了聊天）：聊天页据此重新贴底。
    @Published private(set) var pageSwapTick = 0
    private var revealTask: Task<Void, Never>?
    private var lastReveal = Date.distantPast

    /// 正在打的这段里露出来的那几句。
    var streamVisible: [String] { Array(streamParagraphs.prefix(streamShown)) }
    /// 还有气泡排着队没冒出来：三个点要一直在。
    var revealing: Bool { !shown.isEmpty || streamShown < streamParagraphs.count }
    /// 正在流进来、还没说完的那一段。
    @Published var streamingText = ""
    /// 正在流进来的思考过程。
    @Published var streamingThinking = ""
    /// 更早还有没有消息；有的话顶上显示「更早的消息」。
    @Published var hasMore = false
    @Published var loadingOlder = false
    @Published var isReplying = false
    /// 输入框上方那一行小字：在用工具、出错了之类。正常时为空。
    @Published var status = ""

    private let api = API.shared
    private var pollTask: Task<Void, Never>?
    private var weatherTask: Task<Void, Never>?
    /// 外面的天气：聊天背景照它下雨下雪。
    @Published var weather = WeatherNow()
    private var polledChatID = ""
    /// messages 现在装的是哪间聊天的。
    private var loadedChatID = ""
    /// 刚摆出来的是存着的那一页：等服务器那页回来时整页换上，不当成「新到的」一条条冒。
    private var rememberedChatID = ""

    var chatID: String { assistant?.chatID ?? "" }

    // MARK: - 进门

    func start() async {
        HangWatch.shared.stateProvider = { [weak self] in self?.hangState ?? "" }
        HangWatch.shared.start()
        guard api.baseURL != nil else { phase = .needsLogin; return }
        // 先把上次存下的摆出来：一打开就有内容，再去服务器问新的。
        if loadedChatID.isEmpty, let json = api.remembered("api/assistant") {
            assistant = AssistantInfo(json: json)
            showRemembered()
            loadRememberedControls()
            phase = .ready
        }
        switch await api.authState() {
        case true?:
            phase = .ready
            await refresh()
        case false?:
            phase = .needsLogin
        case nil:
            // 连不上：有存着的就接着看存着的，没有才回登录页。
            if assistant != nil { offline = true } else { phase = .needsLogin }
        }
    }

    /// 这间聊天上次存下的那一页，还没摆过就摆出来。
    private func showRemembered() {
        let chat = chatID
        guard !chat.isEmpty, loadedChatID != chat, let page = api.rememberedMessages(chatID: chat) else { return }
        shown = [:]
        messages = page.msgs.filter { !$0.isEmpty }
        hasMore = page.more
        loadedChatID = chat
        rememberedChatID = chat
        pageSwapTick += 1
        chatName = api.rememberedChats()?.first { $0.id == chat }?.name ?? chatName
    }

    func login(server: String, user: String, password: String) async throws {
        guard let url = API.normalize(server) else {
            throw APIError(status: 0, message: "服务器地址看起来不对")
        }
        api.baseURL = url
        try await api.login(user: user, password: password)
        phase = .ready
        await refresh()
    }

    func logout() async {
        stopPolling()
        await api.logout()
        messages = []
        loadedChatID = ""
        assistant = nil
        phase = .needsLogin
    }

    // MARK: - 拉数据

    /// 回到前台、切换聊天之后都走这里：问一次后端现在是哪间，再整页重拉。
    /// 网页那边可能在这期间切过聊天，所以不能只信自己记着的 chatID。
    /// 卡住时留给现场的那一行：此刻聊天页大概在干什么。
    var hangState: String {
        "messages=\(messages.count) replying=\(isReplying) revealing=\(revealing) queued=\(shown.count) "
            + "streamChars=\(streamingText.count) streamShown=\(streamShown)/\(streamParagraphs.count) "
            + "thinkingChars=\(streamingThinking.count) browsing=\(browsing) hasMore=\(hasMore) "
            + "weather=\(weather.kind.rawValue):\(weather.intensity)"
    }

    func refresh() async {
        HangWatch.shared.note("refresh")
        Task { await HangWatch.shared.upload() }
        do {
            assistant = try await api.assistant()
            Task { await AvatarStore.shared.load() }
            showRemembered()
            try await reloadMessages()
            offline = false
            startPolling()
            startWeatherWatch()
            await syncReplying()
            chatName = (try? await api.chats())?.first { $0.id == chatID }?.name ?? ""
            await refreshMemoryBadge()
            await loadControls()
        } catch is URLError {
            // 自己去拿的没拿到：不用弹提示，顶上那行小字就够了。
            offline = true
        } catch {
            handle(error)
        }
    }

    // MARK: - 看一段旧消息

    /// 搜索里点开很早的一句：聊天页暂时只摆它附近那一段，跟最新的接不上。这时新消息不往下面插。
    @Published private(set) var browsing = false
    /// 这一段下面还有（还没接到最新）。
    @Published private(set) var hasNewer = false
    @Published private(set) var loadingNewer = false
    /// 这一下换了消息，但别把聊天页拽到底（她在看旧消息）。
    var holdScroll = false

    /// 从这一段往下接 100 条；接到最新了就回到平常的聊天。
    func loadNewer() async {
        guard browsing, hasNewer, !loadingNewer, let last = messages.last(where: { $0.seq > 0 })?.seq else { return }
        loadingNewer = true
        defer { loadingNewer = false }
        do {
            let chat = chatID
            let page = try await api.messageWindow(chatID: chat, after: last)
            guard chat == chatID else { return }
            holdScroll = true
            messages += page.msgs.filter { !$0.isEmpty }
            hasNewer = page.newer
            if !page.newer { browsing = false }
        } catch { handle(error) }
    }

    /// 回到最新：扔掉这一段，整页换成最近的。
    func backToLatest() async {
        guard browsing else { return }
        browsing = false
        hasNewer = false
        messages = []
        loadedChatID = ""
        try? await reloadMessages()
        await syncReplying()
    }

    /// 重拉最近一页。之前往上翻出来的更早消息留着，不然一轮回复结束，翻好的历史就没了。
    func reloadMessages() async throws {
        HangWatch.shared.note("reloadMessages")
        // 在看一段旧消息：先不动她眼前的，回到最新时再拉。
        guard !chatID.isEmpty, !browsing else { return }
        let chat = chatID
        let page = try await api.messages(chatID: chat)
        guard chat == chatID else { return }
        let fresh = page.msgs.filter { !$0.isEmpty }
        // rowid 是全库共用的，换了聊天就不能留旧的。
        var older: [Message] = []
        if loadedChatID == chat, let firstSeq = page.msgs.first?.seq {
            older = messages.filter { $0.seq > 0 && $0.seq < firstSeq }
        }
        if older.isEmpty { hasMore = page.more }
        // 同一间聊天里多出来的（比如他主动发的），算刚到的；换聊天、第一次打开、
        // 刚才摆的是存着的那页，就不演了，整页换上。
        let fromRemembered = rememberedChatID == chat
        rememberedChatID = ""
        if loadedChatID == chat && !fromRemembered {
            let known = Set(messages.map(\.id))
            // 只有比手上最新那条还新的才算「刚到的」。删掉一条之后，这一页的顶上会多露出
            // 一条更早的旧消息——它不在手上，但不是新来的；当成新的去一个个冒，
            // 冒的是屏幕外最上面那条，底下只剩三个点，画面跟着一弹一弹。
            let newest = messages.map(\.seq).max() ?? 0
            hold(fresh.filter { !known.contains($0.id) && $0.kind == .gu && $0.seq > newest },
                 carried: streamShown)
        } else {
            shown = [:]
        }
        let swapped = loadedChatID != chat || fromRemembered
        loadedChatID = chat
        messages = older + fresh
        if swapped { pageSwapTick += 1 }
        let ids = Set(messages.map(\.id))
        shown = shown.filter { ids.contains($0.key) }
        streamingText = ""
        streamingThinking = ""
        streamShown = 0
        pump()
        // 换了聊天（或第一次打开）：顶栏的图钉跟着这间的钉住数走。
        if swapped { Task { await refreshPins() } }
    }

    private func markEntering(_ id: String) {
        entering.insert(id)
        Task {
            try? await Task.sleep(nanoseconds: 3_000_000_000)
            entering.remove(id)
        }
    }

    /// 新到的他的消息先藏起来，排队冒。carried：第一条是刚才正在打的那段，打字时已经露出的几句接着露着。
    private func hold(_ fresh: [Message], carried: Int) {
        guard !voiceMode else { return }
        for (index, message) in fresh.enumerated() where !message.voice {
            let visible = index == 0 ? carried : 0
            if visible < message.bubbles.count { shown[message.id] = visible }
        }
    }

    /// 有排队的就一个一个放出来，每个之间隔 revealGap。
    private func pump() {
        guard revealTask == nil, revealing else { return }
        revealTask = Task { [weak self] in
            while let store = self, store.revealing, !Task.isCancelled {
                let wait = store.lastReveal.addingTimeInterval(Self.revealGap).timeIntervalSinceNow
                if wait > 0 { try? await Task.sleep(nanoseconds: UInt64(wait * 1_000_000_000)) }
                guard let store = self, !Task.isCancelled else { break }
                if !store.revealOne() {
                    // 排着队的那条已经不在列表里了（被删掉、被整页换掉）：还挂在 shown 里，
                    // revealing 就一直是真的，这里一下都不睡地空转——整个 app 卡死在那一帧。
                    // 清掉它；清完还是冒不出东西，就停下。
                    if !store.dropStaleShown() { break }
                }
            }
            self?.revealTask = nil
        }
    }

    /// 冒一个气泡；没有可冒的返回 false。
    @discardableResult
    private func revealOne() -> Bool {
        HangWatch.shared.note("revealOne")
        var moved = false
        // 不带回弹：带了的话气泡会先冲过头再往下落。
        withAnimation(.spring(duration: 0.4, bounce: 0)) {
            // 先把已经存好的消息冒完，再轮到正在打的这段。
            if let message = messages.first(where: { shown[$0.id] != nil }), let count = shown[message.id] {
                shown[message.id] = count + 1 >= message.bubbles.count ? nil : count + 1
            } else if streamShown < streamParagraphs.count {
                streamShown += 1
            } else {
                return
            }
            moved = true
            lastReveal = Date()
            revealTick += 1
        }
        return moved
    }

    /// 把已经不在列表里的那些从排队里拿掉。拿掉了东西返回 true。
    private func dropStaleShown() -> Bool {
        let ids = Set(messages.map(\.id))
        let kept = shown.filter { ids.contains($0.key) }
        guard kept.count != shown.count else { return false }
        shown = kept
        return true
    }

    /// 报错、提示这种一行字：过一会儿自己消失，不用等下一条消息才把它冲掉。
    private var statusClear: Task<Void, Never>?

    /// 输入框上方那行小字说一句，几秒后自己消失。
    func flash(_ text: String, for seconds: Double = 4) {
        status = text
        statusClear?.cancel()
        statusClear = Task { [weak self] in
            try? await Task.sleep(nanoseconds: UInt64(seconds * 1_000_000_000))
            guard !Task.isCancelled, self?.status == text else { return }
            withAnimation(.easeOut(duration: 0.25)) { self?.status = "" }
        }
    }

    func refreshMemoryBadge() async {
        guard let json = try? await api.request("GET", "api/memory/badge") else { return }
        memoryUnseen = json["unseen"] as? Int ?? 0
        memoryInjection = json["injection_enabled"] as? Bool ?? false
    }

    func setMemoryInjection(_ on: Bool) async {
        guard !chatID.isEmpty else { return }
        do {
            let json = try await api.request("PUT", "api/chats/\(chatID)/memory-cards/injection", body: ["enabled": on])
            memoryInjection = json["enabled"] as? Bool ?? on
        } catch { handle(error) }
    }

    func loadOlder() async {
        HangWatch.shared.note("loadOlder")
        guard hasMore, !loadingOlder, !chatID.isEmpty,
              let oldest = messages.first(where: { $0.seq > 0 })?.seq else { return }
        loadingOlder = true
        defer { loadingOlder = false }
        do {
            let chat = chatID
            let page = try await api.messages(chatID: chat, limit: 100, before: oldest)
            guard chat == chatID else { return }
            messages = page.msgs.filter { !$0.isEmpty } + messages
            hasMore = page.more
        } catch { handle(error) }
    }

    // MARK: - 发消息

    func send(_ raw: String, images: [PendingImage] = [], files: [PendingFile] = []) async {
        let text = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty || !images.isEmpty || !files.isEmpty, !chatID.isEmpty else { return }
        // 在看旧消息时发：先回到最新，发出去的话接在最新的后面。
        if browsing { await backToLatest() }
        // 先在本地放一条，echo 回来再换成真的。
        let shown = text.isEmpty && images.isEmpty
            ? "（发来了文件：" + files.map(\.name).joined(separator: "、") + "）" : text
        let localID = "local-\(UUID().uuidString)"
        // 挑好的记忆卡只管这一条：发出去就清空，没发成再放回去。
        let picks = pickedCards
        pickedCards = []
        let quoting = self.quoting
        self.quoting = nil
        var local = Message(id: localID, kind: .me, text: shown, images: images.map(\.previewDataURL))
        local.memoryPicks = picks.map(MemoryPick.init(card:))
        local.quote = quoting.map(MessageQuote.init(message:))
        messages.append(local)
        markEntering(localID)
        isReplying = true
        status = ""
        do {
            try await api.send(text: text, chatID: chatID, images: images, files: files,
                               voice: voiceMode, replyLanguage: replyLanguage,
                               memoryCardIDs: picks.map(\.id), quoteMessageID: quoting?.id)
        } catch {
            isReplying = false
            messages.removeAll { $0.isLocal }
            pickedCards = picks
            self.quoting = quoting
            // 没发出去的字放回输入框，不让它丢了。
            returnedDraft = raw
            handle(error)
        }
    }

    // MARK: 引用

    /// 下一条要引用的那条消息（输入框上方那条小引用）。只管一条。
    @Published var quoting: Message?
    /// 跳过去的那条闪一下（点引用块、搜索里点开都用 jumpTarget 跳）。
    @Published var flashID: String?
    /// 点了引用块、那条离得太远没加载：弹出它和前后几条。
    @Published var quoteContext: MessageQuote?

    func openQuote(_ quote: MessageQuote) {
        if messages.contains(where: { $0.id == quote.messageID }) {
            jumpTarget = quote.messageID
        } else {
            quoteContext = quote
        }
    }

    /// 被引用那条和前后几条（原话可能已经改过、删了，删了就是空的）。
    func context(of messageID: String) async -> [MemorySourceMessage] {
        guard let json = try? await api.request("GET", "api/messages/\(messageID)/context") else { return [] }
        return (json["messages"] as? [[String: Any]] ?? []).map(MemorySourceMessage.init(json:))
    }

    // MARK: 亲手挑的记忆卡

    /// 下一条消息要带上的记忆卡。那一轮他只看到这几张，不再自动找。
    @Published var pickedCards: [MemoryCard] = []
    static let maxPicks = 12

    func isPicked(_ card: MemoryCard) -> Bool { pickedCards.contains { $0.id == card.id } }

    /// 挑上或取消；满了挑不上时返回 false。
    @discardableResult
    func togglePick(_ card: MemoryCard) -> Bool {
        if isPicked(card) {
            pickedCards.removeAll { $0.id == card.id }
            return true
        }
        guard pickedCards.count < Self.maxPicks else { return false }
        pickedCards.append(card)
        return true
    }

    func regenerate(_ message: Message) async {
        do {
            try await api.regenerate(message.id)
            isReplying = true
        } catch { handle(error) }
    }

    /// 给他的一条消息贴表情；再点同一个是撤掉。先在页面上换好，没存上再换回来。
    func react(_ message: Message, with emoji: String) async {
        let next = emoji == message.reaction ? "" : emoji
        let before = message.reaction
        setReaction(message.id, next)
        do {
            _ = try await api.request("PUT", "api/messages/\(message.id)/reaction", body: ["emoji": next])
        } catch {
            setReaction(message.id, before)
            flash("表情没贴上，再试一次")
        }
    }

    // MARK: 钉住

    /// 钉住的聊天记录：滑出上下文以后原话还带给他，直到她取消。顶栏的图钉和列表读这份。
    @Published private(set) var pins: [PinnedMessage] = []
    @Published private(set) var pinChars = 0
    @Published private(set) var pinMaxChars = 6000

    func refreshPins() async {
        guard !chatID.isEmpty else { return }
        let chat = chatID
        guard let json = try? await api.request("GET", "api/pins", query: ["chat_id": chat]), chat == chatID else { return }
        takePins(json)
    }

    /// 钉住或取消这几条（一条回复拆成的几个泡，后端会一起钉）。成了返回改到的条数。
    @discardableResult
    func setPins(_ ids: [String], pinned: Bool) async -> Int? {
        guard !chatID.isEmpty, !ids.isEmpty else { return nil }
        do {
            let json = try await api.request("POST", "api/pins", body: ["chat_id": chatID, "ids": ids, "pinned": pinned])
            let changed = json["ids"] as? [String] ?? []
            markPinned(changed, pinned)
            takePins(json)
            return changed.count
        } catch {
            handle(error)
            return nil
        }
    }

    func clearPins() async {
        guard !chatID.isEmpty else { return }
        do {
            let json = try await api.request("POST", "api/pins", body: ["chat_id": chatID, "all": true, "pinned": false])
            markPinned(json["ids"] as? [String] ?? [], false)
            takePins(json)
        } catch { handle(error) }
    }

    private func takePins(_ json: [String: Any]) {
        pins = (json["pins"] as? [[String: Any]] ?? []).map(PinnedMessage.init(json:))
        pinChars = json["chars"] as? Int ?? 0
        pinMaxChars = json["max_chars"] as? Int ?? 6000
    }

    private func markPinned(_ ids: [String], _ pinned: Bool) {
        let set = Set(ids)
        withAnimation(.easeOut(duration: 0.18)) {
            for index in messages.indices where set.contains(messages[index].id) {
                messages[index].pinned = pinned
            }
        }
    }

    private func setReaction(_ id: String, _ emoji: String) {
        guard let index = messages.firstIndex(where: { $0.id == id }), messages[index].reaction != emoji else { return }
        // 冒出来带一点回弹；开了「减弱动态效果」就直接换上。
        let motion: Animation? = UIAccessibility.isReduceMotionEnabled ? nil : .spring(duration: 0.32, bounce: 0.45)
        withAnimation(motion) { messages[index].reaction = emoji }
    }

    func edit(_ message: Message, to content: String) async {
        let text = content.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty, text != message.text else { return }
        do {
            try await api.editMessage(message.id, content: text)
            replaceText(message.id, with: text)
        } catch { handle(error) }
    }

    /// 改完只在原地换掉那一条的字，不整页重读——重读会把往上翻过的记录丢掉，屏幕就跳走了。
    private func replaceText(_ id: String, with text: String) {
        guard let index = messages.firstIndex(where: { $0.id == id }) else { return }
        var message = messages[index]
        message.text = text
        // 原来是分条显示的，按空行重新切一次（跟后端一样的规则）。
        if !message.segments.isEmpty { message.segments = Self.paragraphs(text) }
        messages[index] = message
    }

    /// 一整轮回复：他一次说的话可能拆成了好几条消息（中途分条）。
    /// 先按 tts_turn_id 认；老消息没有的话，就取前后挨着的那几条他的消息。
    func turn(of message: Message) -> [Message] {
        guard message.kind == .gu, let index = messages.firstIndex(where: { $0.id == message.id }) else { return [message] }
        let id = message.usage.turnID
        if !id.isEmpty {
            let same = messages.filter { $0.kind == .gu && $0.usage.turnID == id && !$0.isLocal }
            if same.count > 1 { return same }
        }
        var start = index, end = index
        while start > 0, messages[start - 1].kind == .gu { start -= 1 }
        while end + 1 < messages.count, messages[end + 1].kind == .gu { end += 1 }
        return Array(messages[start...end]).filter { !$0.isLocal }
    }

    /// 改一整轮回复。编辑框里每条消息之间空一行；
    /// 段数跟原来对得上就各改各的，对不上就把全文放进这一轮的最后一条（用量记在它身上），前面几条删掉。
    func editTurn(_ parts: [Message], to content: String) async {
        let text = content.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty, let last = parts.last else { return }
        if parts.count == 1 { return await edit(last, to: text) }
        let chunks = Self.paragraphs(text)
        let counts = parts.map { Self.paragraphs($0.text).count }
        do {
            if chunks.count == counts.reduce(0, +) {
                var cursor = 0
                for (part, count) in zip(parts, counts) {
                    let piece = chunks[cursor..<(cursor + count)].joined(separator: "\n\n")
                    cursor += count
                    if piece != part.text.trimmingCharacters(in: .whitespacesAndNewlines) {
                        try await api.editMessage(part.id, content: piece)
                        replaceText(part.id, with: piece)
                    }
                }
            } else {
                try await api.editMessage(last.id, content: text)
                replaceText(last.id, with: text)
                for part in parts.dropLast() {
                    try await api.deleteMessage(part.id)
                    messages.removeAll { $0.id == part.id }
                }
            }
        } catch { handle(error) }
    }

    private static func paragraphs(_ text: String) -> [String] {
        text.components(separatedBy: "\n\n")
            .map { $0.trimmingCharacters(in: .whitespacesAndNewlines) }
            .filter { !$0.isEmpty }
    }

    // MARK: - 搜索里点开一条

    /// 聊天页看到它就滚过去，然后清掉。
    @Published var jumpTarget: String?

    /// 切到那一间，往上翻到那句为止（最多翻十几页），再让聊天页把它滚到正中。
    func open(chat chatID: String, message messageID: String) async {
        if chatID != self.chatID { await switchChat(chatID) }
        // 不在手上的那句：只拿它前后各 30 条，中间不拿。聊天页暂时只摆这一段，跟最新的接不上。
        if !messages.contains(where: { $0.id == messageID }) {
            do {
                let chat = self.chatID
                let page = try await api.messageWindow(chatID: chat, around: messageID)
                guard chat == self.chatID else { return }
                holdScroll = true
                // 整段换掉，不演出场：一下就是那一段。
                var still = Transaction()
                still.disablesAnimations = true
                withTransaction(still) {
                    shown = [:]
                    messages = page.msgs.filter { !$0.isEmpty }
                    hasMore = page.more
                    hasNewer = page.newer
                    browsing = page.newer
                }
            } catch {}
        }
        guard messages.contains(where: { $0.id == messageID }) else {
            flash("没找到这一句，可能已经删掉了")
            return
        }
        // 等新拿到的那一大段先摆上，再跳。
        try? await Task.sleep(for: .milliseconds(150))
        jumpTarget = messageID
    }

    /// 多选删除：跟网页一样一次发过去。
    /// 把勾的几句收成一个书签：先进待确认，概括在后台写，她看过再收下。
    func bookmark(_ ids: [String], why: String) async -> Bool {
        guard !ids.isEmpty, !chatID.isEmpty else { return false }
        do {
            _ = try await api.request("POST", "api/chats/\(chatID)/bookmarks", body: [
                "message_ids": ids, "why": why.trimmingCharacters(in: .whitespacesAndNewlines),
            ])
            flash("放进待确认了，概括好就能收下")
            return true
        } catch {
            handle(error)
            return false
        }
    }

    func bulkDelete(_ ids: [String]) async {
        guard !ids.isEmpty else { return }
        do {
            _ = try await api.request("POST", "api/messages/bulk-delete", body: ["ids": ids])
            let gone = Set(ids)
            messages.removeAll { gone.contains($0.id) }
        } catch { handle(error) }
    }

    func delete(_ message: Message) async {
        do {
            try await api.deleteMessage(message.id)
            messages.removeAll { $0.id == message.id }
        } catch { handle(error) }
    }

    func stop() async {
        try? await api.stop()
    }

    func switchChat(_ id: String) async {
        browsing = false
        hasNewer = false
        do {
            try await api.switchChat(id)
            await refresh()
        } catch { handle(error) }
    }

    /// dwell://open?chat=… ——Bark 通知点开时带来的那一间。还没登录好就等一会儿。
    func openLink(_ url: URL) async {
        guard url.scheme == "dwell" else { return }
        let items = URLComponents(url: url, resolvingAgainstBaseURL: false)?.queryItems ?? []
        let chat = items.first { $0.name == "chat" }?.value ?? ""
        for _ in 0..<40 where phase != .ready {
            try? await Task.sleep(nanoseconds: 250_000_000)
        }
        if items.contains(where: { $0.name == "study" }) {
            openPage = "Library"
            return
        }
        guard phase == .ready, !chat.isEmpty, chat != chatID else { return }
        await switchChat(chat)
    }

    func newChat() async {
        do {
            try await api.newChat()
            await refresh()
        } catch { handle(error) }
    }

    func switchAssistant(_ id: String) async {
        do {
            // 切换接口的返回里没有「都有哪几位」，切完走一遍 refresh 拿全的。
            _ = try await api.switchAssistant(id)
            await refresh()
        } catch { handle(error) }
    }

    // MARK: - 长轮询

    /// 每十分钟问一次外面的天气；天气真换了才动背景，换的时候慢慢淡过去。
    func startWeatherWatch() {
        guard weatherTask == nil else { return }
        weatherTask = Task { [weak self] in
            while !Task.isCancelled {
                if let json = try? await API.shared.request("GET", "api/weather") {
                    let now = WeatherNow(json: json)
                    if let self, now != self.weather { self.weather = now }
                }
                try? await Task.sleep(for: .seconds(600))
            }
        }
    }

    func startPolling() {
        guard !chatID.isEmpty else { return }
        if pollTask != nil, polledChatID == chatID { return }
        stopPolling()
        let chat = chatID
        polledChatID = chat
        pollTask = Task { [weak self] in
            // 很大的游标 = 从现在开始，不重放旧事件。
            var cursor = 1_000_000_000
            while !Task.isCancelled {
                do {
                    let (next, events) = try await API.shared.poll(chatID: chat, since: cursor)
                    cursor = next
                    for event in events { await self?.apply(event) }
                    // 等了一整轮都没动静、却还显示着「在回」：多半是收尾那一下漏了，问一次后端。
                    if events.isEmpty, self?.isReplying == true { await self?.syncReplying() }
                } catch {
                    if Task.isCancelled { break }
                    if let apiError = error as? APIError, apiError.isUnauthorized {
                        await self?.handle(apiError)
                        break
                    }
                    // 网络抖一下很正常（进电梯、切 Wi-Fi），歇两秒接着等。
                    try? await Task.sleep(for: .seconds(2))
                }
            }
        }
    }

    /// 回复收尾的那个事件只在长轮询里发一次。app 在后台时轮询是断的，回来再从「现在」接着听，
    /// 那一下就错过了：三个点一直在、发送键一直是「生成中」。所以回到前台、或者久等没动静时，
    /// 直接问后端这间聊天还在不在回。
    func syncReplying() async {
        guard let json = try? await api.request("GET", "api/status") else { return }
        let busy = json["busy"] as? Bool ?? false
        if busy {
            isReplying = true
        } else if isReplying {
            isReplying = false
            status = ""
            try? await reloadMessages()
        }
    }

    func stopPolling() {
        pollTask?.cancel()
        pollTask = nil
        polledChatID = ""
    }

    private func apply(_ event: [String: Any]) async {
        HangWatch.shared.note("event " + (event["type"] as? String ?? "?"))
        // 在看一段旧消息：新来的不往这一段下面插，回到最新时会一起拉回来。
        if browsing, ["echo", "stream_event", "assistant_split", "assistant"].contains(event["type"] as? String ?? "") {
            return
        }
        switch event["type"] as? String {
        case "echo":
            messages.removeAll { $0.isLocal }
            let id = event["message_id"] as? String ?? UUID().uuidString
            if !messages.contains(where: { $0.id == id }) {
                let at = Date(timeIntervalSince1970: TimeInterval(event["at"] as? Int ?? 0))
                var mine = Message(id: id, kind: .me, text: event["text"] as? String ?? "",
                                   images: event["images"] as? [String] ?? [], at: at)
                mine.memoryPicks = (event["memory_picks"] as? [[String: Any]] ?? []).map(MemoryPick.init(json:))
                mine.quote = (event["quote"] as? [String: Any]).flatMap(MessageQuote.init(json:))
                messages.append(mine)
            }
            isReplying = true

        case "stream_event":
            let delta = (event["event"] as? [String: Any])?["delta"] as? [String: Any]
            switch delta?["type"] as? String {
            case "text_delta":
                streamingText += delta?["text"] as? String ?? ""
                status = ""
                pump()
            case "thinking_delta":
                streamingThinking += delta?["thinking"] as? String ?? ""
            default:
                break
            }
            isReplying = true

        case "assistant_split":
            let text = event["text"] as? String ?? streamingText
            let id = event["message_id"] as? String ?? UUID().uuidString
            if !text.isEmpty, !messages.contains(where: { $0.id == id }) {
                // 打字时已经冒出来的那几句接着露着，剩下的排队冒。
                let message = Message(id: id, kind: .gu, text: text)
                hold([message], carried: streamShown)
                messages.append(message)
            }
            streamingText = ""
            streamingThinking = ""
            streamShown = 0
            pump()

        case "system" where (event["subtype"] as? String) == "voice_reply":
            autoplayVoiceID = event["message_id"] as? String

        case "system" where (event["subtype"] as? String) == "regenerating":
            let ids = Set((event["message_ids"] as? [String] ?? []) + [event["message_id"] as? String ?? ""])
            messages.removeAll { ids.contains($0.id) }
            streamingText = ""
            streamShown = 0
            streamingThinking = ""
            isReplying = true

        case "assistant_reset":
            streamingText = ""
            streamShown = 0

        case "tool_call":
            let tool = event["tool"] as? [String: Any]
            let name = tool?["name"] as? String ?? ""
            // 贴表情一下就好，表情自己会冒出来，不用报「在用」。
            if name != "React" { status = name.isEmpty ? "在用工具…" : "在用 \(name)…" }

        case "quote":
            // 他这条引用了哪句：那条已经落成一条消息就挂上，还在打的等收尾重读时一起出来。
            if let id = event["message_id"] as? String,
               let index = messages.firstIndex(where: { $0.id == id }) {
                messages[index].quote = (event["quote"] as? [String: Any]).flatMap(MessageQuote.init(json:))
            }

        case "reaction":
            if let id = event["message_id"] as? String {
                setReaction(id, event["emoji"] as? String ?? "")
            }

        case "pins":
            markPinned(event["message_ids"] as? [String] ?? [], event["pinned"] as? Bool ?? false)
            await refreshPins()

        case "assistant_removed":
            // 他只贴了个表情、没说话，这一轮的空气泡后端已经删了。
            let id = event["message_id"] as? String ?? ""
            messages.removeAll { $0.id == id }

        case "result":
            isReplying = false
            if (event["is_error"] as? Bool) == true { flash("这次回复出错了", for: 6) } else { status = "" }
            try? await reloadMessages()

        default:
            break
        }
    }

    private func handle(_ error: Error) {
        if let apiError = error as? APIError, apiError.isUnauthorized {
            stopPolling()
            phase = .needsLogin
            return
        }
        // 没网：顶上那行小字一直挂着；这一下是她点的，再说一句没做成。
        if error is URLError {
            offline = true
            flash("没连上服务器，这次没做成")
            return
        }
        flash(error.localizedDescription)
    }
}
