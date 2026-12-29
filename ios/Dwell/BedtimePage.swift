import SwiftUI

/// 「Bedtime」：睡前故事。书架 → 投稿箱 → 纸条；讲一个；读故事、听故事；
/// 右上角在书架是默认设置，在一篇故事里是这一篇的设置。跟网页同一套接口。
enum BedtimeRoute: Hashable {
    case box
    case slip(StorySlip?)
    case story(String)
    case storySettings(String)
    case settings
}

/// 几页共用的：书、指令库、默认的语言和上下文（新纸条照这个填）。
@MainActor
final class BedtimeStore: ObservableObject {
    @Published var config = StoryConfig()
    @Published var loaded = false

    func ensure() async {
        guard !loaded else { return }
        await reload()
    }

    func reload() async {
        if let fresh = try? await StoryAPI.settings() {
            config = fresh
            loaded = true
        }
    }
}

struct BedtimePage: View {
    @StateObject private var store = BedtimeStore()
    @State private var path: [BedtimeRoute] = []

    var body: some View {
        NavigationStack(path: $path) {
            BedtimeShelf(path: $path)
                .toolbar(.hidden, for: .navigationBar)
                .navigationDestination(for: BedtimeRoute.self) { route in
                    Group {
                        switch route {
                        case .box: BedtimeBox(path: $path)
                        case .slip(let slip): BedtimeSlipEditor(slip: slip, path: $path)
                        case .story(let id): BedtimeStoryView(storyID: id, path: $path)
                        case .storySettings(let id): BedtimeStorySettings(storyID: id, path: $path)
                        case .settings: BedtimeSettings()
                        }
                    }
                    .toolbar(.hidden, for: .navigationBar)
                }
        }
        .environmentObject(store)
        .task { await store.ensure() }
    }
}

// MARK: - 共用的小东西

/// 网页的 .chip：一排可以选一个的小胶囊。
struct BedtimeChips<ID: Hashable>: View {
    /// （值, 显示的字）
    let options: [(ID, String)]
    let selected: ID
    let pick: (ID) -> Void

    var body: some View {
        FlowLayout(spacing: 8) {
            ForEach(options.indices, id: \.self) { i in
                let on = options[i].0 == selected
                Button { pick(options[i].0) } label: {
                    Text(options[i].1)
                        .font(.system(size: 14))
                        .foregroundStyle(on ? Theme.background : Theme.text)
                        .padding(.horizontal, 14)
                        .padding(.vertical, 8)
                        .background(Capsule().fill(on ? Theme.text : Theme.bubble))
                        .overlay(Capsule().stroke(on ? .clear : Theme.bubbleBorder, lineWidth: 1))
                }
                .buttonStyle(.plain)
            }
        }
    }
}

/// 网页的 .st-actions 按钮：整行宽的圆角块。
struct BedtimeButton: View {
    enum Kind { case primary, plain, danger }
    let title: String
    var kind: Kind = .plain
    var busy = false
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            Text(title)
                .font(.system(size: 15))
                .foregroundStyle(kind == .primary ? Theme.background : kind == .danger ? Color(hex: 0xC0392B) : Theme.text)
                .frame(maxWidth: .infinity)
                .padding(.vertical, 13)
                .background(RoundedRectangle(cornerRadius: 13, style: .continuous)
                    .fill(kind == .primary ? Theme.text : Theme.bubble))
                .opacity(busy ? 0.4 : 1)
        }
        .buttonStyle(BedtimePressStyle())
        .disabled(busy)
    }
}

struct BedtimePressStyle: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .scaleEffect(configuration.isPressed ? 0.97 : 1)
            .animation(.easeOut(duration: 0.15), value: configuration.isPressed)
    }
}

/// 一行小标签（语言、状态、置顶）。
struct BedtimeTag: View {
    let text: String
    var warn = false

    var body: some View {
        Text(text)
            .font(.system(size: 11))
            .foregroundStyle(warn ? Color(hex: 0xC0392B) : Theme.dim)
            .padding(.horizontal, 6)
            .padding(.vertical, 2)
            .background(RoundedRectangle(cornerRadius: 6, style: .continuous).fill(Theme.dim.opacity(0.12)))
    }
}

