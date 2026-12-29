import Foundation
import SwiftUI

/// 记忆面板的状态。接口和网页的记忆控制台是同一套：
/// /api/chats/{id}/memory-cards（分页、搜索、筛选）、memory-card-drafts（待确认）、
/// long-context（摘要）、memory-shared / memory-cards/injection（两个开关）。
@MainActor
final class MemoryStore: ObservableObject {
    enum Tab: String, CaseIterable { case cards, review, summary, settings }

    let chatID: String
    private let api = API.shared
    private static let pageSize = 30

    @Published var tab: Tab = .cards
    @Published var labels = MemoryLabels()

    // 记忆卡
    @Published var cards: [MemoryCard] = []
    @Published var total = 0
    @Published var activeCount = 0
    @Published var archivedCount = 0
    @Published var query = ""
    @Published var filter = "all"
    @Published var topic = ""
    /// 只看某一件事的卡；空＝不按事件筛。
    @Published var thread = ""
    /// 全部 / 卡片 / 书签：all / cards / bookmarks。
    @Published var kind = "all"
    @Published var bookmarkCount = 0
    private var labelWatch: Task<Void, Never>?
    private var labelChecks = 0
    /// 卡池里有哪些事件、各几张。
    @Published var threads: [(name: String, count: Int, hasMain: Bool)] = []
    /// 存的时候发现这件事已经有主卡：问她要不要把原来那张改成副卡。
    @Published var demoteAsk: DemoteAsk?

    struct DemoteAsk: Identifiable {
        let id = UUID()
        let card: MemoryCard
        let message: String
        let isNew: Bool
    }
    @Published var lastInjection: MemoryInjection?
    @Published var loadingCards = false

    // 待确认
    @Published var drafts: [MemoryCard] = []
    /// 重新分类 / 拆分建议对照的原卡。
    @Published var draftTargets: [String: MemoryCard] = [:]
    @Published var cardState = MemoryCardState()

    // 摘要和设置
    @Published var summary = MemorySummary()
    @Published var injectionEnabled = false
    @Published var sharedEnabled = false
    @Published var longContextModel = MemoryModelSetting()
    @Published var embeddingModel = MemoryModelSetting()

    /// 操作完给一句话（「已共享给 ChatGPT」「没有归档：……」）。
    @Published var toast = ""

    private var pollTask: Task<Void, Never>?

    init(chatID: String) {
        self.chatID = chatID
    }

    private var base: String { "api/chats/\(chatID)" }

    // MARK: - 拉数据

    func loadAll() async {
        await loadCards(reset: true)
        await loadSummary()
        await loadModels()
        _ = try? await api.request("POST", "api/memory/badge/seen", body: ["chat_id": chatID])
    }

    func loadCards(reset: Bool) async {
        if loadingCards { return }
        loadingCards = true
        defer { loadingCards = false }
        let offset = reset ? 0 : cards.count
        let params = [
            "limit": String(Self.pageSize), "offset": String(offset),
            "q": query.trimmingCharacters(in: .whitespaces), "filter": filter, "topic": topic,
            "thread": thread, "kind": kind,
        ]
        // 不搜不筛的第一页（连着待确认）存一份：一打开就有卡，服务器那份回来再换上。
        let plain = offset == 0 && params["q"]!.isEmpty && filter == "all" && topic.isEmpty && thread.isEmpty
        if plain, cards.isEmpty, let json = api.remembered("\(base)/memory-cards", query: params) {
            applyPage(json, reset: true)
        }
        do {
            let json = try await api.request("GET", "\(base)/memory-cards", query: params, remember: plain)
            applyPage(json, reset: reset)
            pollIfBusy()
            watchLabels()
        } catch {
            if error is URLError, !cards.isEmpty {
                toast = "没连上服务器，现在看到的是上次的内容"
            } else {
                say(error)
            }
        }
    }

