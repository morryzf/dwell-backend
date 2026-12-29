import AVFoundation
import SwiftUI

/// 「语音服务」：照网页的 #ttsSheet。两位助手各选各的音色和朗读方式；音色库和 ElevenLabs 连接两位共用。
/// 改的先留在页面上，右上角「保存」一次存；没改就只有返回。
struct TTSSettings: View {
    /// 这页能改的东西：拿来跟存着的比。
    struct Fields: Equatable {
        var activeVoiceID = ""
        var modelID = ""
        var readMode = "plain"
        var autoPlay = false
        var tagKey = ""
        var tagNote = ""
        var voices: [Voice] = []
        var name = "ElevenLabs"
        var baseURL = "https://api.elevenlabs.io"
        var token = ""
    }

    struct Voice: Identifiable, Hashable {
        let id: String
        let name: String
        let voiceID: String
        let previewURL: String

        init(json: [String: Any]) {
            id = json["id"] as? String ?? json["voice_id"] as? String ?? UUID().uuidString
            name = json["name"] as? String ?? ""
            voiceID = json["voice_id"] as? String ?? ""
            previewURL = json["preview_url"] as? String ?? ""
        }

        var payload: [String: Any] {
            ["id": id, "name": name, "voice_id": voiceID, "preview_url": previewURL]
        }
    }

    struct CatalogModel: Identifiable, Hashable {
        let id: String
        let name: String
    }

    @EnvironmentObject private var store: ChatStore
    @State private var assistant = "cloudy"
    @State private var voices: [Voice] = []
    @State private var activeVoiceID = ""
    @State private var modelID = ""
    @State private var modelName = ""
    @State private var readMode = "plain"
    @State private var autoPlay = false
    @State private var hasKey = false
    @State private var name = "ElevenLabs"
    @State private var baseURL = "https://api.elevenlabs.io"
    @State private var token = ""
    @State private var models: [CatalogModel] = []
    @State private var catalogVoices: [Voice] = []
    @State private var showVoiceCatalog = false
    @State private var cacheText = ""
    @State private var message = ""
    // 语气（两位共用）：点语音时先让一个小模型往要念的字里加 [softly] 这种标记，只有 v4 / v3 认。
    @State private var tagModels: [TagModel] = []
    @State private var tagKey = ""
    @State private var tagNote = ""
    /// 服务器说的；旧版服务器不给就是 nil，什么都不说。
    @State private var serverTagsSupported: Bool?
    @State private var saved: Fields?
    @State private var pendingAssistant: String?
    @State private var tagLast = ""
    @State private var tagLastNote = ""
    @StateObject private var preview = PreviewPlayer()

    struct TagModel: Identifiable, Hashable {
        let providerID: String
        let providerName: String
        let modelID: String
        var id: String { providerID + "\n" + modelID }
    }

    private var assistantName: String {
        store.assistant?.all.first { $0.id == assistant }?.name ?? (assistant == "chatgpt" ? "ChatGPT" : "Cloudy")
    }

    private var activeVoice: Voice? { voices.first { $0.id == activeVoiceID } }

    private var fields: Fields {
        Fields(activeVoiceID: activeVoiceID, modelID: modelID, readMode: readMode,
               autoPlay: autoPlay, tagKey: tagKey, tagNote: tagNote, voices: voices, name: name, baseURL: baseURL,
               token: token.trimmingCharacters(in: .whitespaces))
    }

    private var dirty: Bool { saved.map { $0 != fields } ?? false }

    /// 认不认语气标记照现在选的模型算（跟服务器同一条规矩）；没有模型才听服务器的。
    private var tagsSupported: Bool? {
        guard !modelID.isEmpty else { return serverTagsSupported }
        return ["eleven_v4", "eleven_v3"].contains { modelID == $0 || modelID.hasPrefix($0 + "_") }
    }