/// 右上角的圆按钮（设置）。
struct BedtimeCornerButton: View {
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            Image(systemName: "slider.horizontal.3")
                .font(.system(size: 17))
                .foregroundStyle(Theme.text)
                .frame(width: 40, height: 40)
        }
        .buttonStyle(.plain)
        .accessibilityLabel("设置")
    }
}

// MARK: - 书架

struct BedtimeShelf: View {
    @Binding var path: [BedtimeRoute]
    @State private var home = StoryAPI.rememberedHome() ?? StoryHome()
    @State private var loaded = false
    @State private var failed: String?
    @State private var telling = false
    @State private var note: String?

    var body: some View {
        PageScaffold(title: "睡前故事",
                     subtitle: home.slips > 0 ? "投稿箱里还有 \(home.slips) 张" : "投稿箱空了，他会自己挑") {
            BedtimeCornerButton { path.append(.settings) }
        } content: {
            tellButton.padding(.top, 14)
            if home.active == nil, let next = home.nextSlip {
                Text("下一张：" + next.text)
                    .font(.system(size: 13))
                    .foregroundStyle(Theme.dim)
                    .lineLimit(2)
                    .padding(.horizontal, 4)
                    .padding(.top, 8)
            }
            if let note {
                Text(note).font(.system(size: 13)).foregroundStyle(Color(hex: 0xC0392B)).padding(.top, 8)
            }

            PageSection(text: "投稿箱")
            PageGroup {
                Button { path.append(.box) } label: {
                    PageRow {
                        Text("投稿箱").foregroundStyle(Theme.text)
                        Spacer()
                        Text("\(home.slips) 张").foregroundStyle(Theme.dim)
                        Image(systemName: "chevron.right").font(.system(size: 12)).foregroundStyle(Theme.dim)
                    }
                }
                .buttonStyle(.plain)
                PageDivider()
                Button { path.append(.slip(nil)) } label: {
                    PageRow {
                        Image(systemName: "plus").foregroundStyle(Theme.dim)
                        Text("投一张").foregroundStyle(Theme.dim)
                        Spacer()
                    }
                }
                .buttonStyle(.plain)
            }

            PageSection(text: "讲过的")
            if home.items.isEmpty {
                Text(loaded ? "还没有讲过故事" : (failed ?? "翻开故事书…"))
                    .font(.system(size: 14))
                    .foregroundStyle(Theme.dim)
                    .padding(.horizontal, 4)
            } else {
                PageGroup {
                    ForEach(Array(home.items.enumerated()), id: \.element.id) { index, item in
                        if index > 0 { PageDivider() }
                        Button { path.append(.story(item.id)) } label: { row(item) }
                            .buttonStyle(.plain)
                    }
                }
            }
        }
        .refreshable { await load() }
        .task {
            await load()
            // 有一篇在写：隔几秒看一眼，写完了书架上跟着变。
            while !Task.isCancelled && home.active != nil {
                try? await Task.sleep(nanoseconds: 3_000_000_000)
                await load()
            }
        }
    }

    private var tellButton: some View {
        Button {
            if let active = home.active { path.append(.story(active.id)); return }
            Task { await tell() }
        } label: {
            Text(home.active.map { (StoryText.status[$0.status] ?? "正在写") + "…" } ?? (telling ? "叫他来了…" : "讲一个"))
                .font(.system(size: 17, weight: .regular, design: .serif))
                .foregroundStyle(Theme.background)
                .frame(maxWidth: .infinity)
                .padding(.vertical, 16)
                .background(RoundedRectangle(cornerRadius: 16, style: .continuous).fill(Theme.text))
        }
        .buttonStyle(BedtimePressStyle())
        .disabled(telling)
    }

