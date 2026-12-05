import PhotosUI
import SwiftUI
import UniformTypeIdentifiers

struct ChatView: View {
    @EnvironmentObject private var store: ChatStore

    @State private var draft = ""
    @State private var drawerOpen = false
    /// 手指拖着侧边栏时的位移。用 GestureState：手势被打断（比如拖到一半切去别的 app）时会自己归零，
    /// 不会让侧边栏卡在半路、左边一截被切掉。
    @GestureState(resetTransaction: Transaction(animation: .easeOut(duration: 0.2)))
    private var drawerDrag: CGFloat = 0
    /// 从左往右拉开侧栏时，手指拉出来多少。nil：还没看出往哪拉；负数：是上下翻，不管；
    /// 0 以上：在拉侧栏，侧栏跟着手指出来，聊天记录先不上下动。
    @GestureState(resetTransaction: Transaction(animation: .easeOut(duration: 0.2)))
    private var openDrag: CGFloat? = nil
    @State private var drawerWidth: CGFloat = 292
    @State private var showSettings = false
    @State private var page: NativePage?
    @State private var showMemory = false
    @State private var sentCount = 0
    @State private var pickedItems: [PhotosPickerItem] = []
    @State private var pendingImages: [PendingImage] = []
    @State private var preparingImages = false
    @State private var pendingFiles: [PendingFile] = []
    @State private var showAdd = false
    @State private var showMemoryPick = false
    @State private var showCamera = false
    @State private var showFiles = false
    @State private var showInstructions = false
    @State private var showTools = false
    @State private var showModel = false
    @State private var editing: Message?
    /// 点了哪条消息，它下面那排按钮（编辑、朗读、重新生成、删除、更多、时间）就亮出来；一次只开一条。
    @State private var actionsFor: String?
    @State private var versionsFor: Message?
    @State private var showSearch = false
    /// 多选删除：nil 是没在选；一个集合就是正在选、已经勾了哪些。
    @State private var selection: Set<String>?
    /// 勾好几句后点了「收进记忆」：按说的先后排好的那几条。
    @State private var bookmarking: [Message]?
    @State private var confirmBulkDelete = false
    /// 最底下那条看得见吗。看不见（往上翻了）就在输入框上面放一颗回到底部的箭头。
    @State private var atBottom = true
    /// 她自己用手指往上翻走了。翻走之后新来的字、新冒的气泡都不再把画面拽回底下，
    /// 直到她翻回最底、点了回到底部的箭头，或者自己发了一条。
    @State private var pulledAway = false
    /// 贴底之后补的那两下。新的一次贴底、或者她手指一拖，就把上一次没补完的取消掉。
    @State private var settle: Task<Void, Never>?
    @State private var deleting: Message?
    /// 看旧消息时的「回到最新」：只在手指翻动时露出来。
    @State private var latestPillShown = false
    /// 键盘停稳后的那一下检查（iOS 18+），顺带到点把下面的贴底关掉。
    @State private var keyboardCheck: Task<Void, Never>?
    /// 键盘正在升起或收起（iOS 18+）：只在这一小会儿让系统贴着底。
    /// 一直开着的话，他回复时内容每长高一点系统都要重新对一次底，跟滚到底的动画、
    /// 懒加载量高度搅在一起，排版停不下来，主线程被拖死（app 卡住、被系统杀掉）。
    @State private var keyboardMoving = false
    @State private var latestPillHide: Task<Void, Never>?
    /// 流式贴底的节流：记上一次贴底的时刻（不是 @State 的值，改它不会触发重画）。
    @State private var streamScroll = Throttle(interval: 0.15)
    @FocusState private var inputFocused: Bool
    /// 「聊天背景」里选的天气预览；空的就跟着真实天气。
    @AppStorage("weatherPreview") private var weatherPreview = ""
    @AppStorage("rainBlur") private var rainBlur = 3.0

    private let bottomID = "bottom"
    /// 后端一次最多收两张图。
    private let maxImages = 2

    var body: some View {
        GeometryReader { geo in
            chatScroll
                // 网页上气泡最宽占这一行的 85%。
                .environment(\.bubbleMaxWidth, (geo.size.width - 36) * 0.85)
                .onAppear { drawerWidth = Self.drawerWidth(geo.size.width) }
                .onChange(of: geo.size.width) { _, width in drawerWidth = Self.drawerWidth(width) }
        }
        .background {
            let paused = showSettings || page != nil || showCamera
            let weather = WeatherNow.preview(weatherPreview) ?? store.weather
            let raining = weather.kind == .rain || weather.kind == .storm
            ZStack {
                // 下雨时背景糊一档再过折射 shader：隔着淋湿的玻璃看出去，水珠里的壁纸才显眼。
                ChatBackground(assistant: store.assistant?.id ?? "cloudy", paused: paused)
                    .blur(radius: raining ? rainBlur : 0)
                    .animation(.easeInOut(duration: 1.8), value: raining)
                    .modifier(RainGlass(weather: weather, paused: paused))
                // 雪还是叠在上面画的一层。
                WeatherLayer(weather: weather, paused: paused)
            }
        }
        .environment(\.assistantID, store.assistant?.id ?? "cloudy")
        .toolbar(.hidden, for: .navigationBar)
        .safeAreaInset(edge: .top, spacing: 0) {
            VStack(spacing: 0) {
                header
                // 朗读的播放器浮在顶栏下面，不挡输入框。
                VoicePlayerPanel(name: store.assistant?.name ?? "Cloudy")
                    .padding(.horizontal, 14)
                    .padding(.bottom, 6)
            }
        }
        .overlay { drawer }
        // 设置一点开就是整屏，不会往下一划就整页关掉；右上角的叉关。
        .fullScreenCover(isPresented: $showSettings) {
            SettingsView().environmentObject(store).glassSheet()
        }
        .onChange(of: store.openPage) { _, name in
            guard let name, let target = NativePage(rawValue: name) else { return }
            store.openPage = nil
            page = target
        }
        // 跟网页一样：从侧边栏点进去的页面，返回时侧边栏还开着。
        .fullScreenCover(item: $page, onDismiss: {
            withAnimation(.easeOut(duration: 0.24)) { drawerOpen = true }
        }) { page in
            Group {
                switch page {
                case .tasks: TasksPage()
                case .calendar: CalendarPage()
                case .usage: UsagePage()
                case .heartbeat: HeartbeatPage()
                case .focus: FocusPage()
                case .library: LibraryPage()
                case .journal: JournalPage()
                }
            }
            .environmentObject(store)
            .glassSheet()
        }
        .sheet(isPresented: $showMemory, onDismiss: {
            Task { await store.refreshMemoryBadge() }
        }) {
            MemoryView(chatID: store.chatID, chatTitle: headerTitle)
                .environmentObject(store)
                .glassSheet()
        }
        .sheet(isPresented: $showSearch) {
            SearchSheet().environmentObject(store)
        }
        .sheet(item: $versionsFor) { message in
            VersionsSheet(message: message, anchor: store.turn(of: message).first ?? message)
                .environmentObject(store)
                .presentationDetents([.medium, .large])
        }
        .sheet(item: $editing) { message in
            // 点哪个气泡都打开这一整轮回复（我的消息就是这一整条）。
            let parts = store.turn(of: message)
            EditMessageSheet(message: message, parts: parts) { text in
                Task { await store.editTurn(parts, to: text) }
            }
        }
        .confirmationDialog("删掉这条消息？", isPresented: Binding(
            get: { deleting != nil },
            set: { if !$0 { deleting = nil } }
        ), titleVisibility: .visible) {
            Button("删除", role: .destructive) {
                if let message = deleting {
                    Task { await store.delete(message) }
                }
                deleting = nil
            }
        } message: {
            Text("删了就找不回来了。")
        }
        // 点了「引用」：顺手把键盘叫出来，接着就能写。
        .onChange(of: store.quoting?.id) { _, id in
            if id != nil { inputFocused = true }
        }
        .onChange(of: store.returnedDraft) { _, text in
            guard let text else { return }
            if draft.isEmpty { draft = text }
            store.returnedDraft = nil
        }
        .onChange(of: pickedItems) { _, items in
            Task { await takePicked(items) }
        }
        .sheet(isPresented: $showAdd) {
            AddContextSheet(pickedItems: $pickedItems,
                            maxImages: max(1, maxImages - pendingImages.count),
                            onCamera: { showCamera = true },
                            onFiles: { showFiles = true },
                            onMemory: {
                                // 等这张收起来再开下一张，不然会被吞掉。
                                Task {
                                    try? await Task.sleep(for: .milliseconds(400))
                                    showMemoryPick = true
                                }
                            })
                .environmentObject(store)
                .presentationDetents([.height(450)])
        }
        .sheet(isPresented: Binding(get: { store.quoteContext != nil },
                                    set: { if !$0 { store.quoteContext = nil } })) {
            if let quote = store.quoteContext {
                QuoteContextSheet(quote: quote)
                    .environmentObject(store)
                    .presentationDetents([.medium, .large])
            }
        }
        .sheet(isPresented: $showMemoryPick) {
            MemoryPickSheet(chatID: store.chatID)
                .environmentObject(store)
                .presentationDetents([.large])
        }
        .fullScreenCover(isPresented: $showCamera) {
            CameraPicker { image in
                Task { await takeCamera(image) }
            }
            .ignoresSafeArea()
        }
        .fileImporter(isPresented: $showFiles, allowedContentTypes: [.item], allowsMultipleSelection: true) { result in
            if case .success(let urls) = result {
                Task { await takeFiles(urls) }
            }
        }
        .sheet(isPresented: $showInstructions) {
            InstructionsSheet().environmentObject(store)
                .presentationDetents([.medium, .large])
        }
        .sheet(isPresented: $showTools) {
            ToolsSheet().environmentObject(store)
                .presentationDetents([.medium, .large])
        }
        .sheet(isPresented: $showModel) {
            ModelSheet().environmentObject(store)
                .presentationDetents([.medium, .large])
        }
        // 一轮说完：新的语音回复自动念一遍（跟网页一样）。
        .onChange(of: store.isReplying) { _, replying in
            guard !replying, let id = store.autoplayVoiceID else { return }
            store.autoplayVoiceID = nil
            if store.messages.contains(where: { $0.id == id && $0.voice && !$0.text.isEmpty }) {
                Task { await VoicePlayer.shared.play(id) }
            }
        }
    }

    private var chatScroll: some View {
        ScrollViewReader { proxy in
            scrollBody(proxy)
        }
    }