    var body: some View {
        List {
            Section {
                Picker("助手", selection: Binding(get: { assistant }, set: { next in
                    if dirty { pendingAssistant = next } else { assistant = next }
                })) {
                    ForEach(store.assistant?.all ?? []) { item in Text(item.name).tag(item.id) }
                }
                .pickerStyle(.segmented)
            }
            .listRowBackground(Color.clear)
            .listRowInsets(EdgeInsets())

            Section {
                HStack(spacing: 14) {
                    Button {
                        if let voice = activeVoice { preview.toggle(voice.previewURL) }
                    } label: {
                        Image(systemName: preview.playingURL == activeVoice?.previewURL && preview.playingURL != nil
                              ? "pause.fill" : "play.fill")
                            .font(.system(size: 18))
                            .foregroundStyle(Theme.dim)
                            .frame(width: 44, height: 44)
                            .background(Circle().fill(Theme.roundButton))
                    }
                    .buttonStyle(.plain)
                    .disabled(activeVoice?.previewURL.isEmpty ?? true)
                    VStack(alignment: .leading, spacing: 2) {
                        Text("\(assistantName) 的声音").font(.system(size: 12.5)).foregroundStyle(Theme.dim)
                        Text(activeVoice?.name ?? "先在音色库里添加一个音色").font(.system(size: 16))
                        if activeVoice == nil {
                            Text("还没有选音色，语音回复先用不了了").font(.system(size: 12.5)).foregroundStyle(Theme.dim)
                        }
                    }
                    .foregroundStyle(Theme.text)
                }
            }
            .listRowBackground(Theme.accent.opacity(0.22))

            Section("朗读") {
                if models.isEmpty {
                    HStack {
                        Text("语音模型")
                        Spacer()
                        Text(modelName.isEmpty ? modelID : modelName).foregroundStyle(Theme.dim)
                    }
                } else {
                    Picker("语音模型", selection: $modelID) {
                        ForEach(models) { model in Text(model.name).tag(model.id) }
                    }
                    .onChange(of: modelID) { _, id in
                        modelName = models.first { $0.id == id }?.name ?? id
                    }
                }
                Picker("朗读范围", selection: $readMode) {
                    Text("仅正体").tag("plain")
                    Text("含斜体").tag("plain_and_italic")
                }
                .pickerStyle(.segmented)
                Toggle(isOn: $autoPlay) {
                    VStack(alignment: .leading) {
                        Text("自动朗读")
                        Text("回复完就播").font(.system(size: 12.5)).foregroundStyle(Theme.dim)
                    }
                }
                .tint(Theme.send)
            }

            Section("语气 · 两位共用") {
                Picker("加语气的模型", selection: $tagKey) {
                    Text("不加").tag("")
                    ForEach(tagModels) { model in
                        Text(model.modelID + " · " + model.providerName).tag(model.id)
                    }
                }
                VStack(alignment: .leading, spacing: 6) {
                    Text("他的声音").font(.system(size: 13)).foregroundStyle(Theme.dim)
                    TextField("", text: $tagNote, axis: .vertical)
                        .lineLimit(2...5)
                }
                if tagsSupported == false {
                    Text("现在的语音模型不认语气标记（要 v4 或 v3）")
                        .font(.system(size: 13)).foregroundStyle(Theme.dim)
                }
                if !tagLast.isEmpty {
                    VStack(alignment: .leading, spacing: 4) {
                        Text("上一次").font(.system(size: 12.5)).foregroundStyle(Theme.dim)
                        Text(tagLast + (tagLastNote.isEmpty ? "" : "（\(tagLastNote)）"))
                            .font(.system(size: 14))
                            .textSelection(.enabled)
                    }
                }
            }

            Section("音色库 · 两位共用") {
                ForEach(voices) { voice in
                    Button {
                        activeVoiceID = voice.id
                    } label: {
                        HStack {
                            Text(voice.name).foregroundStyle(Theme.text)
                            Spacer()
                            if voice.id == activeVoiceID {
                                Image(systemName: "checkmark").foregroundStyle(Theme.accent)
                            }
                        }
                    }
                    .swipeActions {
                        Button("移除", role: .destructive) {
                            voices.removeAll { $0.id == voice.id }
                            if activeVoiceID == voice.id { activeVoiceID = voices.first?.id ?? "" }
                        }
                    }
                }
                Button {
                    Task { await loadCatalog() }
                    showVoiceCatalog = true
                } label: {
                    Label("从 ElevenLabs 添加音色", systemImage: "plus")
                        .foregroundStyle(Theme.send)
                }
                .disabled(!hasKey)
            }

            Section {
                TextField("名称", text: $name)
                SecureField(hasKey ? "API Key 已保存 · 不换就留空" : "输入 ElevenLabs API Key", text: $token)
                TextField("API 基址", text: $baseURL)
                    .keyboardType(.URL)
                    .textInputAutocapitalization(.never)
                    .autocorrectionDisabled()
            } header: {
                HStack {
                    Text("连接 · 两位共用")
                    Spacer()
                    Text(hasKey ? "● 已连接" : "● 需要 API Key")
                        .foregroundStyle(hasKey ? MemoryStyle.sage : Theme.dim)
                }
            } footer: {
                Text("API Key 经服务器加密后保存，之后只能看到「已保存」。")
            }

            Section {
                HStack {
                    Text("语音缓存")
                    Spacer()
                    Text(cacheText).foregroundStyle(Theme.dim)
                }
                Button("清空缓存", role: .destructive) {
                    Task {
                        _ = try? await API.shared.request("DELETE", "api/tts/cache")
                        await loadCache()
                    }
                }
            } footer: {
                if !message.isEmpty { Text(message) }
            }
        }
        .modifier(SheetListStyle())
        .navigationTitle("语音服务")
        .navigationBarTitleDisplayMode(.inline)
        .saveBar(dirty: dirty, save: saveAll)
        .confirmationDialog("还没保存", isPresented: Binding(get: { pendingAssistant != nil },
                                                            set: { if !$0 { pendingAssistant = nil } }),
                            titleVisibility: .visible) {
            Button("保存") {
                Task {
                    let next = pendingAssistant
                    pendingAssistant = nil
                    if await saveAll(), let next { assistant = next }
                }
            }
            Button("不保存", role: .destructive) {
                if let next = pendingAssistant { assistant = next }
                pendingAssistant = nil
            }
            Button("取消", role: .cancel) { pendingAssistant = nil }
        }
        .onAppear { assistant = store.assistant?.id ?? "cloudy" }
        .task(id: assistant) { await load() }
        .onDisappear { preview.stop() }
        .sheet(isPresented: $showVoiceCatalog) {
            VoiceCatalogSheet(voices: catalogVoices, have: Set(voices.map(\.voiceID)), preview: preview) { picked in
                voices.append(picked)
                if activeVoiceID.isEmpty { activeVoiceID = picked.id }
            }
        }
    }

