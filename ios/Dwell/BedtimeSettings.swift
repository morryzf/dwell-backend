import SwiftUI

/// 默认设置：用哪间聊天、effort、听多久、上下文预算、语言、上下文；版头的稿数、模型、effort；
/// 小物件开不开、看图改几轮、模型、effort。
/// 新纸条和箱子空了的时候都照这一套。改的先记在 draft 里，右上角「保存」一次存。
struct BedtimeSettings: View {
    @EnvironmentObject private var store: BedtimeStore
    @AppStorage(StoryPlayer.notesAloudKey) private var notesAloud = true
    @State private var draft = StoryConfig()
    @State private var aloud = true
    @State private var ready = false
    @State private var note: String?
    @State private var budgetText = ""
    @State private var refresh = 0
    @State private var studio: (ready: Bool, fast: Bool, spots: Bool, missing: [String])?
    @FocusState private var budgetFocused: Bool

    private var cfg: StoryConfig { draft }

    private static let keys = ["chat_id", "effort", "minutes", "budget", "language", "context", "paint_rounds",
                               "paint_provider_id", "paint_model_id", "paint_effort", "spots_on", "spot_rounds",
                               "spot_provider_id", "spot_model_id", "spot_effort", "notes_on"]

    private func fields(of c: StoryConfig) -> [String: Any] {
        ["chat_id": c.chatID, "effort": c.effort, "minutes": c.minutes, "budget": c.budget, "language": c.language,
         "context": c.context.json, "paint_rounds": c.paintRounds, "paint_provider_id": c.paintProviderID,
         "paint_model_id": c.paintModelID, "paint_effort": c.paintEffort, "spots_on": c.spotsOn,
         "spot_rounds": c.spotRounds, "spot_provider_id": c.spotProviderID, "spot_model_id": c.spotModelID,
         "spot_effort": c.spotEffort, "notes_on": c.notesOn]
    }

    /// 跟存着的不一样的那几项。
    private var changes: [String: Any] {
        let now = fields(of: draft), saved = fields(of: store.config)
        var out: [String: Any] = [:]
        for key in Self.keys where !NSDictionary(dictionary: [key: now[key]!]).isEqual(to: [key: saved[key]!]) {
            out[key] = now[key]
        }
        return out
    }

    private var dirty: Bool { ready && (!changes.isEmpty || aloud != notesAloud) }

    var body: some View {
        PageScaffold(title: "默认设置", subtitle: "") {
            if ready {
                content
            } else {
                Text(note ?? "…").font(.system(size: 14)).foregroundStyle(Theme.dim).padding(.top, 20)
            }
        }
        .saveBar(dirty: dirty, save: saveAll, discard: {})
        .task {
            await store.reload()
            store.config.context = store.config.tidied(store.config.context)
            draft = store.config
            aloud = notesAloud
            budgetText = String(store.config.budget)
            ready = store.loaded
            if !ready { note = "没打开" }
            studio = try? await StoryAPI.studio()
        }
    }