    private func scrollBody(_ proxy: ScrollViewProxy) -> some View {
        Group {
            ScrollView {
                LazyVStack(alignment: .leading, spacing: 0) {
                    if store.hasMore {
                        olderButton(proxy)
                    }
                    ForEach(Array(store.messages.enumerated()), id: \.element.id) { index, message in
                        let newDay = index == 0 || !Calendar.current.isDate(message.at, inSameDayAs: store.messages[index - 1].at)
                        // 同一个人连着说：气泡之间 6；换人说话：空 22，一眼分得出谁是谁。
                        let sameSpeaker = index > 0 && store.messages[index - 1].kind == message.kind
                        // 每条消息一定只交出一个视图（外面这层 VStack）。里面直接写 if 的话，一条可能是 0 个、
                        // 1 个或 2 个视图，懒加载列表就数不清有多少行，每次排版都得把所有消息挨个展开一遍；
                        // 他回复时每冒一个字都要排一次版，消息一多主线程就被拖死（app 卡住、被系统杀掉）。
                        VStack(alignment: .leading, spacing: 0) {
                        if newDay {
                            DaySeparator(date: message.at).padding(.vertical, 8)
                        }
                        // 他的消息排着队、一个气泡都还没露的，先不占位置。
                        if store.shown[message.id] != 0 {
                            HStack(alignment: .center, spacing: 10) {
                                // 多选模式：每条前面一个小圆圈，点消息就是勾选。
                                if let selection, message.kind != .system, !message.isLocal {
                                    Image(systemName: selection.contains(message.id) ? "checkmark.circle.fill" : "circle")
                                        .font(.system(size: 20))
                                        .foregroundStyle(selection.contains(message.id) ? Theme.accent : Theme.dim)
                                        .onTapGesture { toggleSelected(message.id) }
                                        .transition(.move(edge: .leading).combined(with: .opacity))
                                }
                                MessageRow(message: message,
                                           actionsOpen: selection == nil && actionsFor == message.id,
                                           onToggleActions: {
                                               if selection != nil {
                                                   toggleSelected(message.id)
                                               } else {
                                                   withAnimation(.easeOut(duration: 0.18)) {
                                                       actionsFor = actionsFor == message.id ? nil : message.id
                                                   }
                                               }
                                           },
                                           onEdit: { editing = $0 },
                                           onDelete: { deleting = $0 },
                                           onVersions: { versionsFor = $0 },
                                           onSelect: {
                                               withAnimation(.easeOut(duration: 0.2)) {
                                                   actionsFor = nil
                                                   selection = [message.id]
                                               }
                                           })
                            }
                            .padding(.top, newDay || index == 0 ? 0 : (sameSpeaker ? 6 : 22))
                            // 从引用跳过来的那条：底下淡淡亮一下再退掉。
                            .background {
                                RoundedRectangle(cornerRadius: 18, style: .continuous)
                                    .fill(Theme.accent.opacity(store.flashID == message.id ? 0.16 : 0))
                                    .padding(.horizontal, -8)
                                    .padding(.top, newDay || index == 0 ? -4 : (sameSpeaker ? 2 : 18))
                                    .padding(.bottom, -4)
                            }
                            .transition(BubbleEntrance.insertion(isMe: message.kind == .me))
                        }
                        }
                        .frame(maxWidth: .infinity, alignment: .leading)
                    }
                    if store.hasNewer {
                        Button {
                            Task { await store.loadNewer() }
                        } label: {
                            HStack(spacing: 6) {
                                if store.loadingNewer { ProgressView().controlSize(.small) }
                                Text("更新的消息")
                            }
                            .font(.footnote)
                            .foregroundStyle(Theme.dim)
                            .frame(maxWidth: .infinity)
                            .padding(.vertical, 10)
                        }
                        .buttonStyle(.plain)
                    }
                    Color.clear.frame(height: 16)
                    if !store.streamingThinking.isEmpty {
                        ThinkingView(text: store.streamingThinking, live: store.streamingText.isEmpty)
                            .padding(.bottom, 6)
                    }
                    // 正在打的那一段一冒头，就从下面轻轻浮上来。
                    // 像人发消息：一句说完（后面空了一行）才冒出一个气泡，还在打的那句只给三个点。
                    VStack(alignment: .leading, spacing: 6) {
                        if !store.streamingText.isEmpty && store.voiceMode {
                            // 语音回复还在说：先给一条「正在说」的语音条，说完再念。
                            VoiceBar(messageID: "streaming", text: store.streamingText, pending: true)
                        } else {
                            ForEach(Array(store.streamVisible.enumerated()), id: \.offset) { _, text in
                                Bubble(text: text, tail: true)
                                    .transition(BubbleEntrance.insertion(isMe: false))
                            }
                            // 一发出去对面就是一个装着三个点的气泡，字凑够一个气泡才换成字。
                            if store.isReplying || store.revealing {
                                Bubble(text: "", tail: true, typing: true)
                                    .transition(BubbleEntrance.insertion(isMe: false))
                            }
                        }
                    }
                    .animation(.spring(duration: 0.4, bounce: 0), value: store.isReplying || store.revealing)
                    // 这一格必须是内容的最后一样东西，下面不能再有留白：
                    // 系统自己贴底（键盘升起、内容变高）贴的是内容的真底，滚到这一格贴的是这一格的底，
                    // 两个「底」差多少，气泡就会先被顶高多少、再掉回来多少。
                    Color.clear.frame(height: 1).id(bottomID)
                        .onAppear { HangWatch.shared.note("bottom appear"); atBottom = true; pulledAway = false }
                        .onDisappear { HangWatch.shared.note("bottom disappear"); atBottom = false }
                }
                .padding(.horizontal, 18)
                .padding(.top, 14)
            }
            .defaultScrollAnchor(.bottom)
            // 键盘升起、收起时聊天区域变矮变高：在最底下就贴着底，跟着键盘同一个动画一起动
            // （像被输入框顶上去）；往上翻着看的时候，看的那块不动。
            // 看的是「她有没有自己翻走」，不看底部那一格露没露：键盘起落时重排版，那一格会一闪而过，
            // 跟着它切成「贴顶」的话，聊天区域一变高，位置就落到内容外面，整屏空掉。
            .stickToBottomOnResize(keyboardMoving)
            // 翻到最上面再往下多拉一截、松手，拿更早的一页（系统的下拉刷新，拉够了才算）。
            .refreshable {
                await loadOlderInPlace(proxy)
            }
            // 在看一段旧消息时，「回到最新」只在手指翻动时露出来，不挡底下的「更新的消息」。
            .simultaneousGesture(DragGesture(minimumDistance: 6).onChanged { _ in revealLatestPill() })
            // 正在往右拉侧栏：聊天记录别跟着上下动。
            .scrollDisabled(isOpeningDrawer)
            // 原生 app 最舒服的一点：往下一拖，键盘跟着手指收回去。
            .scrollDismissesKeyboard(.interactively)
            // 点一下聊天记录的空白处，键盘也收起来（跟系统信息 app 一样）。
            .simultaneousGesture(TapGesture().onEnded { inputFocused = false })
            // 在聊天记录上任何地方往右拉，侧边栏就跟着手指出来（不用非得从屏幕最边上划）。
            .simultaneousGesture(openDrawerGesture(minimumDistance: 10))
            // 手指往下拖（往上翻旧消息）：还没补完的贴底别再跟她抢，之后也先不自动贴底。
            .simultaneousGesture(pullAwayGesture)
            // 只在最底下多了新消息时才滚到底；往上翻出更早的消息时不能把人拽回去。
            .onChange(of: store.messages.last?.id) { _, _ in
                // 看旧消息时换的那一段：别拽到底。
                if store.holdScroll { store.holdScroll = false; return }
                if following { scrollToBottom(proxy) }
            }
            // 整页换过（先摆的是存着的那页、换了聊天）：最后一条没变也要重新贴底，
            // 不然懒加载按旧高度算的位置会停在一片空白里。
            .onChange(of: store.pageSwapTick) { _, _ in scrollToBottom(proxy, animated: false) }
            .onChange(of: store.streamingText) { _, _ in
                // 字是一小段一小段流进来的，一秒几十次；每次都去贴底，就是每次都要整页排一遍版。
                // 隔 0.15 秒最多贴一次，最后那一下由收尾的贴底补上。
                guard following, streamScroll.ready() else { return }
                scrollToBottom(proxy, animated: false)
            }
            .onChange(of: store.revealTick) { _, _ in
                if following { scrollToBottom(proxy) }
            }
            // 点输入框：原来就在最底下的，键盘升起时系统会自己带着贴底；这里只在键盘停稳后补两下兜底
            // （已经在底就原地不动）。正往上翻着看的，就别动她的位置。
            // 键盘收回去：系统不会把聊天记录带下来，会悬在半空、底下空一大截，所以跟着键盘一起落回底。
            .onChange(of: inputFocused) { _, focused in
                // iOS 18 起贴底交给系统，跟键盘一起动；事后再补滚动反而会多出一下。
                // 只留一道保险：键盘停稳后，她没翻走却不在底下（排版没对上、落到空白里），悄悄贴回去。
                // 他正在回复时不开：那会儿内容一直在长，开着就是上面说的卡死。走旧办法补两下。
                if #available(iOS 18.0, *), !store.isReplying, !store.revealing {
                    guard following else { return }
                    HangWatch.shared.note("keyboard anchor on")
                    keyboardMoving = true
                    keyboardCheck?.cancel()
                    keyboardCheck = Task { @MainActor in
                        try? await Task.sleep(for: .milliseconds(500))
                        guard !Task.isCancelled else { return }
                        if !pulledAway && !atBottom {
                            HangWatch.shared.note("keyboard settle: not at bottom, re-pin")
                            proxy.scrollTo(bottomID, anchor: .bottom)
                        }
                        try? await Task.sleep(for: .milliseconds(250))
                        guard !Task.isCancelled else { return }
                        keyboardMoving = false
                        HangWatch.shared.note("keyboard anchor off")
                    }
                    return
                }
                guard atBottom else { return }
                settleAtBottom(proxy, falling: !focused)
            }
            // 搜索里点开的那句、点引用跳回去的那句：滚到正中，闪一下就好。
            .onChange(of: store.jumpTarget) { _, target in
                guard let target else { return }
                withAnimation(.easeOut(duration: 0.3)) { proxy.scrollTo(target, anchor: .center) }
                store.jumpTarget = nil
                Task { @MainActor in
                    try? await Task.sleep(for: .milliseconds(250))
                    withAnimation(.easeOut(duration: 0.2)) { store.flashID = target }
                    try? await Task.sleep(for: .milliseconds(900))
                    withAnimation(.easeOut(duration: 0.6)) { store.flashID = nil }
                }
            }
            // 往上翻了：输入框上面一颗小箭头，点一下回到最新。
            .overlay(alignment: .bottom) {
                // 动画只管这颗箭头的出现和消失，不要连聊天记录的位置变化也一起带上。
                ZStack {
                    if store.browsing && latestPillShown {
                        // 在看一段旧消息：翻动的时候露出来，停下一会儿就收起，点了回到平常的聊天。
                        Button {
                            Task { await store.backToLatest() }
                        } label: {
                            HStack(spacing: 5) {
                                Image(systemName: "chevron.down")
                                Text("回到最新")
                            }
                            .font(.system(size: 14, weight: .semibold))
                            .foregroundStyle(Theme.text)
                            .padding(.horizontal, 16)
                            .frame(height: 38)
                            .buttonGlass(Capsule())
                            .frostedOnly { $0.shadow(color: Theme.composerShadow, radius: 9, y: 6) }
                        }
                        .buttonStyle(.plain)
                        .padding(.bottom, 10)
                        .transition(.scale(scale: 0.8).combined(with: .opacity))
                    } else if !atBottom {
                        Button {
                            pulledAway = false
                            scrollToBottom(proxy)
                        } label: {
                            Image(systemName: "chevron.down")
                                .font(.system(size: 15, weight: .semibold))
                                .foregroundStyle(Theme.text)
                                .frame(width: 38, height: 38)
                                .buttonGlass(Circle())
                                .frostedOnly { $0.shadow(color: Theme.composerShadow, radius: 9, y: 6) }
                        }
                        .buttonStyle(.plain)
                        .padding(.bottom, 10)
                        .transition(.scale(scale: 0.8).combined(with: .opacity))
                        .accessibilityLabel("回到最新的消息")
                    }
                }
                .animation(.easeOut(duration: 0.2), value: atBottom)
                .animation(.easeOut(duration: 0.2), value: latestPillShown)
            }
            .safeAreaInset(edge: .bottom, spacing: 0) {
                if selection != nil { selectionBar } else { inputBar }
            }
        }
    }

    /// 拿更早的一页，插在上面，把原来最上面那条留在原位，免得画面跳。
    /// 新插进来的那几条要等摆上、量过高度才对得准：当场对一下，摆好后再补两下。
    private func loadOlderInPlace(_ proxy: ScrollViewProxy) async {
        guard store.hasMore, !store.loadingOlder else { return }
        let anchor = store.messages.first?.id
        await store.loadOlder()
        guard let anchor else { return }
        var still = Transaction()
        still.disablesAnimations = true
        withTransaction(still) { proxy.scrollTo(anchor, anchor: .top) }
        for wait in [30, 150] {
            try? await Task.sleep(for: .milliseconds(wait))
            withTransaction(still) { proxy.scrollTo(anchor, anchor: .top) }
        }
    }

    /// 最上面那一行：提示往下拉；点它也能拿（拉不动的时候兜底）。
    private func olderButton(_ proxy: ScrollViewProxy) -> some View {
        Button {
            Task { await loadOlderInPlace(proxy) }
        } label: {
            HStack(spacing: 6) {
                if store.loadingOlder { ProgressView().controlSize(.small) }
                Text(store.loadingOlder ? "正在拿更早的消息…" : "往下拉，加载更早的消息")
            }
            .font(.footnote)
            .foregroundStyle(Theme.dim)
            .frame(maxWidth: .infinity)
            .padding(.vertical, 6)
        }
        .disabled(store.loadingOlder)
    }

    // MARK: - 输入框

    private var canSend: Bool {
        !draft.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || !pendingImages.isEmpty || !pendingFiles.isEmpty
    }

    /// 网页的 composer：一张浮在方格纸上的圆角卡，上面是输入框，下面一排圆按钮和粉色发送键。
    private var inputBar: some View {
        VStack(spacing: 6) {
            if store.offline && store.status.isEmpty {
                Text("没连上服务器，现在看到的是上次的内容")
                    .font(.system(size: 13))
                    .foregroundStyle(Theme.chipText)
                    .padding(.horizontal, 12)
                    .padding(.vertical, 6)
                    .background(Capsule().fill(Theme.chip))
                    .overlay(Capsule().stroke(Theme.chipBorder, lineWidth: 1))
                    .transition(.opacity)
            }
            if !store.status.isEmpty {
                Text(store.status)
                    .font(.system(size: 13))
                    .foregroundStyle(Theme.chipText)
                    .padding(.horizontal, 12)
                    .padding(.vertical, 6)
                    .background(Capsule().fill(Theme.chip))
                    .overlay(Capsule().stroke(Theme.chipBorder, lineWidth: 1))
            }
            VStack(alignment: .leading, spacing: 4) {
                if let quoting = store.quoting {
                    QuotingChip(message: quoting) {
                        withAnimation(.easeOut(duration: 0.18)) { store.quoting = nil }
                    }
                    .transition(.opacity)
                }
                if !store.pickedCards.isEmpty {
                    pickedStrip
                }
                if !pendingImages.isEmpty || !pendingFiles.isEmpty || preparingImages {
                    attachmentStrip
                }
                TextField("", text: $draft,
                          prompt: Text("说点什么…").foregroundStyle(Theme.dim),
                          axis: .vertical)
                    .font(.system(size: 16))
                    .foregroundStyle(Theme.text)
                    .lineLimit(1...6)
                    .focused($inputFocused)
                    .padding(.horizontal, 2)
                    .padding(.top, 2)
                    .padding(.bottom, 8)
                controlRow
            }
            .padding(.top, 10)
            .padding(.horizontal, 14)
            .padding(.bottom, 7)
            .background(GlassBackground(surface: .composer, shape: RoundedRectangle(cornerRadius: 22, style: .continuous)))
            .frostedOnly { view in
                view
                    .overlay(RoundedRectangle(cornerRadius: 22, style: .continuous).stroke(Theme.composerBorder, lineWidth: 1))
                    .shadow(color: Theme.composerShadow, radius: 11, y: 8)
            }
        }
        .padding(.horizontal, 12)
        .padding(.top, 4)
        .padding(.bottom, 2)
        // 输入框四周到屏幕底：越往下越糊，聊天记录从这儿渐渐隐进去，不是一刀切开。
        // 从输入框上沿再往上多铺 24，渐变才看得见（下半截被输入框自己挡着）。
        .background {
            FadingBlur(fadeTo: .bottom)
                .padding(.top, -24)
                .ignoresSafeArea(edges: .bottom)
        }
    }

    /// 网页那一排：＋、指令、工具、语音、模型胶囊，右边发送键。
    private var controlRow: some View {
        HStack(spacing: 6) {
            Button { showAdd = true } label: { RoundIcon(systemName: "plus") }
                .accessibilityLabel("添加照片和文件")
            Button { showInstructions = true } label: {
                RoundIcon(systemName: "square.3.layers.3d", on: store.instructionCount > 0)
            }
            .accessibilityLabel(store.instructionCount > 0 ? "这间聊天已启用 \(store.instructionCount) 条指令" : "这间聊天的指令")
            Button { showTools = true } label: {
                RoundIcon(systemName: "wrench", on: store.toolsEnabled)
            }
            .accessibilityLabel("这间聊天的工具")
            Button {
                Task { await store.setVoiceMode(!store.voiceMode) }
            } label: {
                RoundIcon(systemName: "waveform", on: store.voiceMode)
            }
            .accessibilityLabel("语音回复")
            Button { showModel = true } label: {
                // 网页的 #modelPill：贴着字的胶囊，13 号字、左右 9、高 34，跟圆按钮同一种玻璃。
                Text(store.model.displayName)
                    .font(.system(size: 13))
                    .foregroundStyle(Theme.text)
                    .lineLimit(1)
                    .truncationMode(.tail)
                    .frame(maxWidth: 130)
                    .fixedSize(horizontal: true, vertical: false)
                    .padding(.horizontal, 11)
                    .frame(height: 34)
                    .buttonGlass(Capsule())
                    .frostedOnly { $0.shadow(color: Theme.composerShadow, radius: 9, y: 6) }
            }
            .accessibilityLabel("切换模型")
            Spacer(minLength: 4)
            sendButton
        }
        .buttonStyle(.plain)
    }

    /// 这条消息要带上的记忆卡：一张一个小胶囊，点一下回去改，× 去掉。
    private var pickedStrip: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 6) {
                ForEach(store.pickedCards) { card in
                    HStack(spacing: 5) {
                        Text("🗒️").font(.system(size: 11))
                        Text(MemoryPickSheet.shortLabel(card))
                            .lineLimit(1)
                            .frame(maxWidth: 120, alignment: .leading)
                        Button {
                            withAnimation(.easeOut(duration: 0.18)) { _ = store.togglePick(card) }
                        } label: {
                            Image(systemName: "xmark").font(.system(size: 9, weight: .semibold))
                                .foregroundStyle(Theme.dim)
                                .frame(width: 18, height: 18)
                                .contentShape(Rectangle())
                        }
                        .accessibilityLabel("不带这张")
                    }
                    .font(.system(size: 12.5))
                    .foregroundStyle(Theme.chipText)
                    .padding(.leading, 9)
                    .padding(.trailing, 3)
                    .frame(height: 28)
                    .background(Capsule().fill(Theme.chip))
                    .overlay(Capsule().stroke(Theme.chipBorder, lineWidth: 1))
                    .onTapGesture { showMemoryPick = true }
                    .transition(.opacity.combined(with: .scale(scale: 0.92)))
                }
            }
            .padding(.horizontal, 2)
        }
        .buttonStyle(.plain)
    }

    private var attachmentStrip: some View {
        HStack(spacing: 8) {
            ForEach(pendingFiles) { file in
                HStack(spacing: 6) {
                    Image(systemName: "doc.text")
                    Text(file.name).lineLimit(1).frame(maxWidth: 110)
                    Button {
                        pendingFiles.removeAll { $0.id == file.id }
                    } label: {
                        Image(systemName: "xmark.circle.fill").foregroundStyle(Theme.dim)
                    }
                    .accessibilityLabel("去掉这个文件")
                }
                .font(.system(size: 12.5))
                .foregroundStyle(Theme.text)
                .padding(.horizontal, 10)
                .frame(height: 40)
                .background(RoundedRectangle(cornerRadius: 10, style: .continuous).fill(Theme.chip))
            }
            ForEach(pendingImages) { item in
                Image(uiImage: item.thumbnail)
                    .resizable()
                    .scaledToFill()
                    .frame(width: 56, height: 56)
                    .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
                    .overlay(alignment: .topTrailing) {
                        Button {
                            pendingImages.removeAll { $0.id == item.id }
                        } label: {
                            Image(systemName: "xmark.circle.fill")
                                .symbolRenderingMode(.palette)
                                .foregroundStyle(.white, .black.opacity(0.55))
                        }
                        .offset(x: 6, y: -6)
                        .accessibilityLabel("去掉这张")
                    }
            }
            if preparingImages {
                ProgressView().frame(width: 56, height: 56)
            }
            Spacer()
        }
        .padding(.horizontal, 16)
        .padding(.top, 6)
    }

    @ViewBuilder
    private var sendButton: some View {
        if store.isReplying && !canSend {
            Button {
                Task { await store.stop() }
            } label: {
                sendCircle(systemName: "stop.fill", size: 13)
            }
            .accessibilityLabel("停下")
        } else {
            Button {
                let text = draft
                let images = pendingImages
                let files = pendingFiles
                draft = ""
                pendingImages = []
                pendingFiles = []
                sentCount += 1
                // 自己发的这条一定要看得见：就算刚才翻上去了，也回到底下。
                pulledAway = false
                Task { await store.send(text, images: images, files: files) }
            } label: {
                sendCircle(systemName: "arrow.up", size: 17)
                    .opacity(canSend ? 1 : 0.55)
            }
            .disabled(!canSend || preparingImages)
            .sensoryFeedback(.impact(weight: .light), trigger: sentCount)
            .accessibilityLabel("发送")
        }
    }

    private func sendCircle(systemName: String, size: CGFloat) -> some View {
        Image(systemName: systemName)
            .font(.system(size: size, weight: .semibold))
            .foregroundStyle(.white)
            .frame(width: 38, height: 38)
            .buttonGlass(Circle(), tint: Theme.send, fallback: Theme.send)
            .frostedOnly { $0.shadow(color: Theme.sendShadow, radius: 6, y: 5) }
    }

    private func takePicked(_ items: [PhotosPickerItem]) async {
        guard !items.isEmpty else { return }
        preparingImages = true
        defer {
            preparingImages = false
            pickedItems = []
        }
        for item in items {
            guard pendingImages.count < maxImages else { break }
            guard let data = try? await item.loadTransferable(type: Data.self) else { continue }
            // 缩图和编码挺吃 CPU，别卡住主线程。
            let prepared = await Task.detached(priority: .userInitiated) {
                PendingImage(imageData: data)
            }.value
            if let prepared {
                pendingImages.append(prepared)
            } else {
                store.status = "有一张图读不出来"
            }
        }
    }

    private func takeCamera(_ image: UIImage) async {
        guard pendingImages.count < maxImages else { return }
        preparingImages = true
        defer { preparingImages = false }
        let prepared = await Task.detached(priority: .userInitiated) {
            image.jpegData(compressionQuality: 0.9).flatMap { PendingImage(imageData: $0) }
        }.value
        if let prepared { pendingImages.append(prepared) }
    }

    /// 跟网页的 takeFiles 一样：图片走图片那条路；小的纯文本直接读成文字；
    /// 其余的（PDF、大文件）分块传上去，服务器读成文字暂存，随下一条消息一起发。
    private func takeFiles(_ urls: [URL]) async {
        for url in urls {
            let scoped = url.startAccessingSecurityScopedResource()
            defer { if scoped { url.stopAccessingSecurityScopedResource() } }
            let name = url.lastPathComponent
            guard let data = try? Data(contentsOf: url) else {
                store.flash("读不了 \(name)")
                continue
            }
            if let type = UTType(filenameExtension: url.pathExtension), type.conforms(to: .image) {
                if pendingImages.count < maxImages, let image = PendingImage(imageData: data) {
                    pendingImages.append(image)
                }
                continue
            }
            if let text = PendingFile.inlineText(name: name, data: data) {
                pendingFiles.append(text)
                continue
            }
            guard data.count <= 30 * 1024 * 1024 else {
                store.flash("\(name) 太大了，最多 30MB")
                continue
            }
            preparingImages = true
            do {
                let result = try await API.shared.upload(fileData: data, name: name) { fraction in
                    Task { @MainActor in store.status = "在传 \(name)…\(Int(fraction * 100))%" }
                }
                pendingFiles.append(PendingFile(name: name, content: .upload(id: result.id)))
                store.flash("\(name) 读好了，" + (result.truncated ? "太长只带开头一部分，" : "") + "跟下一条消息一起发")
            } catch {
                store.flash("\(name) 没传上：" + error.localizedDescription)
            }
            preparingImages = false
        }
    }

    // MARK: - 侧边栏

    /// 网页的 #drawer：从左边滑出来，宽 min(76%, 292)，后面一层半透明的遮罩，点遮罩或往左划收起。
    /// 没开的时候左边缘留一条窄缝，从屏幕边往右划也能拉出来。
    private static func drawerWidth(_ screen: CGFloat) -> CGFloat { min(screen * 0.76, 292) }

    private var isOpeningDrawer: Bool { (openDrag ?? -1) >= 0 }

    /// 往右拉出侧栏：先看手指头一下往哪走，横着往右才算拉侧栏，侧栏跟着手指；上下走的就是翻聊天记录。
    /// 松手时拉过三分之一（或者甩得够快）就打开，不够就缩回去。
    private func openDrawerGesture(minimumDistance: CGFloat) -> some Gesture {
        DragGesture(minimumDistance: minimumDistance)
            .updating($openDrag) { value, state, _ in
                let dx = value.translation.width, dy = value.translation.height
                if state == nil {
                    state = (!drawerOpen && dx > 0 && dx > abs(dy) * 1.2) ? dx : -1
                } else if let current = state, current >= 0 {
                    state = max(0, dx)
                }
            }
            .onEnded { value in
                let dx = value.translation.width, dy = value.translation.height
                let flung = value.predictedEndTranslation.width > drawerWidth * 0.6
                guard !drawerOpen, dx > 0, abs(dy) < dx, dx > drawerWidth * 0.33 || flung else { return }
                inputFocused = false
                withAnimation(.easeOut(duration: 0.24)) { drawerOpen = true }
            }
    }

    private var drawer: some View {
        GeometryReader { geo in
            let width = Self.drawerWidth(geo.size.width)
            // 正拉着往外出的那一截；拉过了侧栏宽度就停住。
            let reveal: CGFloat? = isOpeningDrawer && !drawerOpen ? min(openDrag ?? 0, width) : nil
            ZStack(alignment: .leading) {
                if drawerOpen || reveal != nil {
                    Color.black.opacity(0.18 * (reveal.map { $0 / width } ?? 1))
                        .ignoresSafeArea()
                        .onTapGesture { closeDrawer() }
                        .transition(.opacity)
                    Sidebar(isOpen: $drawerOpen, onSettings: {
                        closeDrawer()
                        showSettings = true
                    }, onPage: { next in
                        closeDrawer()
                        page = next
                    })
                    .environmentObject(store)
                    .frame(width: width)
                    // 侧栏的玻璃不接手指，空白处会点穿到后面的遮罩上把侧栏关掉；整块都算侧栏。
                    .contentShape(Rectangle())
                    .offset(x: reveal.map { $0 - width } ?? min(0, drawerDrag))
                    .gesture(
                        DragGesture(minimumDistance: 12)
                            .updating($drawerDrag) { value, state, _ in state = value.translation.width }
                            .onEnded { value in
                                if value.translation.width < -width * 0.3 { closeDrawer() }
                            }
                    )
                    .transition(.move(edge: .leading))
                }
                // 屏幕最左边那一条：拉的时候侧栏已经冒出来了，它也得一直在，不然手势半路就断了。
                if !drawerOpen {
                    Color.clear
                        .frame(width: 12)
                        .contentShape(Rectangle())
                        .gesture(openDrawerGesture(minimumDistance: 4))
                }
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .leading)
        }
    }

    private func closeDrawer() {
        withAnimation(.easeOut(duration: 0.24)) { drawerOpen = false }
    }

    // MARK: - 顶栏

    /// 网页的 header：左边开侧栏的箭头，中间「✦ 名字 ୨୧」加一行小字，右边三个点。
    private var header: some View {
        HStack(spacing: 8) {
            Button {
                withAnimation(.easeOut(duration: 0.24)) { drawerOpen = true }
            } label: {
                // 两道横线，上长下短。
                VStack(alignment: .leading, spacing: 5) {
                    Capsule().frame(width: 19, height: 2.2)
                    Capsule().frame(width: 12, height: 2.2)
                }
                .foregroundStyle(Theme.text)
                .frame(width: 40, height: 40)
                .contentShape(Rectangle())
            }
            .accessibilityLabel("打开侧边栏")

            VStack(spacing: 1) {
                (Text("✦  ").font(.system(size: 12.24, weight: .semibold)).foregroundColor(Theme.accent)
                 + Text(headerTitle).font(.system(size: 17, weight: .semibold)).foregroundColor(Theme.text)
                 + Text("  ୨୧").font(.system(size: 14.96, weight: .semibold)).foregroundColor(Theme.accent))
                    .kerning(0.765)
                    .lineLimit(1)
                Text(headerSubtitle)
                    .font(.system(size: 12))
                    .foregroundStyle(Theme.dim)
            }
            .frame(maxWidth: .infinity)

            moreMenu
        }
        .padding(.horizontal, 12)
        .padding(.top, 4)
        .padding(.bottom, 12)
        // 顶栏不再是一整块实色：从上往下渐渐变透明的模糊，下面的聊天隐约透上来。
        .background(
            FadingBlur(fadeTo: .top)
                .padding(.bottom, -28)
                .ignoresSafeArea(edges: .top)
        )
    }

    /// 跟网页的 setTitle 一样：聊天起了名字就用名字，没起就用助手的名字。
    private var headerTitle: String {
        store.chatName.isEmpty ? (store.assistant?.name ?? "Dwell") : store.chatName
    }

    private var headerSubtitle: String {
        store.assistant?.id == "chatgpt" ? "ChatGPT" : "Claude Code"
    }

    private var moreMenu: some View {
        Menu {
            Button {
                showMemory = true
            } label: {
                Label(store.memoryUnseen > 0 ? "记忆 · \(store.memoryUnseen) 条新的" : "记忆", systemImage: "book")
            }
            Toggle(isOn: Binding(get: { store.memoryInjection },
                                 set: { on in Task { await store.setMemoryInjection(on) } })) {
                Label("按需记忆", systemImage: "sparkles")
            }
            Button {
                showSearch = true
            } label: {
                Label("搜索", systemImage: "magnifyingglass")
            }
            Button {
                Task { await store.newChat() }
            } label: {
                Label("新窗口", systemImage: "square.and.pencil")
            }
        } label: {
            Image(systemName: "ellipsis")
                .font(.system(size: 18, weight: .bold))
                .foregroundStyle(Theme.text)
                .frame(width: 40, height: 40)
                // 跟网页一样：有新的待确认记忆时，三个点右上角一颗粉点。
                .overlay(alignment: .topTrailing) {
                    if store.memoryUnseen > 0 {
                        Circle().fill(Theme.accent).frame(width: 7, height: 7).offset(x: -6, y: 9)
                    }
                }
        }
        .accessibilityLabel("更多")
    }

    private func toggleSelected(_ id: String) {
        guard var set = selection else { return }
        if set.contains(id) { set.remove(id) } else { set.insert(id) }
        selection = set
    }

    /// 多选时输入框换成这一条：取消、已选几条、删除。
    private var selectionBar: some View {
        let count = selection?.count ?? 0
        return HStack {
            Button("取消") {
                withAnimation(.easeOut(duration: 0.2)) { selection = nil }
            }
            .foregroundStyle(Theme.text)
            Spacer()
            Text(count == 0 ? "点消息来选" : "已选 \(count) 条")
                .font(.system(size: 14))
                .foregroundStyle(Theme.dim)
            Spacer()
            Button("收进记忆") {
                let ids = selection ?? []
                bookmarking = store.messages.filter { ids.contains($0.id) && !$0.isLocal && $0.kind != .system }
            }
            .fontWeight(.semibold)
            .foregroundStyle(count == 0 ? Theme.dim : Theme.text)
            .disabled(count == 0)
            .padding(.trailing, 14)
            Button("删除") { confirmBulkDelete = true }
                .fontWeight(.semibold)
                .foregroundStyle(count == 0 ? Theme.dim : MemoryStyle.danger)
                .disabled(count == 0)
        }
        .font(.system(size: 16))
        .padding(.horizontal, 22)
        .frame(height: 56)
        .background(GlassBackground(surface: .composer, shape: RoundedRectangle(cornerRadius: 22, style: .continuous)))
        .padding(.horizontal, 12)
        .padding(.bottom, 6)
        .sheet(isPresented: Binding(get: { bookmarking != nil }, set: { if !$0 { bookmarking = nil } })) {
            BookmarkComposeSheet(messages: bookmarking ?? []) {
                withAnimation(.easeOut(duration: 0.2)) { selection = nil }
            }
            .environmentObject(store)
            .presentationDetents([.medium, .large])
        }
        .confirmationDialog("删除这 \(count) 条消息？", isPresented: $confirmBulkDelete, titleVisibility: .visible) {
            Button("删除", role: .destructive) {
                let ids = Array(selection ?? [])
                Task {
                    await store.bulkDelete(ids)
                    withAnimation(.easeOut(duration: 0.2)) { selection = nil }
                }
            }
        } message: {
            Text("删了之后的聊天不会再读到它们，也找不回来。")
        }
    }

    /// 手指在翻：露出「回到最新」，停手 1.5 秒后收起。
    private func revealLatestPill() {
        guard store.browsing else { return }
        if !latestPillShown { latestPillShown = true }
        latestPillHide?.cancel()
        latestPillHide = Task { @MainActor in
            try? await Task.sleep(for: .milliseconds(1500))
            if !Task.isCancelled { latestPillShown = false }
        }
    }

    private var pullAwayGesture: some Gesture {
        DragGesture(minimumDistance: 10).onChanged { value in
            guard value.translation.height > 10,
                  value.translation.height > abs(value.translation.width) else { return }
            settle?.cancel()
            if !pulledAway { pulledAway = true }
        }
        .onEnded { _ in
            // 手指松开时人还在最底下（只是轻轻带了一下、回弹回来）：不算翻走。
            // 不清的话，底部那一格一直没消失过，就再也等不到它「重新出现」来清这个标记。
            if atBottom { pulledAway = false }
        }
    }

    /// 新来的东西要不要带着画面贴底：还在底下，或者不是她自己翻走的（内容一下长高把底挤出去了）。
    private var following: Bool { atBottom || !pulledAway }

    /// 聊天记录是懒加载的，滚过去的路上上面的气泡才量出真高度，第一下常常差一截；
    /// 所以落地后再补两下（不带动画），保证真的到最底。
    private func scrollToBottom(_ proxy: ScrollViewProxy, animated: Bool = true) {
        HangWatch.shared.note(animated ? "scrollToBottom" : "scrollToBottom(still)")
        if animated {
            withAnimation(.easeOut(duration: 0.2)) { proxy.scrollTo(bottomID, anchor: .bottom) }
        } else {
            proxy.scrollTo(bottomID, anchor: .bottom)
        }
        settleAtBottom(proxy)
    }

    /// 补的那两下。同一时间只留一份：字一个一个往外冒时每次都会来，不攒成一串各滚各的。
    /// falling：键盘收回去了，聊天记录落回底。必须等键盘的动画走完再滚：
    /// 半路就去贴底，位置是按折了一半的布局算的，会滚过头，整屏气泡全跑到看不见的地方。
    private func settleAtBottom(_ proxy: ScrollViewProxy, falling: Bool = false) {
        settle?.cancel()
        let waits: [UInt64] = falling ? [380_000_000, 550_000_000] : [250_000_000, 350_000_000]
        settle = Task { @MainActor in
            for (index, wait) in waits.enumerated() {
                try? await Task.sleep(nanoseconds: wait)
                if Task.isCancelled { return }
                if falling && index == 0 {
                    withAnimation(.easeOut(duration: 0.22)) { proxy.scrollTo(bottomID, anchor: .bottom) }
                } else {
                    proxy.scrollTo(bottomID, anchor: .bottom)
                }
            }
        }
    }
}

