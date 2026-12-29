import SwiftUI

/// 默认设置：用哪间聊天、effort、听多久、上下文预算、语言、上下文；版头的稿数、模型、effort；
/// 小物件开不开、看图改几轮、模型、effort；留言；朗读的音色和语气。
/// 新纸条先照这一套填，箱子空了的时候也照它。改的先记在 draft 里，右上角「保存」一次存。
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

    private static let keys = StoryConfig.settingKeys + ["language", "context"]

    static func fields(of c: StoryConfig) -> [String: Any] {
        c.settings.merging(["language": c.language, "context": c.context.json]) { a, _ in a }
    }

    /// 跟存着的不一样的那几项。
    private var changes: [String: Any] {
        let now = Self.fields(of: draft), saved = Self.fields(of: store.config)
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
                if let note {
                    Text(note).font(.system(size: 13)).foregroundStyle(Color(hex: 0xC0392B)).padding(.top, 8)
                }
                BedtimeSettingsForm(draft: $draft, budgetText: $budgetText, refresh: refresh, aloud: $aloud,
                                    studio: studio)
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

/// 一整套设置的表：默认设置页和纸条共用。值在 draft 里，改了记回 draft；列表（聊天、模型、音色）也在 draft 里。
/// aloud 给了才有「读到时念出来」（存在这台设备上，只在默认设置里）；studio 给了版头下面写画室装没装好。
/// text 是纸条上写的字，算上下文要用。
struct BedtimeSettingsForm: View {
    @Binding var draft: StoryConfig
    @Binding var budgetText: String
    var refresh = 0
    var aloud: Binding<Bool>? = nil
    var studio: (ready: Bool, fast: Bool, spots: Bool, missing: [String])? = nil
    var text = ""
    @FocusState private var budgetFocused: Bool

    private var cfg: StoryConfig { draft }

    var body: some View {
        content
    }

    @ViewBuilder private var content: some View {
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
        BedtimeChips(options: minuteChoices.map { ($0, "\($0) 分钟") }, selected: cfg.minutes) { m in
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
        BedtimeContextPicker(context: $draft.context, language: cfg.language, text: text, refresh: refresh,
                             budget: draft.budget, chatID: draft.chatID, minutes: draft.minutes)

        headpieceGroup
        spotGroup
        voiceGroup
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
            if let aloud {
                PageRow {
                    Toggle("读到时念出来", isOn: aloud)
                        .tint(Theme.send)
                        .foregroundStyle(Theme.text)
                }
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

    @ViewBuilder private var voiceGroup: some View {
        Rectangle().fill(Theme.dim.opacity(0.16)).frame(height: 0.5).padding(.top, 38)
        Text("朗读")
            .font(.system(size: 20, weight: .regular, design: .serif))
            .foregroundStyle(Theme.text)
            .padding(.horizontal, 4)
            .padding(.top, 18)
        BedtimeVoicePicker(voices: cfg.voices, followName: cfg.followVoiceName, tagsSupported: cfg.tagsSupported,
                           taggerReady: cfg.taggerReady, voice: $draft.voice, bodyTone: $draft.bodyTone,
                           noteTone: $draft.noteTone)
    }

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

    private var chatLabel: String {
        if cfg.chatID.isEmpty {
            let current = cfg.chats.first { $0.id == cfg.currentChatID }
            return "当前聊天" + (current.map { " · " + $0.name } ?? "")
        }
        return cfg.chats.first { $0.id == cfg.chatID }?.name ?? "已删掉的聊天"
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
}

/// 朗读：音色（跟着语音服务，或音色库里固定一个）、正文和留言各加哪档语气。
/// 默认设置、纸条、本篇设置里「再念一份」都用它。
struct BedtimeVoicePicker: View {
    let voices: [StoryVoice]
    let followName: String
    let tagsSupported: Bool
    let taggerReady: Bool
    @Binding var voice: String
    @Binding var bodyTone: String
    @Binding var noteTone: String

    var body: some View {
        PageSection(text: "音色")
        Menu {
            Button(followLabel) { voice = "" }
            ForEach(voices) { item in
                Button(item.name) { voice = item.id }
            }
        } label: {
            HStack {
                Text(voiceLabel).foregroundStyle(Theme.text).lineLimit(1)
                Spacer()
                Image(systemName: "chevron.down").font(.system(size: 12, weight: .semibold)).foregroundStyle(Theme.dim)
            }
            .font(.system(size: 15))
            .padding(.horizontal, 15)
            .padding(.vertical, 13)
            .background(RoundedRectangle(cornerRadius: 15, style: .continuous).fill(Theme.bubble))
        }
        tone("正文语气", $bodyTone)
        tone("留言语气", $noteTone)
    }

    private var followLabel: String { "跟着语音服务" + (followName.isEmpty ? "" : "（\(followName)）") }

    private var voiceLabel: String {
        if voice.isEmpty { return followLabel }
        return voices.first { $0.id == voice }?.name ?? "已不在音色库里"
    }

    @ViewBuilder private func tone(_ title: String, _ value: Binding<String>) -> some View {
        PageSection(text: title)
        BedtimeChips(options: StoryText.tones.map { ($0.key, $0.name) }, selected: value.wrappedValue) { value.wrappedValue = $0 }
        let hint = !tagsSupported ? "语音模型不认标签，原文照念"
            : value.wrappedValue == "tags" && !taggerReady ? "没选加语气的小模型，按只保持轻声念" : ""
        if !hint.isEmpty {
            Text(hint)
                .font(.system(size: 12.5))
                .foregroundStyle(Theme.dim)
                .padding(.horizontal, 4)
                .padding(.top, 8)
        }
    }
}
