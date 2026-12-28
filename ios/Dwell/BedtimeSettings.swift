import SwiftUI

/// 默认设置：用哪间聊天、effort、听多久、上下文预算、语言、上下文；版头的稿数、模型、effort；
/// 小物件开不开、看图改几轮、模型、effort。
/// 新纸条和箱子空了的时候都照这一套。每改一样就存。
struct BedtimeSettings: View {
    @EnvironmentObject private var store: BedtimeStore
    @AppStorage(StoryPlayer.notesAloudKey) private var notesAloud = true
    @State private var ready = false
    @State private var note: String?
    @State private var budgetText = ""
    @State private var refresh = 0
    @State private var studio: (ready: Bool, fast: Bool, spots: Bool, missing: [String])?
    @FocusState private var budgetFocused: Bool

    private var cfg: StoryConfig { store.config }

    var body: some View {
        PageScaffold(title: "默认设置", subtitle: "") {
            if ready {
                content
            } else {
                Text(note ?? "…").font(.system(size: 14)).foregroundStyle(Theme.dim).padding(.top, 20)
            }
        }
        .task {
            await store.reload()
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
            Button("当前聊天" + (current.map { " · " + $0.name } ?? "")) { Task { await save(["chat_id": ""]) } }
            ForEach(cfg.chats) { chat in
                Button(chat.name + (chat.archived ? "（已归档）" : "")) { Task { await save(["chat_id": chat.id]) } }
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
                     selected: cfg.effort) { id in Task { await save(["effort": id]) } }

        PageSection(text: "听多久")
        BedtimeChips(options: [10, 15, 20, 25, 30].map { ($0, "\($0) 分钟") }, selected: cfg.minutes) { m in
            Task { await save(["minutes": m]) }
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
                .onSubmit { Task { await saveBudget() } }
                .onChange(of: budgetFocused) { _, focused in
                    if !focused { Task { await saveBudget() } }
                }
        }

        PageSection(text: "语言")
        BedtimeChips(options: StoryText.languages.map { ($0.key, $0.name) }, selected: cfg.language) { lang in
            Task { await save(["language": lang]) }
        }

        PageSection(text: "上下文")
        BedtimeContextPicker(context: Binding(get: { store.config.context }, set: { next in
            store.config.context = next
            Task { await save(["context": next.json], refreshPreview: false) }
        }), language: cfg.language, refresh: refresh)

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
            Task { await save(["paint_rounds": n]) }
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
                Toggle("写完就画", isOn: Binding(get: { cfg.spotsOn }, set: { on in
                    store.config.spotsOn = on
                    Task { await save(["spots_on": on]) }
                }))
                .tint(Theme.send)
                .foregroundStyle(Theme.text)
            }
        }
        .padding(.top, 12)
        PageSection(text: "看图改几轮")
        let low = cfg.spotRoundsRange.first ?? 0, high = cfg.spotRoundsRange.last ?? 3
        BedtimeChips(options: Array(low...max(low, high)).map { ($0, $0 == 0 ? "不改" : "\($0) 轮") },
                     selected: cfg.spotRounds) { n in Task { await save(["spot_rounds": n]) } }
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
                Toggle("写完就写留言", isOn: Binding(get: { cfg.notesOn }, set: { on in
                    store.config.notesOn = on
                    Task { await save(["notes_on": on]) }
                }))
                .tint(Theme.send)
                .foregroundStyle(Theme.text)
            }
            PageRow {
                Toggle("读到时念出来", isOn: $notesAloud)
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
            Button(same) {
                Task { await save([prefix + "_provider_id": "", prefix + "_model_id": ""]) }
            }
            ForEach(providers, id: \.self) { provider in
                Section(cfg.models.first { $0.providerID == provider }?.providerName ?? "") {
                    ForEach(cfg.models.filter { $0.providerID == provider }) { model in
                        Button(model.modelID) {
                            Task { await save([prefix + "_provider_id": model.providerID, prefix + "_model_id": model.modelID]) }
                        }
                    }
                }
            }
        } label: {
            selectLabel(modelID.isEmpty ? same : modelID)
        }
        BedtimeChips(options: [("", "跟着写故事的")] + StoryText.efforts.map { ($0.key, $0.name) },
                     selected: effort) { id in Task { await save([prefix + "_effort": id]) } }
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

    private func saveBudget() async {
        guard let value = Int(budgetText.filter(\.isNumber)), value != cfg.budget else {
            budgetText = String(cfg.budget)
            return
        }
        await save(["budget": value])
        budgetText = String(store.config.budget)
    }

    private func save(_ body: [String: Any], refreshPreview: Bool = true) async {
        do {
            let fresh = try await StoryAPI.saveSettings(body)
            // 上下文开关是这页自己在改：不拿回话盖掉，免得连点两下时跳回去。
            let context = store.config.context
            store.config = fresh
            if body["context"] != nil { store.config.context = context }
            note = nil
            if refreshPreview { refresh += 1 }
        } catch {
            note = error.localizedDescription
        }
    }
}