// MARK: - 一条消息

private struct BubbleMaxWidthKey: EnvironmentKey {
    static let defaultValue: CGFloat = 300
}

extension EnvironmentValues {
    var bubbleMaxWidth: CGFloat {
        get { self[BubbleMaxWidthKey.self] }
        set { self[BubbleMaxWidthKey.self] = newValue }
    }
}

struct MessageRow: View {
    @EnvironmentObject private var store: ChatStore
    @ObservedObject private var voice = VoicePlayer.shared

    let message: Message
    let actionsOpen: Bool
    let onToggleActions: () -> Void
    let onEdit: (Message) -> Void
    let onDelete: (Message) -> Void
    let onVersions: (Message) -> Void
    /// 「⋯」里点「选择消息」：进入多选，先把这条勾上。
    let onSelect: () -> Void

    @State private var showUsage = false
    /// 正在给他这条挑表情。
    @State private var reacting = false
    @State private var confirmRegenerate = false

    var body: some View {
        rowBody
            // 重新生成会换掉这一轮回复：先问一句（旧的那版会留在版本记录里）。
            .confirmationDialog("重新生成这条回复？", isPresented: $confirmRegenerate, titleVisibility: .visible) {
                Button("重新生成") { Task { await store.regenerate(message) } }
                Button("取消", role: .cancel) {}
            } message: {
                Text("现在这版会留在「查看版本」里。")
            }
    }