    private func applyPage(_ json: [String: Any], reset: Bool) {
        threads = (json["threads"] as? [[String: Any]] ?? []).compactMap { item in
            guard let name = item["thread"] as? String, !name.isEmpty else { return nil }
            return (name, item["count"] as? Int ?? 0, item["has_main"] as? Bool ?? false)
        }
        let page = (json["items"] as? [[String: Any]] ?? []).map(MemoryCard.init(json:))
        cards = reset ? page : cards + page
        total = json["total"] as? Int ?? cards.count
        let counts = json["counts"] as? [String: Any] ?? [:]
        activeCount = counts["active"] as? Int ?? 0
        archivedCount = counts["archived"] as? Int ?? 0
        bookmarkCount = counts["bookmarks"] as? Int ?? 0
        labels = MemoryLabels(json: json["taxonomy"] as? [String: Any])
        drafts = (json["drafts"] as? [[String: Any]] ?? []).map(MemoryCard.init(json:))
        let targets = (json["draft_targets"] as? [[String: Any]] ?? []).map(MemoryCard.init(json:))
        draftTargets = Dictionary(targets.map { ($0.id, $0) }, uniquingKeysWith: { a, _ in a })
        cardState = MemoryCardState(json: json["state"] as? [String: Any])
        injectionEnabled = json["injection_enabled"] as? Bool ?? false
        sharedEnabled = json["shared_enabled"] as? Bool ?? false
        lastInjection = MemoryInjection(json: json["last_injection"] as? [String: Any])
    }

    var hasMoreCards: Bool { cards.count < total }

    func loadSummary() async {
        do {
            summary = MemorySummary(json: try await api.request("GET", "\(base)/long-context"))
            pollIfBusy()
        } catch { say(error) }
    }

    func loadModels() async {
        if let json = try? await api.request("GET", "api/long-context-model") {
            longContextModel = MemoryModelSetting(json: json)
        }
        if let json = try? await api.request("GET", "api/embedding-model") {
            embeddingModel = MemoryModelSetting(json: json)
        }
    }

    /// 后台在整理（生成草稿、拆卡、压缩摘要）时每隔几秒看一眼，整理完自动刷新。
    private func pollIfBusy() {
        guard cardState.isBusy || summary.isBusy, pollTask == nil else { return }
        pollTask = Task { [weak self] in
            while !Task.isCancelled {
                try? await Task.sleep(for: .seconds(3))
                guard let self, !Task.isCancelled else { return }
                await self.refreshQuietly()
                if !(self.cardState.isBusy || self.summary.isBusy) { break }
            }
            self?.pollTask = nil
        }
    }

    /// 轮询用：只更新状态和列表，不再触发新的轮询。
    private func refreshQuietly() async {
        if let json = try? await api.request("GET", "\(base)/long-context") {
            summary = MemorySummary(json: json)
        }
        let wasBusy = cardState.isBusy
        if let json = try? await api.request("GET", "\(base)/memory-cards", query: ["limit": "1"]) {
            cardState = MemoryCardState(json: json["state"] as? [String: Any])
        }
        // 整理刚结束：整页重拉，新出的待确认才看得见。
        if wasBusy && !cardState.isBusy {
            await loadCards(reset: true)
        }
    }

    func stopPolling() {
        pollTask?.cancel()
        pollTask = nil
    }

    // MARK: - 记忆卡

    /// demote：她已经同意把这件事原来的主卡改成副卡。
    func add(_ card: MemoryCard, demote: Bool = false) async -> Bool {
        do {
            var body = card.payload
            if demote { body["demote_other"] = true }
            _ = try await api.request("POST", "\(base)/memory-cards", body: body)
            await loadCards(reset: true)
            return true
        } catch let error as APIError where error.status == 409 {
            demoteAsk = DemoteAsk(card: card, message: error.message, isNew: true)
            return false
        } catch { say(error); return false }
    }

    func save(_ card: MemoryCard, demote: Bool = false) async -> Bool {
        do {
            var body = card.payload
            if demote { body["demote_other"] = true }
            _ = try await api.request("PUT", "api/chats/\(card.chatID)/memory-cards/\(card.id)", body: body)
            await loadCards(reset: true)
            return true
        } catch let error as APIError where error.status == 409 {
            demoteAsk = DemoteAsk(card: card, message: error.message, isNew: false)
            return false
        } catch { say(error); return false }
    }