    @ViewBuilder private var content: some View {
        if let note {
            Text(note).font(.system(size: 13)).foregroundStyle(Color(hex: 0xC0392B)).padding(.top, 8)
        }

        PageSection(text: "聊天")
        Menu {
            let current = cfg.chats.first { $0.id == cfg.currentChatID }
            Button("当前聊天" + (current.map { " · " + $0.name } ?? "")) { setChat("") }
            ForEach(cfg.chats) { chat in
                Button(chat.name + (chat.archived ? "（已归档）" : "")) { setChat(chat.id) }
            }
        } label: {
            selectLabel(chatLabel)
        }
        if let chat = cfg.storyChat {
            Text((chat.modelID.isEmpty ? "还没选模型" : chat.modelID) + " · " + StoryText.effort(cfg.effort.isEmpty ? chat.effort : cfg.effort))
                .font(.system(size: 12.5))
                .foregroundStyle(Theme.dim)
                .padding(.horizontal, 4)
                .padding(.top, 8)
        }

        PageSection(text: "Effort")
        BedtimeChips(options: [("", "跟着聊天" + (cfg.storyChat.map { "（\(StoryText.effort($0.effort))）" } ?? ""))]
                        + StoryText.efforts.map { ($0.key, $0.name) },
                     selected: cfg.effort) { id in draft.effort = id }

        PageSection(text: "听多久")
        BedtimeChips(options: [10, 15, 20, 25, 30].map { ($0, "\($0) 分钟") }, selected: cfg.minutes) { m in
            draft.minutes = m
        }
        Text(lengthText)
            .font(.system(size: 12.5).monospacedDigit())
            .foregroundStyle(Theme.dim)
            .padding(.horizontal, 4)
            .padding(.top, 8)

        PageSection(text: "上下文预算")
        PageRow {
            VStack(alignment: .leading, spacing: 2) {
                Text("每篇上限").foregroundStyle(Theme.text)
                Text("\(cfg.budgetRange.first ?? 0)–\(cfg.budgetRange.last ?? 0) tokens")
                    .font(.system(size: 12)).foregroundStyle(Theme.dim)
            }
            Spacer()
            TextField("", text: $budgetText)
                .keyboardType(.numberPad)
                .multilineTextAlignment(.trailing)
                .font(.system(size: 15).monospacedDigit())
                .frame(width: 100)
                .focused($budgetFocused)
                .onChange(of: budgetText) { _, text in
                    if let value = Int(text.filter(\.isNumber)) { draft.budget = value }
                }
        }

        PageSection(text: "语言")
        BedtimeChips(options: StoryText.languages.map { ($0.key, $0.name) }, selected: cfg.language) { lang in
            draft.language = lang
        }

        PageSection(text: "上下文")
        BedtimeContextPicker(context: $draft.context, language: cfg.language, refresh: refresh,
                             budget: draft.budget, chatID: draft.chatID)

        headpieceGroup
        spotGroup
    }

    @ViewBuilder private var headpieceGroup: some View {
        Rectangle().fill(Theme.dim.opacity(0.16)).frame(height: 0.5).padding(.top, 38)
        Text("版头")
            .font(.system(size: 20, weight: .regular, design: .serif))
            .foregroundStyle(Theme.text)
            .padding(.horizontal, 4)
            .padding(.top, 18)
        if let studio {
            if studio.ready {
                Text("画室装好了" + (studio.fast ? "" : " · 没有 C 滤镜") + (studio.spots ? "" : " · 没有 specimen"))
                    .font(.system(size: 13)).foregroundStyle(Theme.dim).padding(.horizontal, 4).padding(.top, 4)
            } else {
                Text("画室没装好，缺：\n" + studio.missing.map { "· " + $0 }.joined(separator: "\n"))
                    .font(.system(size: 13)).foregroundStyle(Theme.dim).padding(.horizontal, 4).padding(.top, 4)
            }
        }

        PageSection(text: "稿数")
        let low = cfg.paintRoundsRange.first ?? 3, high = cfg.paintRoundsRange.last ?? 6
        BedtimeChips(options: Array(low...max(low, high)).map { ($0, "\($0) 稿") }, selected: cfg.paintRounds) { n in
            draft.paintRounds = n
        }
        Text(cfg.paintRounds <= 3 ? "外形 → 试看稿 → 成稿" : "外形 → 试看稿 ×\(cfg.paintRounds - 2) → 成稿")
            .font(.system(size: 12.5))
            .foregroundStyle(Theme.dim)
            .padding(.horizontal, 4)
            .padding(.top, 8)

        PageSection(text: "模型")
        modelPicker("paint", modelID: cfg.paintModelID, effort: cfg.paintEffort)
    }