    @ViewBuilder
    private var rowBody: some View {
        switch message.kind {
        case .system:
            Text(message.text)
                .font(.system(size: 11.5))
                .foregroundStyle(Theme.dim)
                .frame(maxWidth: .infinity)
        case .me, .gu:
            let isMe = message.kind == .me
            VStack(alignment: isMe ? .trailing : .leading, spacing: 6) {
                if message.fromHeartbeat && !isMe {
                    Divider(text: "\(store.assistant?.name ?? "Cloudy") 主动发了一条消息")
                        .padding(.bottom, 4)
                }
                if !message.thinking.isEmpty || !message.tools.isEmpty {
                    HStack(spacing: 6) {
                        if !message.thinking.isEmpty {
                            ThinkingView(text: message.thinking, live: false)
                        }
                        if !message.tools.isEmpty {
                            ToolChip(uses: message.toolUses)
                        }
                    }
                }
                if let quote = message.quote {
                    QuoteBlock(quote: quote) { store.openQuote(quote) }
                        .frame(maxWidth: 280, alignment: isMe ? .trailing : .leading)
                }
                let voiceBar = message.voice && !isMe && !message.text.isEmpty
                // 表情挂在最后一个看得见的东西上：一般是最后一个气泡；只发了图就挂在最后一张图上。
                let badgeOnImage = message.bubbles.isEmpty && !voiceBar
                ForEach(Array(message.images.enumerated()), id: \.offset) { index, url in
                    MessageImage(url: url)
                        .modifier(ReactionHost(message: message, isMe: isMe, reacting: $reacting,
                                               active: badgeOnImage && index == message.images.count - 1))
                }
                if voiceBar {
                    VoiceBar(messageID: message.id, text: message.text, pending: false) {
                        bubbleList(isMe: isMe, badge: false)
                    }
                    .contextMenu { menu(copying: message.text) }
                    .onTapGesture { onToggleActions() }
                    .modifier(ReactionHost(message: message, isMe: isMe, reacting: $reacting, active: true))
                } else {
                    bubbleList(isMe: isMe, badge: true)
                }
                if isMe && !message.memoryPicks.isEmpty {
                    MemoryPicksNote(picks: message.memoryPicks)
                }
                // 还没冒完就先不挂 token 和按钮。
                if store.shown[message.id] == nil {
                    footer(isMe: isMe)
                }
                if message.usage.cacheCheckpoint {
                    Divider(text: "已达50条缓存点，下一条将重新缓存").padding(.top, 4)
                }
            }
            .frame(maxWidth: .infinity, alignment: isMe ? .trailing : .leading)
        }
    }