    /// 改主卡的时间线：改、删、加节点都是整条发回去，正文由后端按节点拼。
    func saveTimeline(_ card: MemoryCard, _ nodes: [TimelineNode]) async -> MemoryCard? {
        do {
            var body = card.payload
            body["timeline"] = nodes.map { ["date": $0.date, "text": $0.text] }
            let json = try await api.request("PUT", "api/chats/\(card.chatID)/memory-cards/\(card.id)", body: body)
            await loadCards(reset: true)
            return (json["item"] as? [String: Any]).map(MemoryCard.init(json:))
        } catch { say(error); return nil }
    }

    /// 主卡的旧版本（主卡在原卡上更新，改之前的都留着）。
    func history(_ card: MemoryCard) async -> [(text: String, reason: String, made: Date)] {
        guard let json = try? await api.request("GET", "api/chats/\(card.chatID)/memory-cards/\(card.id)/history") else {
            return []
        }
        return (json["items"] as? [[String: Any]] ?? []).map {
            ($0["content"] as? String ?? "", $0["reason"] as? String ?? "",
             Date(timeIntervalSince1970: TimeInterval($0["made"] as? Int ?? 0)))
        }
    }

    func setStatus(_ card: MemoryCard, _ status: String) async {
        do {
            _ = try await api.request("PUT", "api/chats/\(card.chatID)/memory-cards/\(card.id)", body: ["status": status])
            await loadCards(reset: true)
        } catch { say(error) }
    }

    func archive(_ card: MemoryCard) async {
        do {
            _ = try await api.request("DELETE", "api/chats/\(card.chatID)/memory-cards/\(card.id)")
            cards.removeAll { $0.id == card.id }
            total = max(0, total - 1)
            toast = "已归档，可以在「已归档」里恢复"
        } catch { say(error) }
    }

    func deleteForever(_ card: MemoryCard) async {
        do {
            _ = try await api.request("DELETE", "api/chats/\(card.chatID)/memory-cards/\(card.id)/permanent")
            cards.removeAll { $0.id == card.id }
            total = max(0, total - 1)
        } catch { say(error) }
    }

    func share(_ card: MemoryCard) async {
        do {
            let json = try await api.request("POST", "api/chats/\(card.chatID)/memory-cards/\(card.id)/share")
            toast = "已共享给 " + (json["to_name"] as? String ?? "另一位")
            await loadCards(reset: true)
        } catch { say(error) }
    }

    func splitCard(_ card: MemoryCard) async {
        do {
            let json = try await api.request("POST", "api/chats/\(card.chatID)/memory-cards/\(card.id)/split")
            cardState = MemoryCardState(json: json["state"] as? [String: Any])
            toast = "在拆了，拆好会放进「待确认」"
            pollIfBusy()
        } catch { say(error) }
    }

    /// 补全这张：模型补上称呼和事件名，结果进「待确认」，采用了才改原卡。
    func completeCard(_ card: MemoryCard) async {
        do {
            let json = try await api.request("POST", "api/chats/\(card.chatID)/memory-cards/\(card.id)/complete")
            cardState = MemoryCardState(json: json["state"] as? [String: Any])
            toast = "在补了，补好会放进「待确认」"
            pollIfBusy()
        } catch { say(error) }
    }

    /// 点卡片上的「事件：…」：只看这件事的卡；再点一次同一个就取消。
    func showThread(_ name: String) async {
        thread = thread == name ? "" : name
        tab = .cards
        await loadCards(reset: true)
    }

    // MARK: - 待确认

    func generateDrafts() async {
        do {
            let json = try await api.request("POST", "\(base)/memory-cards/generate")
            cardState = MemoryCardState(json: json["state"] as? [String: Any])
            pollIfBusy()
        } catch { say(error) }
    }

    /// 采用；edited 不为空就是「先修改」之后再采用。
    func accept(_ draft: MemoryCard, edited: MemoryCard? = nil) async -> Bool {
        do {
            _ = try await api.request("POST", "\(base)/memory-card-drafts/\(draft.id)/accept",
                                      body: edited?.payload ?? [:])
            // 采用了：这张往左收进记忆卡里。
            _ = withAnimation(.easeIn(duration: 0.26)) { drafts.removeAll { $0.id == draft.id } }
            await loadCards(reset: true)
            return true
        } catch { say(error); return false }
    }