    // MARK: - 读写

    private func load() async {
        guard let json = try? await API.shared.request("GET", "api/tts/config", query: ["assistant": assistant]) else { return }
        voices = (json["voices"] as? [[String: Any]] ?? []).map(Voice.init(json:))
        activeVoiceID = json["active_voice_id"] as? String ?? ""
        modelID = json["model_id"] as? String ?? ""
        modelName = json["model_name"] as? String ?? modelID
        readMode = json["read_mode"] as? String ?? "plain"
        autoPlay = json["auto_play"] as? Bool ?? false
        hasKey = json["has_key"] as? Bool ?? false
        name = json["name"] as? String ?? "ElevenLabs"
        baseURL = json["base_url"] as? String ?? "https://api.elevenlabs.io"
        token = ""
        readTags(json)
        saved = fields
        await loadCache()
        if hasKey && models.isEmpty { await loadCatalog() }
    }

    private func loadCatalog() async {
        guard let json = try? await API.shared.request("GET", "api/tts/catalog") else { return }
        models = (json["models"] as? [[String: Any]] ?? []).map {
            CatalogModel(id: $0["model_id"] as? String ?? "", name: $0["name"] as? String ?? "")
        }
        // 当前选的模型不在目录里（比如手填过）也要留着，不然 Picker 会是空的。
        if !modelID.isEmpty && !models.contains(where: { $0.id == modelID }) {
            models.insert(CatalogModel(id: modelID, name: modelName.isEmpty ? modelID : modelName), at: 0)
        }
        catalogVoices = (json["voices"] as? [[String: Any]] ?? []).map(Voice.init(json:))
    }

    private func loadCache() async {
        guard let json = try? await API.shared.request("GET", "api/tts/cache") else { return }
        let bytes = json["bytes"] as? Int ?? 0
        let files = json["files"] as? Int ?? 0
        cacheText = "\(files) 条 · " + ByteCountFormatter.string(fromByteCount: Int64(bytes), countStyle: .file)
    }

    /// 一次存：只带跟存着的不一样的那几项。连接换了，存好再去拉一遍目录。
    private func saveAll() async -> Bool {
        guard let base = saved else { return true }
        let now = fields
        var body: [String: Any] = ["assistant": assistant]
        if now.activeVoiceID != base.activeVoiceID { body["active_voice_id"] = now.activeVoiceID }
        // 名字跟着模型走（选模型时从目录里带出来），不单算一项改动。
        if now.modelID != base.modelID {
            body["model_id"] = now.modelID
            body["model_name"] = modelName
        }
        if now.readMode != base.readMode { body["read_mode"] = now.readMode }
        if now.autoPlay != base.autoPlay { body["auto_play"] = now.autoPlay }
        if now.tagKey != base.tagKey {
            let picked = tagModels.first { $0.id == now.tagKey }
            body["tag_provider_id"] = picked?.providerID ?? ""
            body["tag_model_id"] = picked?.modelID ?? ""
        }
        if now.tagNote != base.tagNote { body["tag_note"] = now.tagNote.trimmingCharacters(in: .whitespacesAndNewlines) }
        if now.voices != base.voices { body["voices"] = now.voices.map(\.payload) }
        let connection = now.name != base.name || now.baseURL != base.baseURL || !now.token.isEmpty
        if now.name != base.name { body["name"] = now.name }
        if now.baseURL != base.baseURL { body["base_url"] = now.baseURL }
        if !now.token.isEmpty { body["token"] = now.token }
        do {
            let json = try await API.shared.request("POST", "api/tts/config", body: body)
            hasKey = json["has_key"] as? Bool ?? hasKey
            voices = (json["voices"] as? [[String: Any]] ?? []).map(Voice.init(json:))
            activeVoiceID = json["active_voice_id"] as? String ?? activeVoiceID
            readTags(json)
            token = ""
            saved = fields
            message = ""
            if connection && hasKey { await loadCatalog() }
            return true
        } catch {
            message = "没存上：" + error.localizedDescription
            return false
        }
    }