    /// 一条消息的文字气泡（分条的话是好几个）。最后一个带小尖角：他的在左下，我的在右下。
    @ViewBuilder
    private func bubbleList(isMe: Bool, badge: Bool) -> some View {
        let parts = message.bubbles
        // 他的还在排队冒的，只画已经露出来的那几个。
        let visible = min(store.shown[message.id] ?? parts.count, parts.count)
        ForEach(Array(parts.prefix(visible).enumerated()), id: \.offset) { index, text in
            Bubble(text: text, isMe: isMe, tail: true,
                   reaction: ReactionHost(message: message, isMe: isMe, reacting: $reacting,
                                          active: badge && index == visible - 1))
                .modifier(BubbleEntrance(delay: store.entering.contains(message.id) ? 0 : nil, isMe: isMe))
                .transition(BubbleEntrance.insertion(isMe: isMe))
                .contentShape(Rectangle())
                .onTapGesture { onToggleActions() }
                .contextMenu { menu(copying: text) }
        }
    }

    /// 气泡下面那一行：点开消息时左边是一排按钮和时间，他的回复右边一直挂着这轮用了多少 token。
    @ViewBuilder
    private func footer(isMe: Bool) -> some View {
        let tokens = !isMe ? message.usage.shown : 0
        if (actionsOpen && !message.isLocal) || tokens > 0 {
            HStack(spacing: 14) {
                if isMe { Spacer(minLength: 0) }
                if actionsOpen && !message.isLocal {
                    actions(isMe: isMe)
                        .transition(.opacity)
                }
                if !isMe {
                    Spacer(minLength: 0)
                    if tokens > 0 {
                        Button { showUsage.toggle() } label: {
                            Text("\(tokens.formatted()) tokens")
                                .font(.system(size: 10.5).monospacedDigit())
                                .foregroundStyle(Theme.dim.opacity(0.66))
                                .lineLimit(1)
                                .minimumScaleFactor(0.8)
                        }
                        .buttonStyle(.plain)
                        .popover(isPresented: $showUsage) {
                            UsageDetail(usage: message.usage)
                                .presentationCompactAdaptation(.popover)
                        }
                    }
                }
            }
            .padding(.horizontal, 4)
            .frame(maxWidth: .infinity)
        }
    }