    private func row(_ item: Story) -> some View {
        PageRow {
            VStack(alignment: .leading, spacing: 5) {
                Text(item.title.isEmpty ? (item.status == "error" ? "没写成的一篇" : "还没有标题") : item.title)
                    .foregroundStyle(Theme.text)
                    .lineLimit(2)
                    .multilineTextAlignment(.leading)
                HStack(spacing: 6) {
                    BedtimeTag(text: StoryText.language(item.language))
                    if let status = StoryText.status[item.status] {
                        BedtimeTag(text: status, warn: item.status == "error")
                    }
                    Text(StoryText.date(item.made) + (item.synopsis.isEmpty ? "" : " · " + item.synopsis))
                        .font(.system(size: 12))
                        .foregroundStyle(Theme.dim)
                        .lineLimit(1)
                }
            }
            Spacer(minLength: 0)
        }
    }

    private func load() async {
        do {
            home = try await StoryAPI.home()
            loaded = true
            failed = nil
        } catch {
            failed = error.localizedDescription
        }
    }

    private func tell() async {
        telling = true
        note = nil
        defer { telling = false }
        do {
            let story = try await StoryAPI.tell()
            path.append(.story(story.id))
            await load()
        } catch {
            note = error.localizedDescription
        }
    }
}

// MARK: - 投稿箱

struct BedtimeBox: View {
    @Binding var path: [BedtimeRoute]
    @EnvironmentObject private var store: BedtimeStore
    @State private var slips: [StorySlip] = []
    @State private var loaded = false
    @State private var failed: String?

    var body: some View {
        PageScaffold(title: "投稿箱", subtitle: "\(slips.count) 张") {
            PageGroup {
                Button { path.append(.slip(nil)) } label: {
                    PageRow {
                        Image(systemName: "plus").foregroundStyle(Theme.dim)
                        Text("投一张").foregroundStyle(Theme.dim)
                        Spacer()
                    }
                }
                .buttonStyle(.plain)
                ForEach(slips) { slip in
                    PageDivider()
                    Button { path.append(.slip(slip)) } label: { row(slip) }
                        .buttonStyle(.plain)
                }
            }
            .padding(.top, 14)
            if let failed {
                Text(failed).font(.system(size: 13)).foregroundStyle(Theme.dim).padding(.top, 10)
            }
        }
        .refreshable { await load() }
        .task { await load() }
    }

    private func row(_ slip: StorySlip) -> some View {
        PageRow {
            VStack(alignment: .leading, spacing: 5) {
                Text(slip.text)
                    .foregroundStyle(Theme.text)
                    .lineLimit(2)
                    .multilineTextAlignment(.leading)
                HStack(spacing: 6) {
                    BedtimeTag(text: StoryText.language(slip.language))
                    if slip.pinned { BedtimeTag(text: "置顶") }
                    let chips = StoryText.chips.filter { slip.context[$0.key] }.map(\.name)
                    Text(chips.isEmpty ? "什么都不带" : chips.joined(separator: " · "))
                        .font(.system(size: 12))
                        .foregroundStyle(Theme.dim)
                        .lineLimit(1)
                }
            }
            Spacer(minLength: 0)
        }
    }

    private func load() async {
        do {
            var config = store.config
            slips = try await StoryAPI.slips(into: &config)
            store.config.books = config.books
            store.config.instructions = config.instructions
            store.config.chatInstructionIDs = config.chatInstructionIDs
            loaded = true
            failed = nil
        } catch {
            failed = error.localizedDescription
        }
    }
}

// MARK: - 纸条

struct BedtimeSlipEditor: View {
    let slip: StorySlip?
    @Binding var path: [BedtimeRoute]
    @EnvironmentObject private var store: BedtimeStore
    @Environment(\.dismiss) private var dismiss

    @State private var text = ""
    @State private var pinned = false
    /// 纸条自己那一整套：新写的照默认填好；列表（聊天、模型、音色）也在里面。
    @State private var draft = StoryConfig()
    @State private var budgetText = ""
    @State private var ready = false
    @State private var busy = false
    @State private var note: String?
    @State private var confirmDelete = false
    @FocusState private var focused: Bool
    /// 打开时的样子；跟它不一样才算改了（新纸条写了字才算）。
    @State private var baseText = ""
    @State private var basePinned = false
    @State private var baseFields: [String: Any] = [:]