    /// 推荐的书签：改圈中的句子或概括，不收下。后端把前后文跟着圈的位置重新带好，换上新的那条。
    func adjustSuggestion(_ draft: MemoryCard, rowids: [Int]? = nil, label: String? = nil) async -> Bool {
        var body: [String: Any] = [:]
        if let rowids { body["rowids"] = rowids }
        if let label { body["label"] = label }
        do {
            let json = try await api.request("PUT", "\(base)/memory-card-drafts/\(draft.id)", body: body)
            if let item = json["item"] as? [String: Any], let index = drafts.firstIndex(where: { $0.id == draft.id }) {
                drafts[index] = MemoryCard(json: item)
            }
            return true
        } catch { say(error); return false }
    }

    /// 收下推荐的书签：照她最后圈定的句子和概括。
    func acceptSuggestion(_ draft: MemoryCard, rowids: [Int], label: String) async -> Bool {
        do {
            _ = try await api.request("POST", "\(base)/memory-card-drafts/\(draft.id)/accept",
                                      body: ["rowids": rowids, "label": label])
            _ = withAnimation(.easeIn(duration: 0.26)) { drafts.removeAll { $0.id == draft.id } }
            toast = "收进记忆卡了"
            await loadCards(reset: true)
            return true
        } catch { say(error); return false }
    }

    /// 点了就先让卡片往右滑走（不等服务器），下面的卡顺势补上来，眼睛不会丢了位置；
    /// 万一没删成，再把它放回原处。
    func discard(_ draft: MemoryCard) async {
        guard let index = drafts.firstIndex(where: { $0.id == draft.id }) else { return }
        _ = withAnimation(.easeIn(duration: 0.26)) { drafts.remove(at: index) }
        do {
            _ = try await api.request("DELETE", "\(base)/memory-card-drafts/\(draft.id)")
        } catch {
            withAnimation(.easeOut(duration: 0.2)) { drafts.insert(draft, at: min(index, drafts.count)) }
            say(error)
        }
    }

    func acceptAll() async {
        do {
            let json = try await api.request("POST", "\(base)/memory-card-drafts/accept-all")
            toast = "采用了 \(json["accepted"] as? Int ?? 0) 条"
            await loadCards(reset: true)
        } catch { say(error) }
    }

    func discardAll() async {
        do {
            _ = try await api.request("POST", "\(base)/memory-card-drafts/discard-all")
            await loadCards(reset: true)
        } catch { say(error) }
    }

    func splitDraft(_ draft: MemoryCard) async {
        do {
            let json = try await api.request("POST", "\(base)/memory-card-drafts/\(draft.id)/split")
            cardState = MemoryCardState(json: json["state"] as? [String: Any])
            pollIfBusy()
        } catch { say(error) }
    }

    // MARK: - 原文

    // MARK: - 书签

    /// 刚收的书签，概括还在后台写：隔几秒悄悄重拉一次，写好就换上，最多等半分钟。
    private func watchLabels() {
        guard cards.contains(where: { $0.isBookmark && $0.labelState == "pending" })
                || drafts.contains(where: { $0.isBookmarkSuggestion && $0.labelState == "pending" }) else {
            labelChecks = 0
            return
        }
        guard labelWatch == nil, labelChecks < 10 else { return }
        labelChecks += 1
        labelWatch = Task { [weak self] in
            try? await Task.sleep(for: .seconds(3))
            guard let self, !Task.isCancelled else { return }
            self.labelWatch = nil
            await self.loadCards(reset: true)
        }
    }

    /// 改书签：概括、为什么记，或者去掉其中一句。
    func updateBookmark(_ bookmark: MemoryCard, label: String? = nil, why: String? = nil,
                        removing lineID: String? = nil) async -> Bool {
        var body: [String: Any] = [:]
        if let label { body["label"] = label }
        if let why { body["why"] = why }
        if let lineID { body["remove_message_id"] = lineID }
        do {
            _ = try await api.request("PATCH", "api/chats/\(bookmark.chatID)/bookmarks/\(bookmark.id)", body: body)
            await loadCards(reset: true)
            return true
        } catch { say(error); return false }
    }