    private func actions(isMe: Bool) -> some View {
        HStack(spacing: 14) {
            if !isMe {
                let playing = voice.currentID == message.id && voice.state != .idle
                iconButton(playing ? "stop.fill" : "speaker.wave.2", playing ? "停止朗读" : "播放整轮回复") {
                    withAnimation(.spring(duration: 0.35, bounce: 0.15)) { voice.readAloud(message.id) }
                }
                iconButton("arrow.clockwise", "重新生成") { confirmRegenerate = true }
                    .disabled(store.isReplying)
                iconButton("face.smiling", "贴个表情") { reacting = true }
            }
            iconButton("arrowshape.turn.up.left", "引用这条") { startQuote() }
            iconButton("trash", "删除消息") { onDelete(message) }
            Menu {
                Button { onEdit(message) } label: { Label("编辑", systemImage: "pencil") }
                Button { onSelect() } label: { Label("选择消息", systemImage: "checkmark.circle") }
                Button {
                    Task { await quote() }
                } label: { Label("摘进最喜欢的话", systemImage: "quote.bubble") }
                if !isMe {
                    Button { onVersions(message) } label: { Label("查看版本", systemImage: "clock.arrow.circlepath") }
                }
                Button {
                    Task { await branch() }
                } label: { Label("从这里创建分支", systemImage: "arrow.triangle.branch") }
            } label: {
                Image(systemName: "ellipsis")
                    .font(.system(size: 15))
                    .foregroundStyle(Theme.dim)
                    .frame(width: 22, height: 22)
            }
            .accessibilityLabel("更多消息操作")
            // 不让它被挤：挤窄了它会一个字一行竖着折下去，把这一排撑得很高，气泡和按钮之间就空出一大截。
            Text(message.at.formatted(date: .omitted, time: .shortened))
                .font(.system(size: 12).monospacedDigit())
                .foregroundStyle(Theme.dim)
                .lineLimit(1)
                .fixedSize()
        }
    }

    private func iconButton(_ icon: String, _ label: String, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Image(systemName: icon)
                .font(.system(size: 15))
                .foregroundStyle(Theme.dim)
                .frame(width: 22, height: 22)
        }
        .buttonStyle(.plain)
        .accessibilityLabel(label)
    }

    /// 引用这条：输入框上方出现一条小引用，下一条发出去时带上。
    private func startQuote() {
        withAnimation(.easeOut(duration: 0.18)) { store.quoting = message }
        if actionsOpen { onToggleActions() }
    }

    /// 摘进最喜欢的话：点的是哪个气泡都一样，摘的是这一轮完整的回复（自己的话就是这一条）。
    private func quote() async {
        let turn = message.kind == .gu ? store.turn(of: message) : [message]
        let text = turn.map { $0.text.trimmingCharacters(in: .whitespacesAndNewlines) }
            .filter { !$0.isEmpty }
            .joined(separator: "\n\n")
        guard !text.isEmpty else { return store.flash("这条没有可以摘的文字") }
        let day = HomeClock.day(turn.first?.at ?? message.at)
        do {
            _ = try await API.shared.request("POST", "api/quotes", body: ["quote": text, "date": day])
            store.flash("收进 Journal 了，可以去那句下面写为什么喜欢")
        } catch {
            store.flash("没收进去，再试一次")
        }
    }

    private func branch() async {
        do {
            let json = try await API.shared.request("POST", "api/messages/\(message.id)/branch")
            if let chat = (json["chat"] as? [String: Any])?["id"] as? String {
                await store.switchChat(chat)
                store.flash("开了一个新分支")
            } else {
                await store.refresh()
            }
        } catch {
            store.flash("分支没开成")
        }
    }

    @ViewBuilder
    private func menu(copying text: String) -> some View {
        Button {
            UIPasteboard.general.string = text
        } label: {
            Label("拷贝", systemImage: "doc.on.doc")
        }
        // 本地刚发、还没落库的那条，后端还不认识它。
        if !message.isLocal {
            if message.kind == .gu {
                Button {
                    // 等长按菜单收起来再问，不然弹窗会被吞掉。
                    Task {
                        try? await Task.sleep(for: .milliseconds(350))
                        confirmRegenerate = true
                    }
                } label: {
                    Label("重新生成", systemImage: "arrow.clockwise")
                }
                .disabled(store.isReplying)
                Button {
                    // 等长按菜单收起来再弹，不然两个一起动，弹窗会被吞掉。
                    Task {
                        try? await Task.sleep(for: .milliseconds(350))
                        reacting = true
                    }
                } label: {
                    Label("贴个表情", systemImage: "face.smiling")
                }
            }
            Button { startQuote() } label: {
                Label("引用", systemImage: "arrowshape.turn.up.left")
            }
            Button {
                onEdit(message)
            } label: {
                Label("编辑", systemImage: "pencil")
            }
            Button(role: .destructive) {
                onDelete(message)
            } label: {
                Label("删除", systemImage: "trash")
            }
        }
    }

    /// 网页的那种居中细线 + 小字（主动消息、缓存点）。
    private struct Divider: View {
        let text: String

        var body: some View {
            HStack(spacing: 10) {
                LinearGradient(colors: [.clear, Theme.dim.opacity(0.35)], startPoint: .leading, endPoint: .trailing)
                    .frame(height: 1)
                Text(text).font(.system(size: 11)).tracking(0.6).foregroundStyle(Theme.dim).fixedSize()
                LinearGradient(colors: [Theme.dim.opacity(0.35), .clear], startPoint: .leading, endPoint: .trailing)
                    .frame(height: 1)
            }
            .frame(maxWidth: .infinity)
            .padding(.vertical, 6)
        }
    }
}

/// 点 token 数弹出来的明细，跟网页的 .msg-usage-pop 一样几行。
struct UsageDetail: View {
    let usage: MessageUsage

    var body: some View {
        let cacheUsed = usage.cached > 0 || usage.cacheWrite > 0
        VStack(alignment: .leading, spacing: 6) {
            row("↑", "\(usage.input.formatted()) " + (cacheUsed ? "未缓存输入" : "输入"))
            if usage.cached > 0 { row("↳", "\(usage.cached.formatted()) 缓存读取") }
            if usage.cacheWrite > 0 { row("↟", "\(usage.cacheWrite.formatted()) 缓存写入") }
            row("↓", "\(usage.output.formatted()) 输出")
            if usage.tokensPerSecond > 0 { row("ϟ", String(format: "%.1f tokens/s", usage.tokensPerSecond)) }
            if usage.durationMS > 0 {
                let seconds = Double(usage.durationMS) / 1000
                row("◷", seconds < 10 ? String(format: "%.1f 秒", seconds) : "\(Int(seconds.rounded())) 秒")
            }
        }
        .font(.system(size: 12).monospacedDigit())
        .foregroundStyle(Theme.text)
        .padding(14)
        .frame(minWidth: 170, alignment: .leading)
    }

    private func row(_ mark: String, _ text: String) -> some View {
        HStack(spacing: 6) {
            Text(mark).foregroundStyle(Theme.dim).frame(width: 16)
            Text(text)
        }
    }
}

/// 「查看版本」：重新生成、编辑之前的旧版本都在这里。
struct VersionsSheet: View {
    let message: Message
    /// 这一轮的第一条：重新生成前的旧版本记在它身上。
    let anchor: Message
    @EnvironmentObject private var store: ChatStore
    @Environment(\.dismiss) private var dismiss
    @State private var versions: [Version] = []
    @State private var loaded = false
    @State private var choosing: Version?
    @State private var working = false
    @State private var note = ""

    struct Version: Identifiable {
        let id: String
        let text: String
        let title: String
    }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 12) {
                    card("当前版本", store.turn(of: message).map(\.text).joined(separator: "\n\n"))
                    ForEach(versions) { item in
                        card(item.title, item.text, version: item)
                    }
                    if loaded && versions.isEmpty {
                        Text("这条回复还没有旧版本。").font(.system(size: 13)).foregroundStyle(Theme.dim)
                    }
                    if !note.isEmpty {
                        Text(note).font(.system(size: 13)).foregroundStyle(Theme.dim)
                    }
                }
                .padding(18)
            }
            .background(PaperBackground())
            .navigationTitle("版本")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .confirmationAction) { Button("好") { dismiss() } }
            }
            .confirmationDialog("用这个版本接着聊？",
                                isPresented: Binding(get: { choosing != nil }, set: { if !$0 { choosing = nil } }),
                                titleVisibility: .visible) {
                Button("用这个版本") {
                    if let choosing { Task { await restore(choosing) } }
                }
                Button("取消", role: .cancel) {}
            } message: {
                Text("现在这版会存成旧版本，不会丢。换好后他下一句会把聊天记录从头读一遍，确定读到的是这一版。")
            }
            .task { await load() }
        }
    }

    private func card(_ title: String, _ text: String, version: Version? = nil) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(title).font(.system(size: 12)).foregroundStyle(Theme.dim)
            Text(text).font(.system(size: 14.5)).lineSpacing(5).foregroundStyle(Theme.text).textSelection(.enabled)
            if let version {
                Button { choosing = version } label: {
                    Label("用这个版本接着聊", systemImage: "arrow.uturn.backward")
                        .font(.system(size: 13, weight: .semibold))
                        .foregroundStyle(Theme.accent)
                        .padding(.horizontal, 12)
                        .padding(.vertical, 7)
                        .background(Capsule().fill(Theme.accent.opacity(0.12)))
                }
                .buttonStyle(.plain)
                .disabled(working || store.isReplying)
                .padding(.top, 2)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(14)
        .background(RoundedRectangle(cornerRadius: 16, style: .continuous).fill(Theme.bubble))
    }

    /// 重新生成前的旧版本记在这一轮的第一条上，编辑前的记在被改的那条上，两处都拿。
    private func load() async {
        let formatter = DateFormatter()
        formatter.locale = Locale(identifier: "zh_CN")
        formatter.dateFormat = "M月d日 HH:mm"
        var items: [[String: Any]] = []
        let ids = anchor.id == message.id ? [message.id] : [anchor.id, message.id]
        for id in ids {
            guard let json = try? await API.shared.request("GET", "api/messages/\(id)/versions") else { continue }
            items += json["versions"] as? [[String: Any]] ?? []
        }
        items.sort { (($0["made"] as? NSNumber)?.doubleValue ?? 0) > (($1["made"] as? NSNumber)?.doubleValue ?? 0) }
        versions = items.enumerated().map { index, item in
            let reason: String
            switch item["reason"] as? String {
            case "regenerated": reason = "重新生成前"
            case "restored": reason = "换版本前"
            default: reason = "编辑前"
            }
            let made = (item["made"] as? NSNumber).map { " · " + formatter.string(from: Date(timeIntervalSince1970: $0.doubleValue)) } ?? ""
            return Version(id: item["id"] as? String ?? UUID().uuidString,
                           text: item["content"] as? String ?? "",
                           title: "旧版本 \(index + 1)（\(reason)）" + made)
        }
        loaded = true
    }

    private func restore(_ version: Version) async {
        working = true
        defer { working = false }
        do {
            _ = try await API.shared.request("POST", "api/messages/\(message.id)/versions/\(version.id)/restore")
            try? await store.reloadMessages()
            dismiss()
        } catch {
            note = "没换成：" + error.localizedDescription
        }
    }
}

/// 网页的气泡：圆角、淡粉毛玻璃、很浅的影子。样子跟「设置 → 玻璃效果」走：
/// 我的消息一套，Cloudy 一套，ChatGPT 一套，浅色深色各一套。
struct Bubble: View {
    let text: String
    var isMe = false
    /// 最后一个气泡带个小尖角：他的在左下，我的在右下。
    var tail = false
    /// 只装三个点的气泡：他在打字。
    var typing = false
    /// 角上挂的表情。要挂在气泡本身上，不能挂在外面那个 85% 宽的框上，不然会飘到框的边上去。
    var reaction: ReactionHost? = nil
    @Environment(\.bubbleMaxWidth) private var maxWidth
    @Environment(\.colorScheme) private var scheme
    @Environment(\.assistantID) private var assistant
    @ObservedObject private var appearance = Appearance.shared