    private var dirty: Bool {
        guard ready else { return false }
        if slip == nil { return !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty }
        return text != baseText || pinned != basePinned
            || !NSDictionary(dictionary: BedtimeSettings.fields(of: draft)).isEqual(to: baseFields)
    }

    var body: some View {
        PageScaffold(title: slip == nil ? "投一张" : "这张纸条", subtitle: "") {
            TextField("想听什么", text: $text, axis: .vertical)
                .lineLimit(3...8)
                .font(.system(size: 16))
                .foregroundStyle(Theme.text)
                .focused($focused)
                .padding(.horizontal, 15)
                .padding(.vertical, 13)
                .background(RoundedRectangle(cornerRadius: 15, style: .continuous).fill(Theme.bubble))
                .padding(.top, 10)

            if ready {
                BedtimeSettingsForm(draft: $draft, budgetText: $budgetText, text: text)
            }

            if let note {
                Text(note).font(.system(size: 13)).foregroundStyle(Color(hex: 0xC0392B)).padding(.top, 12)
            }
            VStack(spacing: 8) {
                BedtimeButton(title: "用这张讲", kind: .primary, busy: busy) { Task { _ = await save(tell: true) } }
                HStack(spacing: 8) {
                    BedtimeButton(title: pinned ? "取消置顶" : "置顶") { pinned.toggle() }
                    if slip != nil {
                        BedtimeButton(title: "删掉", kind: .danger) { confirmDelete = true }
                    }
                }
            }
            .padding(.top, 28)
        }
        .saveBar(dirty: dirty, closeAfterSave: true, save: { await save(tell: false) })
        .confirmationDialog("删掉这张纸条吗？", isPresented: $confirmDelete, titleVisibility: .visible) {
            Button("删掉", role: .destructive) { Task { await remove() } }
        }
        .task {
            guard !ready else { return }
            await store.reload()   // 新纸条照最新的默认填
            var cfg = store.config
            if let slip {
                text = slip.text
                pinned = slip.pinned
                cfg.apply(settings: slip.settings)
                cfg.language = slip.language
                cfg.context = slip.context
            } else {
                focused = true
            }
            cfg.context = store.config.tidied(cfg.context)
            draft = cfg
            budgetText = String(cfg.budget)
            baseText = text
            basePinned = pinned
            baseFields = BedtimeSettings.fields(of: cfg)
            ready = true
        }
    }

    /// 只存（右上角「保存」）时由 SaveBar 关页；「用这张讲」存好直接去读那篇。
    private func save(tell: Bool) async -> Bool {
        if draft.context["book"] && draft.context.bookID.isEmpty {
            note = "开了「书房」就要选一本书"
            return false
        }
        busy = true
        note = nil
        defer { busy = false }
        do {
            let saved = try await StoryAPI.saveSlip(id: slip?.id, text: text, language: draft.language,
                                                    context: draft.context, pinned: pinned, settings: draft.settings)
            baseText = text
            basePinned = pinned
            baseFields = BedtimeSettings.fields(of: draft)
            if tell {
                let story = try await StoryAPI.tell(slipID: saved.id)
                path = [.story(story.id)]
            }
            return true
        } catch {
            note = error.localizedDescription
            return false
        }
    }

    private func remove() async {
        guard let slip else { return }
        do {
            try await StoryAPI.deleteSlip(slip.id)
            dismiss()
        } catch {
            note = error.localizedDescription
        }
    }
}

// MARK: - 上下文开关

/// 网页的 stContextPicker：每块一行开关，后面写大约多少 tokens；指令一条一行、右边打勾；
/// 书房开着要挑一本书；下面一行合计。
struct BedtimeContextPicker: View {
    @Binding var context: StoryContext
    let language: String
    var text = ""
    /// 预算或聊天换了，外面改这个数让它重算。
    var refresh = 0
    /// 设置页还没存的预算和聊天，带去一起算。
    var budget: Int? = nil
    var chatID: String? = nil
    var minutes: Int? = nil
    @EnvironmentObject private var store: BedtimeStore
    @State private var preview: StoryPreview?
    @State private var lastPicked: [String] = []