    private func readTags(_ json: [String: Any]) {
        var list = (json["tag_models"] as? [[String: Any]] ?? []).map {
            TagModel(providerID: $0["provider_id"] as? String ?? "", providerName: $0["provider_name"] as? String ?? "",
                     modelID: $0["model_id"] as? String ?? "")
        }
        let provider = json["tag_provider_id"] as? String ?? ""
        let model = json["tag_model_id"] as? String ?? ""
        if !model.isEmpty && !list.contains(where: { $0.providerID == provider && $0.modelID == model }) {
            list.append(TagModel(providerID: provider, providerName: "已不在模型列表里", modelID: model))
        }
        tagModels = list
        tagKey = model.isEmpty ? "" : provider + "\n" + model
        tagNote = json["tag_note"] as? String ?? ""
        serverTagsSupported = json["tags_supported"] as? Bool
        tagLast = json["tag_last"] as? String ?? ""
        tagLastNote = json["tag_last_note"] as? String ?? ""
    }
}

/// 从 ElevenLabs 的音色目录里挑一个加进音色库，可以先试听。
private struct VoiceCatalogSheet: View {
    let voices: [TTSSettings.Voice]
    let have: Set<String>
    @ObservedObject var preview: PreviewPlayer
    let onPick: (TTSSettings.Voice) -> Void

    @Environment(\.dismiss) private var dismiss
    @State private var search = ""

    var body: some View {
        NavigationStack {
            List {
                if voices.isEmpty {
                    Text("正在读取 ElevenLabs 的音色…").foregroundStyle(Theme.dim)
                }
                ForEach(voices.filter { search.isEmpty || $0.name.localizedCaseInsensitiveContains(search) }) { voice in
                    HStack {
                        Button {
                            preview.toggle(voice.previewURL)
                        } label: {
                            Image(systemName: preview.playingURL == voice.previewURL ? "pause.fill" : "play.fill")
                                .foregroundStyle(Theme.accent)
                                .frame(width: 30)
                        }
                        .buttonStyle(.borderless)
                        .disabled(voice.previewURL.isEmpty)
                        Text(voice.name).foregroundStyle(Theme.text)
                        Spacer()
                        if have.contains(voice.voiceID) {
                            Text("已添加").foregroundStyle(Theme.dim)
                        } else {
                            Button("添加") {
                                onPick(voice)
                                dismiss()
                            }
                            .buttonStyle(.borderless)
                            .foregroundStyle(Theme.send)
                        }
                    }
                }
            }
            .searchable(text: $search, prompt: "搜索音色")
            .modifier(SheetListStyle())
            .navigationTitle("从 ElevenLabs 添加")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("关闭") { dismiss() } }
            }
            .tint(Theme.text)
        }
    }
}

/// 试听 ElevenLabs 给的 preview_url（公开地址，直接流式播）。
@MainActor
final class PreviewPlayer: ObservableObject {
    @Published private(set) var playingURL: String?
    private var player: AVPlayer?
    private var endObserver: NSObjectProtocol?

    func toggle(_ urlString: String) {
        if playingURL == urlString {
            stop()
            return
        }
        stop()
        guard let url = URL(string: urlString) else { return }
        try? AVAudioSession.sharedInstance().setCategory(.playback)
        let item = AVPlayerItem(url: url)
        let player = AVPlayer(playerItem: item)
        endObserver = NotificationCenter.default.addObserver(
            forName: .AVPlayerItemDidPlayToEndTime, object: item, queue: .main
        ) { [weak self] _ in
            Task { @MainActor in self?.stop() }
        }
        self.player = player
        playingURL = urlString
        player.play()
    }

    func stop() {
        player?.pause()
        player = nil
        playingURL = nil
        if let endObserver { NotificationCenter.default.removeObserver(endObserver) }
        endObserver = nil
    }
}