    var body: some View {
        let style = appearance.style(isMe ? "me" : assistant, scheme == .dark ? "dark" : "light")
        let r = style.radius
        let tip: CGFloat = min(5, r)
        let shape = UnevenRoundedRectangle(
            topLeadingRadius: r,
            bottomLeadingRadius: tail && !isMe ? tip : r,
            bottomTrailingRadius: tail && isMe ? tip : r,
            topTrailingRadius: r,
            style: .continuous)
        let rendered = Self.render(text)
        Group {
            if typing {
                TypingDots(color: style.textColor)
                    .frame(height: 22)
            } else if Self.hasEmphasis(rendered) {
                // 有斜体：中文字体没有斜体字形，SwiftUI 画不歪，换 UIKit 把那几个字倾斜着画。
                SlantedText(text: rendered, color: UIColor(style.textColor))
            } else {
                Text(rendered)
                    .font(Theme.bubbleFont)
                    .lineSpacing(Theme.bubbleLineSpacing)
                    .foregroundStyle(style.textColor)
            }
        }
            .padding(.horizontal, 14)
            .padding(.vertical, 8)
            .background {
                if appearance.usesLiquidGlass, #available(iOS 26.0, *) {
                    // Liquid Glass：气泡的底色当作玻璃的染色。
                    LiquidPane(shape: shape, glass: LiquidGlass.make(
                        tint: style.backgroundColor,
                        clear: BlurLevel.of(style.blur).rawValue <= BlurLevel.faint.rawValue))
                } else {
                    ZStack {
                        // 模糊按设置的档位；调到「关」就不模糊。
                        if style.blur > 0 { BackdropBlur(radius: style.blur).clipShape(shape) }
                        shape.fill(style.backgroundColor)
                    }
                }
            }
            .frostedOnly { view in
                view
                    .overlay(shape.stroke(style.borderColor, lineWidth: style.borderWidth))
                    .shadow(color: Theme.bubbleShadow, radius: 10, y: 6)
            }
            .modifier(OptionalModifier(modifier: reaction))
            // 自己说的靠右：这个框占满 85% 宽，气泡贴着框的右边。
            .frame(maxWidth: maxWidth, alignment: isMe ? .trailing : .leading)
            .fixedSize(horizontal: false, vertical: true)
    }

    /// 只认行内 Markdown（加粗、斜体、代码、链接），换行原样保留。解析不了就当纯文本。
    /// 标准 Markdown 对中文里的 *…* 很挑（挨着标点就不认），剩下没认出来的 *…* 再补认成斜体。
    static func render(_ text: String) -> AttributedString {
        let options = AttributedString.MarkdownParsingOptions(
            interpretedSyntax: .inlineOnlyPreservingWhitespace
        )
        var attr = (try? AttributedString(markdown: text, options: options)) ?? AttributedString(text)
        let plain = String(attr.characters)
        guard plain.contains("*"),
              let regex = try? NSRegularExpression(pattern: "(?<!\\*)\\*([^*\\n]+?)\\*(?!\\*)") else { return attr }
        let ns = plain as NSString
        // 从后往前改，前面的位置不会被挪动。
        for match in regex.matches(in: plain, range: NSRange(location: 0, length: ns.length)).reversed() {
            guard let whole = Range(match.range, in: plain), let inner = Range(match.range(at: 1), in: plain) else { continue }
            let start = plain.distance(from: plain.startIndex, to: whole.lowerBound)
            let innerStart = plain.distance(from: plain.startIndex, to: inner.lowerBound)
            let innerEnd = plain.distance(from: plain.startIndex, to: inner.upperBound)
            let chars = attr.characters
            let a = chars.index(chars.startIndex, offsetBy: innerStart)
            let b = chars.index(chars.startIndex, offsetBy: innerEnd)
            var intent = attr[a..<b].inlinePresentationIntent ?? []
            intent.insert(.emphasized)
            attr[a..<b].inlinePresentationIntent = intent
            let closing = attr.characters.index(attr.characters.startIndex, offsetBy: innerEnd)
            attr.characters.remove(at: closing)
            let opening = attr.characters.index(attr.characters.startIndex, offsetBy: start)
            attr.characters.remove(at: opening)
        }
        return attr
    }

    static func hasEmphasis(_ attr: AttributedString) -> Bool {
        attr.runs.contains { $0.inlinePresentationIntent?.contains(.emphasized) == true }
    }
}

/// 网页回复上方那颗小胶囊。
struct Chip<Content: View>: View {
    @ViewBuilder let content: Content

    var body: some View {
        HStack(spacing: 5) { content }
            .font(.system(size: 11.5))
            .foregroundStyle(Theme.chipText)
            .padding(.horizontal, 9)
            .padding(.vertical, 5)
            .background(Capsule().fill(Theme.chip))
            .overlay(Capsule().stroke(Theme.chipBorder, lineWidth: 1))
            .shadow(color: Theme.bubbleShadow.opacity(0.6), radius: 5, y: 3)
    }
}

/// 「thinking ›」胶囊，点开在下面展开思考内容。
struct ThinkingView: View {
    let text: String
    /// 还在想：小灯泡跟着呼吸。
    let live: Bool
    @State private var expanded = false
    @Environment(\.bubbleMaxWidth) private var maxWidth

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Button {
                withAnimation(.easeOut(duration: 0.2)) { expanded.toggle() }
            } label: {
                Chip {
                    Image(systemName: "lightbulb")
                        .font(.system(size: 11))
                        .symbolEffect(.pulse, isActive: live)
                    Text("thinking")
                    Text("›")
                        .rotationEffect(.degrees(expanded ? 90 : 0))
                }
            }
            .buttonStyle(.plain)
            if expanded {
                Text(text)
                    .font(.system(size: 13))
                    .lineSpacing(3)
                    .foregroundStyle(Theme.chipText)
                    .padding(.horizontal, 12)
                    .padding(.vertical, 9)
                    .background(RoundedRectangle(cornerRadius: 14, style: .continuous).fill(Theme.chip))
                    .overlay(RoundedRectangle(cornerRadius: 14, style: .continuous).stroke(Theme.chipBorder, lineWidth: 1))
                    .frame(maxWidth: maxWidth, alignment: .leading)
                    .textSelection(.enabled)
            }
        }
    }
}

/// 有就套上，没有就原样。
struct OptionalModifier<M: ViewModifier>: ViewModifier {
    let modifier: M?

    @ViewBuilder
    func body(content: Content) -> some View {
        if let modifier {
            content.modifier(modifier)
        } else {
            content
        }
    }
}

/// 消息角上的那个表情，和给他的消息挑表情的小弹窗，都挂在这条消息最后一个气泡（或最后一张图）上。
struct ReactionHost: ViewModifier {
    @EnvironmentObject private var store: ChatStore
    let message: Message
    let isMe: Bool
    @Binding var reacting: Bool
    let active: Bool

    @ViewBuilder
    func body(content: Content) -> some View {
        if active {
            content
                // 挂在朝里的那个角：我的在左下，他的在右下。往外探出大半个，只压住气泡的圆角，不挡字。
                .overlay(alignment: isMe ? .bottomLeading : .bottomTrailing) {
                    if !message.reaction.isEmpty {
                        ReactionBadge(emoji: message.reaction)
                            .id(message.reaction)
                            .offset(x: isMe ? -15 : 15, y: 19)
                            // 冒出来从六成大小弹到原样；撤掉时很快淡掉。
                            .transition(.asymmetric(
                                insertion: .scale(scale: 0.6).combined(with: .opacity),
                                removal: .opacity.animation(.easeOut(duration: 0.12))))
                    }
                }
                // 给挂出来的那半个表情留地方，不压到下面那一行。
                .padding(.bottom, message.reaction.isEmpty ? 0 : 18)
                .popover(isPresented: $reacting) {
                    ReactionPicker(current: message.reaction) { emoji in
                        reacting = false
                        Task { await store.react(message, with: emoji) }
                    }
                    .presentationCompactAdaptation(.popover)
                }
        } else {
            content
        }
    }
}

struct ReactionBadge: View {
    let emoji: String

    var body: some View {
        Text(emoji)
            .font(.system(size: 15))
            .lineLimit(1)
            .padding(.horizontal, 5)
            .frame(minWidth: 28, minHeight: 28)
            .background(Capsule().fill(Theme.bubble))
            .overlay(Capsule().stroke(Theme.bubbleBorder, lineWidth: 1))
            .shadow(color: Color(red: 72/255, green: 54/255, blue: 64/255).opacity(0.16), radius: 5, y: 2)
            .accessibilityLabel("表情 \(emoji)")
    }
}

/// 给他的消息挑表情：常用的一排点一下就贴，别的表情在下面那格里打。贴着的那个再点一下是撤掉。
struct ReactionPicker: View {
    let current: String
    let pick: (String) -> Void
    @State private var other = ""

    static let quick = ["❤️", "🥰", "😂", "🥺", "😭", "👍", "🔥", "✨"]

    var body: some View {
        // 贴着的不在常用里，就排在最前面，好点它撤掉。
        let row = (current.isEmpty || Self.quick.contains(current) ? [] : [current]) + Self.quick
        VStack(spacing: 10) {
            HStack(spacing: 2) {
                ForEach(row, id: \.self) { emoji in
                    Button { pick(emoji) } label: {
                        Text(emoji)
                            .font(.system(size: 22))
                            .frame(width: 34, height: 34)
                            .background(Circle().fill(emoji == current ? Theme.accent.opacity(0.28) : .clear))
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel(emoji == current ? "撤掉 \(emoji)" : "贴 \(emoji)")
                }
            }
            TextField("别的表情", text: $other)
                .font(.system(size: 13))
                .multilineTextAlignment(.center)
                .padding(.vertical, 7)
                .padding(.horizontal, 12)
                .background(Capsule().fill(Theme.dim.opacity(0.12)))
                // 打进一个表情就贴上，不用再按什么。
                .onChange(of: other) { _, text in
                    if let emoji = Self.lastEmoji(text) { pick(emoji) }
                }
        }
        .padding(12)
    }

    static func lastEmoji(_ text: String) -> String? {
        guard let character = text.last, let first = character.unicodeScalars.first,
              first.properties.isEmoji,
              first.properties.isEmojiPresentation || character.unicodeScalars.count > 1 else { return nil }
        return String(character)
    }
}

struct ToolChip: View {
    let uses: [ToolUse]
    @State private var open = false