    private var instructions: [StoryInstruction] { store.config.instructions }

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            PageGroup {
                ForEach(Array(StoryText.chips.enumerated()), id: \.element.key) { index, chip in
                    if index > 0 { PageDivider() }
                    chipRow(chip.key, chip.name)
                    if chip.key == "voice" { instructionRows }
                    if chip.key == "book" && context["book"] { bookPicker }
                }
            }
            Text(totalText)
                .font(.system(size: 12.5).monospacedDigit())
                .foregroundStyle(preview?.ok == false ? Color(hex: 0xC0392B) : Theme.dim)
                .padding(.horizontal, 4)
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

    private func chipRow(_ key: String, _ name: String) -> some View {
        PageRow {
            Toggle(isOn: Binding(get: { context[key] }, set: { set(key, $0) })) {
                HStack {
                    Text(name).foregroundStyle(Theme.text)
                    Spacer()
                    Text(valueText(key)).font(.system(size: 13).monospacedDigit()).foregroundStyle(Theme.dim)
                }
            }
            .tint(Theme.send)
        }
    }

    @ViewBuilder private var instructionRows: some View {
        if instructions.isEmpty {
            Text("指令库里还没有指令")
                .font(.system(size: 13))
                .foregroundStyle(Theme.dim)
                .padding(.horizontal, 15)
                .padding(.bottom, 10)
        }
        ForEach(instructions) { item in
            let on = context["voice"] && picked().contains(item.id)
            Button { flip(item.id) } label: {
                HStack(spacing: 10) {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(item.name).font(.system(size: 14.5)).foregroundStyle(Theme.text)
                        if !item.preview.isEmpty {
                            Text(item.preview).font(.system(size: 12)).foregroundStyle(Theme.dim).lineLimit(1)
                        }
                    }
                    Spacer()
                    Image(systemName: "checkmark")
                        .font(.system(size: 14, weight: .semibold))
                        .foregroundStyle(Theme.accent)
                        .opacity(on ? 1 : 0)
                        .animation(.easeOut(duration: 0.16), value: on)
                }
                .padding(.leading, 30)
                .padding(.trailing, 15)
                .padding(.vertical, 8)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityAddTraits(on ? .isSelected : [])
        }
    }

    private var bookPicker: some View {
        Menu {
            ForEach(store.config.books) { book in
                Button("《\(book.title)》" + (book.author.isEmpty ? "" : " " + book.author)) { context.bookID = book.id }
            }
        } label: {
            HStack {
                let book = store.config.books.first { $0.id == context.bookID }
                Text(book.map { "《\($0.title)》" } ?? (store.config.books.isEmpty ? "书房里还没有书" : "选一本书"))
                    .foregroundStyle(book == nil ? Theme.dim : Theme.text)
                Spacer()
                Image(systemName: "chevron.up.chevron.down").font(.system(size: 11)).foregroundStyle(Theme.dim)
            }
            .font(.system(size: 14))
            .padding(.leading, 30)
            .padding(.trailing, 15)
            .padding(.bottom, 10)
        }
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
        var out = "约 " + n.formatted()
        if key == "recent" && preview.recentTotal > 0 { out += " · \(preview.recentKept)/\(preview.recentTotal) 条" }
        return out
    }

    private var totalText: String {
        guard let preview else { return " " }
        if !preview.ok { return preview.detail.isEmpty ? "算不出来" : preview.detail }
        return "合计约 \(preview.total.formatted()) / \(preview.budget.formatted()) tokens"
    }
}

/// 睡前故事这几页把系统导航栏藏了（用自己的返回箭头，跟网页一样），
/// 藏了以后系统默认不让从左边划回去；这里让它照样能划。只有一页时不响应，免得卡住。
extension UINavigationController: UIGestureRecognizerDelegate {
    override open func viewDidLoad() {
        super.viewDidLoad()
        interactivePopGestureRecognizer?.delegate = self
    }

    public func gestureRecognizerShouldBegin(_ gestureRecognizer: UIGestureRecognizer) -> Bool {
        viewControllers.count > 1
    }
}
