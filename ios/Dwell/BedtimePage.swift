import SwiftUI

/// 「Bedtime」：睡前故事。书架 → 投稿箱 → 纸条；讲一个；读故事、听故事；
/// 右上角在书架是默认设置，在一篇故事里是这一篇的设置。跟网页同一套接口。
enum BedtimeRoute: Hashable {
    case box
    case slip(StorySlip?)
    /// 接着讲这一篇：新纸条，接哪篇已经选好。
    case sequel(String)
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
    @ObservedObject private var floating = FloatingReading.shared

    var body: some View {
        NavigationStack(path: $path) {
            BedtimeShelf(path: $path)
                .toolbar(.hidden, for: .navigationBar)
                .navigationDestination(for: BedtimeRoute.self) { route in
                    Group {
                        switch route {
                        case .box: BedtimeBox(path: $path)
                        case .slip(let slip): BedtimeSlipEditor(slip: slip, path: $path)
                        case .sequel(let id): BedtimeSlipEditor(slip: nil, continueFrom: id, path: $path)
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
        .onAppear { openRequestedStory() }
        .onChange(of: floating.openStory) { _, _ in openRequestedStory() }
    }

    /// 浮着的球点了「回到书」：直接翻到正在读的那本。
    private func openRequestedStory() {
        guard let id = floating.openStory else { return }
        floating.openStory = nil
        if path.last != .story(id) { path = [.story(id)] }
    }
}

// MARK: - 共用的小东西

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
        .accessibilityLabel("Defaults")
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
        PageScaffold(title: "Bedtime",
                     subtitle: home.slips > 0 ? (home.slips == 1 ? "1 slip in the box" : "\(home.slips) slips in the box") : "Box empty · his own pick") {
            BedtimeCornerButton { path.append(.settings) }
        } content: {
            tellButton.padding(.top, 14)
            if home.active == nil, let next = home.nextSlip {
                Text("Next: " + next.text)
                    .font(.system(size: 13))
                    .foregroundStyle(Theme.dim)
                    .lineLimit(2)
                    .padding(.horizontal, 4)
                    .padding(.top, 8)
            }
            if let note {
                Text(note).font(.system(size: 13)).foregroundStyle(Color(hex: 0xC0392B)).padding(.top, 8)
            }

            PageSection(text: "Slip Box")
            PageGroup {
                Button { path.append(.box) } label: {
                    PageRow {
                        Text("Slip Box").foregroundStyle(Theme.text)
                        Spacer()
                        Text("\(home.slips)").foregroundStyle(Theme.dim)
                        Image(systemName: "chevron.right").font(.system(size: 12)).foregroundStyle(Theme.dim)
                    }
                }
                .buttonStyle(.plain)
                PageDivider()
                Button { path.append(.slip(nil)) } label: {
                    PageRow {
                        Image(systemName: "plus").foregroundStyle(Theme.dim)
                        Text("Add a slip").foregroundStyle(Theme.dim)
                        Spacer()
                    }
                }
                .buttonStyle(.plain)
            }

            PageSection(text: "Told")
            if home.items.isEmpty {
                Text(loaded ? "No stories yet" : (failed ?? "Opening…"))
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
            Text(home.active.map { (StoryText.status[$0.status] ?? "Writing") + "…" } ?? (telling ? "Calling him…" : "Tell one"))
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
                Text(item.title.isEmpty ? (item.status == "error" ? "Unfinished" : "Untitled") : item.title)
                    .foregroundStyle(Theme.text)
                    .lineLimit(2)
                    .multilineTextAlignment(.leading)
                HStack(spacing: 6) {
                    BedtimeTag(text: StoryText.language(item.language))
                    if let status = StoryText.status[item.status] {
                        BedtimeTag(text: status, warn: item.status == "error")
                    }
                    if !item.seriesText.isEmpty { BedtimeTag(text: "Part " + StoryText.roman(item.part)) }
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
        PageScaffold(title: "Slip Box", subtitle: slips.count == 1 ? "1 slip" : "\(slips.count) slips") {
            PageGroup {
                Button { path.append(.slip(nil)) } label: {
                    PageRow {
                        Image(systemName: "plus").foregroundStyle(Theme.dim)
                        Text("Add a slip").foregroundStyle(Theme.dim)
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
                    if slip.pinned { BedtimeTag(text: "Pinned") }
                    let chips = StoryText.chips.filter { slip.context[$0.key] }.map(\.name)
                    Text(chips.isEmpty ? "No context" : chips.joined(separator: " · "))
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
    /// 从本篇设置「Continue this story」来的：接哪篇。
    var continueFrom: String?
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
    @State private var open: BedtimeChapter?
    @FocusState private var focused: Bool
    /// 打开时的样子；跟它不一样才算改了（新纸条写了字才算）。
    @State private var baseText = ""
    @State private var basePinned = false
    @State private var baseFields: [String: Any] = [:]
    @State private var plan = StoryPlan()
    @State private var basePlan = StoryPlan()
    /// 能接着讲的：讲完了的那几篇（新的在前）。
    @State private var told: [Story] = []

    private var dirty: Bool {
        guard ready else { return false }
        if slip == nil { return !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty }
        return text != baseText || pinned != basePinned || plan != basePlan
            || !NSDictionary(dictionary: BedtimeSettings.fields(of: draft)).isEqual(to: baseFields)
    }

    var body: some View {
        BookPage(title: slip == nil ? "New Slip" : "Slip", autoSave: false) {
            BookTextField(label: "What to tell", text: $text, lines: 3...8, focus: $focused)
            BookTickRow(title: "Pinned", on: pinned) { pinned.toggle() }
                .padding(.top, 14)
            if ready { planFields }

            if ready {
                VStack(spacing: 0) {
                    ForEach(BedtimeChapter.allCases) { chapter in
                        BookChapterRow(numeral: chapter.numeral, title: chapter.title, summary: chapter.summary(draft),
                                       last: chapter == .reading) { open = chapter }
                    }
                }
                .padding(.top, 18)
            }

            if let note { BookMeta(text: note, warn: true).padding(.top, 12) }
            VStack(spacing: 12) {
                BookButton(title: "Tell this one", kind: .primary, busy: busy) { Task { _ = await save(tell: true) } }
                BookSaveButton(kind: .plain)
                if slip != nil {
                    BookButton(title: "Delete this slip", kind: .danger) { confirmDelete = true }
                }
            }
            .frame(width: 240)
            .frame(maxWidth: .infinity)
            .padding(.top, 30)
            .animation(.easeOut(duration: 0.18), value: dirty)
        }
        .navigationDestination(item: $open) { chapter in
            BookPage(title: chapter.title, subtitle: "Chapter \(chapter.numeral) of this Slip") {
                BedtimeSettingsForm(chapter: chapter, draft: $draft, budgetText: $budgetText, text: text)
            }
            .environment(\.pageSave, nil)
            .toolbar(.hidden, for: .navigationBar)
        }
        .saveBar(dirty: dirty, closeAfterSave: true, saveTitle: "Save", english: true, save: { await save(tell: false) })
        .confirmationDialog("Delete this slip?", isPresented: $confirmDelete, titleVisibility: .visible) {
            Button("Delete", role: .destructive) { Task { await remove() } }
        }
        .task {
            guard !ready else { return }
            await store.reload()   // 新纸条照最新的默认填
            told = ((try? await StoryAPI.home())?.items ?? []).filter { $0.status == "done" }
            var cfg = store.config
            if let slip {
                plan = slip.plan
                basePlan = slip.plan
            } else if let continueFrom {
                plan.continueID = continueFrom
                plan.tags = told.first { $0.id == continueFrom }?.tags ?? []
            }
            if let slip {
                text = slip.text
                pinned = slip.pinned
                cfg.apply(settings: slip.settings)
                cfg.language = slip.language
                cfg.context = slip.context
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
            note = "Pick a book for the Study"
            return false
        }
        busy = true
        note = nil
        defer { busy = false }
        do {
            let saved = try await StoryAPI.saveSlip(id: slip?.id, text: text, language: draft.language,
                                                    context: draft.context, pinned: pinned, settings: draft.settings,
                                                    plan: plan)
            baseText = text
            basePinned = pinned
            basePlan = plan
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

    // MARK: 想听哪种、长篇、接着讲

    @ViewBuilder private var planFields: some View {
        BookField(label: "Kind", stacked: true) {
            BookTagPicker(options: StoryText.tags, selected: plan.tags) { plan.toggle(tag: $0) }
        }
        .padding(.top, 10)
        BookField(label: "Continue") {
            BookMenu(value: continueName) {
                Button("New story") { setContinue("") }
                ForEach(told) { item in
                    Button(storyName(item)) { setContinue(item.id) }
                }
            }
        }
        if plan.continueID.isEmpty {
            BookTickRow(title: "A serial", on: plan.serial) {
                plan.serial.toggle()
                if !plan.serial { plan.nights = 0 }
            }
            if plan.serial {
                BookField(label: "Nights", stacked: true) {
                    BookChoices(options: Self.nightOptions, selected: plan.nights, spacing: 34) {
                        plan.nights = $0
                    }
                }
            }
        } else {
            BookTickRow(title: "Final part", on: plan.final) { plan.final.toggle() }
        }
    }

    private static let nightOptions: [(Int, String)] = [(0, "Open"), (2, "2"), (3, "3"), (4, "4"), (5, "5"), (6, "6"), (7, "7")]

    private var continueName: String {
        guard !plan.continueID.isEmpty else { return "New story" }
        return told.first { $0.id == plan.continueID }.map(storyName) ?? "Missing story"
    }

    private func storyName(_ item: Story) -> String {
        (item.title.isEmpty ? "Untitled" : item.title) + (item.seriesText.isEmpty ? "" : " (Part \(StoryText.roman(item.part)))")
    }

    /// 选了接哪篇：长篇、几夜不算了，想听哪种默认跟那一夜一样；改回讲新的就不算最后一夜。
    private func setContinue(_ id: String) {
        plan.continueID = id
        if id.isEmpty {
            plan.final = false
        } else {
            plan.serial = false
            plan.nights = 0
            if let from = told.first(where: { $0.id == id }) { plan.tags = from.tags }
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