    var body: some View {
        Button { open = true } label: {
            Chip {
                Image(systemName: "wrench")
                    .font(.system(size: 10.5))
                Text(uses.count == 1 ? uses[0].shortName : "\(uses[0].shortName) 等 \(uses.count) 个")
                    .lineLimit(1)
                Image(systemName: "chevron.right")
                    .font(.system(size: 8.5, weight: .semibold))
            }
        }
        .buttonStyle(.plain)
        .accessibilityLabel("看这次用了哪些工具")
        .sheet(isPresented: $open) {
            ToolCallsSheet(uses: uses)
                .presentationDetents([.medium, .large])
        }
    }
}

/// 点开工具胶囊：每一次调用的参数和结果，一条一条列出来。
struct ToolCallsSheet: View {
    let uses: [ToolUse]
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    ForEach(uses) { use in ToolCallCard(use: use) }
                }
                .padding(16)
            }
            .background(PaperBackground())
            .navigationTitle("用过的工具")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .confirmationAction) { Button("好") { dismiss() } }
            }
        }
    }
}

private struct ToolCallCard: View {
    let use: ToolUse
    @State private var expanded = false
    private static let fold = 1200

    var body: some View {
        let result = Self.pretty(use.result)
        VStack(alignment: .leading, spacing: 8) {
            HStack(spacing: 6) {
                Image(systemName: use.isError ? "exclamationmark.triangle" : "wrench")
                    .foregroundStyle(use.isError ? MemoryStyle.danger : Theme.accent)
                Text(use.shortName).font(.system(size: 14, weight: .semibold))
                Spacer()
                Button {
                    UIPasteboard.general.string = "\(use.name)\n\(use.arguments)\n\n\(use.result)"
                } label: {
                    Image(systemName: "doc.on.doc").font(.system(size: 13))
                }
                .buttonStyle(.plain)
                .foregroundStyle(Theme.dim)
                .accessibilityLabel("复制这次调用")
            }
            .foregroundStyle(Theme.text)
            section("参数", Self.pretty(use.arguments))
            section(use.isError ? "出错了" : "结果",
                    expanded || result.count <= Self.fold ? result : String(result.prefix(Self.fold)) + "…")
            if result.count > Self.fold {
                Button(expanded ? "收起" : "展开全部（\(result.count) 字）") {
                    withAnimation(.easeOut(duration: 0.2)) { expanded.toggle() }
                }
                .font(.system(size: 12.5))
                .foregroundStyle(Theme.accent)
                .buttonStyle(.plain)
            }
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: 16, style: .continuous).fill(MemoryStyle.card))
        .overlay(RoundedRectangle(cornerRadius: 16, style: .continuous).stroke(MemoryStyle.border, lineWidth: 1))
    }

    private func section(_ title: String, _ text: String) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(title).font(.system(size: 11.5)).foregroundStyle(Theme.dim)
            Text(text.isEmpty ? "（空）" : text)
                .font(.system(size: 12.5, design: .monospaced))
                .foregroundStyle(Theme.text)
                .textSelection(.enabled)
                .frame(maxWidth: .infinity, alignment: .leading)
        }
    }

    /// JSON 排成好读的样子（中文不转义）；不是 JSON 就原样。
    static func pretty(_ raw: String) -> String {
        guard let data = raw.data(using: .utf8),
              let object = try? JSONSerialization.jsonObject(with: data),
              JSONSerialization.isValidJSONObject(object),
              let out = try? JSONSerialization.data(withJSONObject: object,
                                                    options: [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes]),
              let text = String(data: out, encoding: .utf8) else { return raw }
        return text
    }
}

struct DaySeparator: View {
    let date: Date

    var body: some View {
        Text(label)
            .font(.system(size: 11.5))
            .foregroundStyle(Theme.dim)
            .frame(maxWidth: .infinity)
            .padding(.vertical, 2)
    }

    private var label: String {
        let calendar = Calendar.current
        if calendar.isDateInToday(date) { return "今天" }
        if calendar.isDateInYesterday(date) { return "昨天" }
        let sameYear = calendar.isDate(date, equalTo: Date(), toGranularity: .year)
        return date.formatted(
            sameYear
                ? .dateTime.month().day().weekday(.wide)
                : .dateTime.year().month().day().weekday(.wide)
        )
    }
}

struct EditMessageSheet: View {
    let message: Message
    let onSave: (String) -> Void

    @Environment(\.dismiss) private var dismiss
    @State private var text: String

    /// parts：要一起改的那几条（他的一整轮回复会拆成好几条），中间空一行连起来。
    init(message: Message, parts: [Message], onSave: @escaping (String) -> Void) {
        self.message = message
        self.onSave = onSave
        _text = State(initialValue: parts.map { $0.text.trimmingCharacters(in: .whitespacesAndNewlines) }
            .joined(separator: "\n\n"))
    }

    var body: some View {
        NavigationStack {
            StableTextView(text: $text, fontSize: 17, focusOnAppear: true)
                .padding(.horizontal, 12)
                .background(Theme.background)
                .navigationTitle(message.kind == .me ? "改我说的话" : "改这条回复")
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) {
                        Button("取消") { dismiss() }
                    }
                    ToolbarItem(placement: .confirmationAction) {
                        Button("保存") {
                            onSave(text)
                            dismiss()
                        }
                        .disabled(text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                    }
                }
        }
    }
}

struct TypingDots: View {
    var color: Color = Theme.accent

    /// 三个点轮流由浅变深再变浅，像一道波从左走到右（跟信息 app 的「正在输入」一样）。
    var body: some View {
        TimelineView(.animation(minimumInterval: 1.0 / 30)) { timeline in
            let t = timeline.date.timeIntervalSinceReferenceDate
            HStack(spacing: 5) {
                ForEach(0..<3, id: \.self) { index in
                    // 一圈 1.2 秒，每个点晚 0.2 秒；亮的时候稍微大一点点。
                    let wave = max(0, sin((t / 1.2 - Double(index) * 0.18) * 2 * .pi))
                    Circle()
                        .fill(color)
                        .frame(width: 7, height: 7)
                        .opacity(0.25 + 0.65 * wave)
                        .scaleEffect(1 + 0.12 * wave)
                }
            }
            .padding(.horizontal, 2)
        }
    }
}

/// 带斜体的气泡文字：用 UILabel 画，斜体那几段用 obliqueness 倾斜（中文也会歪）。
/// 粗体、行内代码、链接照常；字号、行距跟普通气泡一样。
struct SlantedText: UIViewRepresentable {
    let text: AttributedString
    let color: UIColor

    func makeUIView(context: Context) -> UILabel {
        let label = UILabel()
        label.numberOfLines = 0
        label.lineBreakMode = .byWordWrapping
        label.setContentCompressionResistancePriority(.defaultLow, for: .horizontal)
        return label
    }

    func updateUIView(_ label: UILabel, context: Context) {
        label.attributedText = Self.convert(text, color: color)
    }

    func sizeThatFits(_ proposal: ProposedViewSize, uiView label: UILabel, context: Context) -> CGSize? {
        let width = proposal.width ?? 10_000
        let size = label.sizeThatFits(CGSize(width: width, height: .greatestFiniteMagnitude))
        return CGSize(width: min(ceil(size.width), width), height: ceil(size.height))
    }

    static func convert(_ text: AttributedString, color: UIColor) -> NSAttributedString {
        let size: CGFloat = 14.5
        let style = NSMutableParagraphStyle()
        style.lineSpacing = Theme.bubbleLineSpacing
        let out = NSMutableAttributedString()
        // *…* 里多是动作、旁白，比正文淡一些，退到后面。按字色原本的透明度再打六折。
        var alpha: CGFloat = 1
        color.getRed(nil, green: nil, blue: nil, alpha: &alpha)
        let aside = color.withAlphaComponent(alpha * Theme.emphasisOpacity)
        for run in text.runs {
            let piece = String(text[run.range].characters)
            let intent = run.inlinePresentationIntent ?? []
            // 斜体只靠倾斜，不再换斜体字体：英文本来就有斜体，叠在一起会歪两次。
            let font: UIFont = intent.contains(.code)
                ? .monospacedSystemFont(ofSize: size - 1, weight: .regular)
                : .systemFont(ofSize: size, weight: intent.contains(.stronglyEmphasized) ? .semibold : .regular)
            var attrs: [NSAttributedString.Key: Any] = [.font: font, .foregroundColor: color, .paragraphStyle: style]
            if intent.contains(.emphasized) {
                attrs[.obliqueness] = 0.2
                attrs[.foregroundColor] = aside
            }
            if run.link != nil {
                attrs[.underlineStyle] = NSUnderlineStyle.single.rawValue
            }
            out.append(NSAttributedString(string: piece, attributes: attrs))
        }
        return out
    }
}

/// 渐进模糊：一边是磨砂，往另一边慢慢淡到全透明（iOS 那种顶栏、底栏的感觉）。
/// fadeTo 是「最糊」的那一边。
struct FadingBlur: View {
    let fadeTo: VerticalEdge

    var body: some View {
        Rectangle()
            .fill(.ultraThinMaterial)
            .mask(
                LinearGradient(stops: [
                    .init(color: .black, location: 0),
                    .init(color: .black.opacity(0.85), location: 0.45),
                    .init(color: .clear, location: 1),
                ], startPoint: fadeTo == .top ? .top : .bottom, endPoint: fadeTo == .top ? .bottom : .top)
            )
            .allowsHitTesting(false)
    }
}

/// 气泡出场：从下面一点点浮上来、由淡到实、微微放大，像一句一句说出来的。
/// 只有刚到的消息才演（delay 不是 nil），翻历史、切聊天时的气泡直接就在。
struct BubbleEntrance: ViewModifier {
    let delay: Double?
    let isMe: Bool
    @State private var shown: Bool
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    init(delay: Double?, isMe: Bool) {
        self.delay = delay
        self.isMe = isMe
        _shown = State(initialValue: delay == nil)
    }

    func body(content: Content) -> some View {
        content
            .opacity(shown ? 1 : 0)
            .offset(y: shown || reduceMotion ? 0 : 12)
            .scaleEffect(shown || reduceMotion ? 1 : 0.94, anchor: isMe ? .bottomTrailing : .bottomLeading)
            .onAppear {
                guard !shown, let delay else { return }
                withAnimation(.spring(duration: 0.4, bounce: 0).delay(delay)) { shown = true }
            }
    }

    static func insertion(isMe: Bool) -> AnyTransition {
        .asymmetric(insertion: .opacity
                        .combined(with: .offset(y: 12))
                        .combined(with: .scale(scale: 0.94, anchor: isMe ? .bottomTrailing : .bottomLeading)),
                    removal: .identity)
    }
}

/// 隔一段时间最多放行一次。引用类型：改它不会让视图重画。
final class Throttle {
    private let interval: TimeInterval
    private var last = Date.distantPast

    init(interval: TimeInterval) { self.interval = interval }

    func ready() -> Bool {
        let now = Date()
        guard now.timeIntervalSince(last) >= interval else { return false }
        last = now
        return true
    }
}

extension View {
    /// 滚动区域大小变了（键盘升起收起）时贴着底。关着时交还给系统默认（位置不动）。
    /// iOS 18 才有，旧系统维持原样。
    @ViewBuilder
    func stickToBottomOnResize(_ on: Bool) -> some View {
        if #available(iOS 18.0, *) {
            defaultScrollAnchor(on ? .bottom : nil, for: .sizeChanges)
        } else {
            self
        }
    }
}