    func deleteBookmark(_ bookmark: MemoryCard) async {
        do {
            _ = try await api.request("DELETE", "api/chats/\(bookmark.chatID)/bookmarks/\(bookmark.id)")
            await loadCards(reset: true)
        } catch { say(error) }
    }

    /// 对着原文改待确认的正文：只改字，不采用，回头还能决定要不要。
    func saveDraftContent(_ draft: MemoryCard, _ content: String) async -> Bool {
        do {
            _ = try await api.request("PUT", "\(base)/memory-card-drafts/\(draft.id)", body: ["content": content])
            await loadCards(reset: true)
            return true
        } catch { say(error); return false }
    }

    func source(of card: MemoryCard, isDraft: Bool, full: Bool) async -> (messages: [MemorySourceMessage], canExpand: Bool) {
        do {
            let json = try await api.request("GET", "api/chats/\(isDraft ? chatID : card.chatID)/memory-source", query: [
                "kind": isDraft ? "draft" : (card.isBookmark ? "bookmark" : "card"), "id": card.id,
                "full": full ? "true" : "false",
            ])
            let messages = (json["messages"] as? [[String: Any]] ?? []).map(MemorySourceMessage.init(json:))
            return (messages, json["can_expand"] as? Bool ?? false)
        } catch {
            say(error)
            return ([], false)
        }
    }

    // MARK: - 摘要

    func generateSummary() async {
        do {
            summary = MemorySummary(json: try await api.request("POST", "\(base)/long-context", body: [:]))
            pollIfBusy()
        } catch { say(error) }
    }

    @discardableResult
    func saveSummary(_ text: String, acceptDraft: Bool) async -> Bool {
        do {
            summary = MemorySummary(json: try await api.request("PUT", "\(base)/long-context", body: [
                "overview": text, "accept_draft": acceptDraft,
            ]))
            toast = acceptDraft ? "摘要已采用" : "摘要已保存"
            // 保存的回包里没有历史，再拿一次，刚替下来的那版才会出现在历史里。
            if let json = try? await api.request("GET", "\(base)/long-context") { summary = MemorySummary(json: json) }
            return true
        } catch {
            say(error)
            return false
        }
    }

    /// 换回历史里的一版；现在这版也会进历史，不会丢。
    func restoreSummary(_ id: String) async {
        do {
            summary = MemorySummary(json: try await api.request("POST", "\(base)/long-context/restore",
                                                                body: ["version_id": id]))
            toast = "已换回这一版"
        } catch { say(error) }
    }

    func discardSummaryDraft() async {
        do {
            summary = MemorySummary(json: try await api.request("DELETE", "\(base)/long-context/draft"))
        } catch { say(error) }
    }

    // MARK: - 设置

    func setInjection(_ on: Bool) async {
        do {
            let json = try await api.request("PUT", "\(base)/memory-cards/injection", body: ["enabled": on])
            injectionEnabled = json["enabled"] as? Bool ?? on
        } catch { say(error) }
    }

    func setShared(_ on: Bool) async {
        do {
            let json = try await api.request("PUT", "\(base)/memory-shared", body: ["enabled": on])
            sharedEnabled = json["enabled"] as? Bool ?? on
            await loadCards(reset: true)
            await loadSummary()
        } catch { say(error) }
    }

    func setLongContextModel(_ choice: MemoryModelChoice) async {
        do {
            _ = try await api.request("POST", "api/long-context-model", body: [
                "provider_id": choice.providerID, "model_id": choice.modelID,
            ])
            await loadModels()
        } catch { say(error) }
    }

    func setEmbeddingModel(_ choice: MemoryModelChoice?) async {
        do {
            _ = try await api.request("POST", "api/embedding-model", body: [
                "provider_id": choice?.providerID ?? "", "model_id": choice?.modelID ?? "",
            ])
            await loadModels()
        } catch { say(error) }
    }

    private func say(_ error: Error) {
        toast = error.localizedDescription
    }
}