    @ViewBuilder private var spotGroup: some View {
        Rectangle().fill(Theme.dim.opacity(0.16)).frame(height: 0.5).padding(.top, 38)
        Text("小物件")
            .font(.system(size: 20, weight: .regular, design: .serif))
            .foregroundStyle(Theme.text)
            .padding(.horizontal, 4)
            .padding(.top, 18)
        PageGroup {
            PageRow {
                Toggle("写完就画", isOn: $draft.spotsOn)
                .tint(Theme.send)
                .foregroundStyle(Theme.text)
            }
        }
        .padding(.top, 12)
        PageSection(text: "看图改几轮")
        let low = cfg.spotRoundsRange.first ?? 0, high = cfg.spotRoundsRange.last ?? 3
        BedtimeChips(options: Array(low...max(low, high)).map { ($0, $0 == 0 ? "不改" : "\($0) 轮") },
                     selected: cfg.spotRounds) { n in draft.spotRounds = n }
        PageSection(text: "模型")
        modelPicker("spot", modelID: cfg.spotModelID, effort: cfg.spotEffort)
        Rectangle().fill(Theme.dim.opacity(0.16)).frame(height: 0.5).padding(.top, 38)
        Text("留言")
            .font(.system(size: 20, weight: .regular, design: .serif))
            .foregroundStyle(Theme.text)
            .padding(.horizontal, 4)
            .padding(.top, 18)
        PageGroup {
            PageRow {
                Toggle("写完就写留言", isOn: $draft.notesOn)
                .tint(Theme.send)
                .foregroundStyle(Theme.text)
            }
            PageRow {
                Toggle("读到时念出来", isOn: $aloud)
                    .tint(Theme.send)
                    .foregroundStyle(Theme.text)
            }
        }
        .padding(.top, 12)
    }

    /// 画版头 / 小物件各自的模型和 effort；空着是跟写故事一样。prefix 是 paint 或 spot。
    @ViewBuilder private func modelPicker(_ prefix: String, modelID: String, effort: String) -> some View {
        let same = "跟写故事一样" + (cfg.storyChat.map { $0.modelID.isEmpty ? "" : "（\($0.modelID)）" } ?? "")
        Menu {
            Button(same) { setModel(prefix, provider: "", model: "") }
            ForEach(providers, id: \.self) { provider in
                Section(cfg.models.first { $0.providerID == provider }?.providerName ?? "") {
                    ForEach(cfg.models.filter { $0.providerID == provider }) { model in
                        Button(model.modelID) { setModel(prefix, provider: model.providerID, model: model.modelID) }
                    }
                }
            }
        } label: {
            selectLabel(modelID.isEmpty ? same : modelID)
        }
        BedtimeChips(options: [("", "跟着写故事的")] + StoryText.efforts.map { ($0.key, $0.name) },
                     selected: effort) { id in
            if prefix == "paint" { draft.paintEffort = id } else { draft.spotEffort = id }
        }
            .padding(.top, 10)
    }

    private var providers: [String] {
        var seen: [String] = []
        for model in cfg.models where !seen.contains(model.providerID) { seen.append(model.providerID) }
        return seen
    }

    private var chatLabel: String {
        if cfg.chatID.isEmpty {
            let current = cfg.chats.first { $0.id == cfg.currentChatID }
            return "当前聊天" + (current.map { " · " + $0.name } ?? "")
        }
        return cfg.chats.first { $0.id == cfg.chatID }?.name ?? "当前聊天"
    }

    private var lengthText: String {
        let m = Double(cfg.minutes)
        let zh = Int(((cfg.pace["zh"] ?? 200) * m / 100).rounded()) * 100
        let en = Int(((cfg.pace["en"] ?? 133) * m / 100).rounded()) * 100
        return "中文约 \(zh) 字 · English about \(en) words"
    }

    private func selectLabel(_ text: String) -> some View {
        HStack {
            Text(text).foregroundStyle(Theme.text).lineLimit(1)
            Spacer()
            Image(systemName: "chevron.down").font(.system(size: 12, weight: .semibold)).foregroundStyle(Theme.dim)
        }
        .font(.system(size: 15))
        .padding(.horizontal, 15)
        .padding(.vertical, 13)
        .background(RoundedRectangle(cornerRadius: 15, style: .continuous).fill(Theme.bubble))
    }

    private func setChat(_ id: String) {
        draft.chatID = id
        draft.storyChatID = id.isEmpty ? draft.currentChatID : id
    }

    private func setModel(_ prefix: String, provider: String, model: String) {
        if prefix == "paint" { draft.paintProviderID = provider; draft.paintModelID = model }
        else { draft.spotProviderID = provider; draft.spotModelID = model }
    }

    private func saveAll() async -> Bool {
        let patch = changes
        if draft.context["book"] && draft.context.bookID.isEmpty {
            note = "开了「书房」就要选一本书"
            return false
        }
        do {
            if !patch.isEmpty {
                store.config = try await StoryAPI.saveSettings(patch)
            }
            notesAloud = aloud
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
