import SwiftUI
import UIKit

// 聊天记录的列表：UIKit 的 UICollectionView，每一行里面还是 SwiftUI 画的气泡。
//
// 为什么不用 SwiftUI 的 ScrollView：它只让我们在内容变了「之后」再叫它滚，
// 中间隔着懒加载列表在估气泡多高，于是会闪、会整屏空掉、会跟系统抢，严重时排版停不下来把 app 拖死。
// 这里在列表排版的那一刻（画到屏幕之前）直接把位置定下来，同一帧完成：
// - 键盘升起、收起：底边距跟着变，位置按键盘变了多少一起挪，跟着同一个动画走（RikkaHub 的做法）。
// - 她发了一句：把那句顶到屏幕上面，他的回复在下面往下长，画面不动（Claude app 的做法）。
//   下面不够一屏就补空白，回复变长空白同步变短，总高度不变，所以不会动。
// - 没有顶着的那句、人又在最底下：内容长高就当场钉回底（Kelivo 的做法）。

/// 每一行都要用的、聊天页自己的状态（多选、哪条亮着按钮、气泡最宽多少）。
@MainActor
final class ChatRowUI: ObservableObject {
    /// 多选：nil 是没在选；一个集合就是正在选、已经勾了哪些。
    @Published var selection: Set<String>?
    /// 点了哪条消息，它下面那排按钮就亮出来；一次只开一条。
    @Published var actionsFor: String?
    /// 网页上气泡最宽占这一行的 85%。
    @Published var bubbleMaxWidth: CGFloat = 300
    /// 在最上面往下拉得够多了：松手就拿更早的一页。
    @Published var pullReady = false

    var onEdit: (Message) -> Void = { _ in }
    var onDelete: (Message) -> Void = { _ in }
    var onVersions: (Message) -> Void = { _ in }
    var onLoadOlder: () -> Void = {}
    /// 点了头像：me 或者助手的 id。
    var onAvatar: (String) -> Void = { _ in }

    func toggleSelected(_ id: String) {
        guard var set = selection else { return }
        if set.contains(id) { set.remove(id) } else { set.insert(id) }
        selection = set
    }
}

// MARK: - 每一行

/// 一条消息：当天第一条上面带日期，排着队还没露的先不占位置。
struct ChatMessageRow: View {
    @EnvironmentObject private var store: ChatStore
    @EnvironmentObject private var ui: ChatRowUI
    @AppStorage("showAvatars") private var showAvatars = true
    let id: String

    var body: some View {
        if let index = store.messages.firstIndex(where: { $0.id == id }) {
            row(store.messages[index], index: index)
        }
    }

    private func row(_ message: Message, index: Int) -> some View {
        let newDay = index == 0 || !Calendar.current.isDate(message.at, inSameDayAs: store.messages[index - 1].at)
        // 同一个人连着说：气泡之间 6；换人说话：空 22，一眼分得出谁是谁。
        let sameSpeaker = index > 0 && store.messages[index - 1].kind == message.kind
        let selection = ui.selection
        return VStack(alignment: .leading, spacing: 0) {
            if newDay {
                DaySeparator(date: message.at).padding(.vertical, 8)
            }
            if store.shown[message.id] != 0 {
                HStack(alignment: .center, spacing: 10) {
                    // 多选模式：每条前面一个小圆圈，点消息就是勾选。
                    if let selection, message.kind != .system, !message.isLocal {
                        Image(systemName: selection.contains(message.id) ? "checkmark.circle.fill" : "circle")
                            .font(.system(size: 20))
                            .foregroundStyle(selection.contains(message.id) ? Theme.accent : Theme.dim)
                            .onTapGesture { ui.toggleSelected(message.id) }
                            .transition(.move(edge: .leading).combined(with: .opacity))
                    }
                    MessageRow(message: message,
                               actionsOpen: selection == nil && ui.actionsFor == message.id,
                               onToggleActions: {
                                   if ui.selection != nil {
                                       ui.toggleSelected(message.id)
                                   } else {
                                       withAnimation(.easeOut(duration: 0.18)) {
                                           ui.actionsFor = ui.actionsFor == message.id ? nil : message.id
                                       }
                                   }
                               },
                               onEdit: { ui.onEdit($0) },
                               onDelete: { ui.onDelete($0) },
                               onVersions: { ui.onVersions($0) },
                               onSelect: {
                                   withAnimation(.easeOut(duration: 0.2)) {
                                       ui.actionsFor = nil
                                       ui.selection = [message.id]
                                   }
                               },
                               // 换人说话（或者新的一天）的第一条，上面带头像。
                               showAvatar: showAvatars && (!sameSpeaker || newDay),
                               onAvatar: { ui.onAvatar($0) })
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
        .padding(.horizontal, 18)
    }
}

/// 最上面那一行：提示往下拉；点它也能拿（拉不动的时候兜底）。
struct ChatOlderRow: View {
    @EnvironmentObject private var store: ChatStore
    @EnvironmentObject private var ui: ChatRowUI

    var body: some View {
        Button {
            ui.onLoadOlder()
        } label: {
            HStack(spacing: 6) {
                if store.loadingOlder { ProgressView().controlSize(.small) }
                Text(store.loadingOlder ? "正在拿更早的消息…"
                     : ui.pullReady ? "松手加载更早的消息" : "往下拉，加载更早的消息")
            }
            .font(.footnote)
            .foregroundStyle(Theme.dim)
            .frame(maxWidth: .infinity)
            .padding(.vertical, 6)
        }
        .buttonStyle(.plain)
        .disabled(store.loadingOlder)
        .padding(.horizontal, 18)
    }
}

/// 在看一段旧消息时最下面那一行：接着往下拿。
struct ChatNewerRow: View {
    @EnvironmentObject private var store: ChatStore

    var body: some View {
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
        .padding(.horizontal, 18)
    }
}

/// 列表的最后一行：思考过程、正在打的那段、三个点。
struct ChatTailRow: View {
    @EnvironmentObject private var store: ChatStore
    @EnvironmentObject private var ui: ChatRowUI
    @AppStorage("showAvatars") private var showAvatars = true

    /// 他正在回、上一条露出来的是她的：回复还没落地，头像先在这儿，不然等落地了才冒出来。
    private var showsAvatar: Bool {
        guard showAvatars else { return false }
        let active = store.isReplying || store.revealing || !store.streamingThinking.isEmpty || !store.streamVisible.isEmpty
        guard active else { return false }
        let lastShown = store.messages.last { store.shown[$0.id] != 0 && $0.kind != .system }
        return lastShown?.kind != .gu
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Color.clear.frame(height: 16)
            if showsAvatar {
                let id = store.assistant?.id ?? "cloudy"
                ChatAvatar(who: id, name: store.assistant?.name ?? "Cloudy") { ui.onAvatar(id) }
                    .padding(.top, 6)
                    .padding(.bottom, 6)
            }
            if !store.streamingThinking.isEmpty {
                ThinkingView(text: store.streamingThinking, live: store.streamingText.isEmpty)
                    .padding(.bottom, 6)
            }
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
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.horizontal, 18)
    }
}

/// 每一格的根：补上外面那层聊天页给的环境，量出自己真正要多高，报给格子。
private struct ChatCellRoot<Content: View>: View {
    @EnvironmentObject private var store: ChatStore
    @EnvironmentObject private var ui: ChatRowUI
    let content: Content
    let onHeight: (CGFloat) -> Void

    var body: some View {
        content
            .environment(\.bubbleMaxWidth, ui.bubbleMaxWidth)
            .environment(\.assistantID, store.assistant?.id ?? "cloudy")
            // 按自己的内容长高，不被格子眼下的高度压扁：长高了才量得出来、格子才跟着长。
            .fixedSize(horizontal: false, vertical: true)
            .background {
                GeometryReader { geo in
                    Color.clear
                        .onAppear { onHeight(geo.size.height) }
                        .onChange(of: geo.size.height) { _, height in onHeight(height) }
                }
            }
    }
}

// MARK: - 接到 SwiftUI

struct ChatList: UIViewControllerRepresentable {
    let store: ChatStore
    let ui: ChatRowUI
    /// 上面被顶栏挡住多少、下面被输入框（和键盘）挡住多少。
    var topInset: CGFloat
    var bottomInset: CGFloat
    /// 她每按一次发送加一：接下来出现的她那条要顶到上面。
    var sendTick: Int
    /// 点了回到底部的箭头。
    var bottomTick: Int
    var drawerOpen: Bool
    var onAtBottom: (Bool) -> Void
    var onDragging: () -> Void
    var onTap: () -> Void
    /// 往右拉侧栏：拉出来多少；nil 是松手或者不算。
    var onDrawerPull: (CGFloat?) -> Void
    /// 松手：横着走了多少、竖着走了多少、照速度估计会甩到多远。
    var onDrawerEnd: (CGFloat, CGFloat, CGFloat) -> Void

    func makeUIViewController(context: Context) -> ChatListController {
        ChatListController(store: store, ui: ui)
    }

    func updateUIViewController(_ controller: ChatListController, context: Context) {
        controller.onAtBottom = onAtBottom
        controller.onDragging = onDragging
        controller.onTap = onTap
        controller.onDrawerPull = onDrawerPull
        controller.onDrawerEnd = onDrawerEnd
        controller.drawerOpen = drawerOpen
        let animate: (@escaping () -> Void) -> Void
        if #available(iOS 18.0, *), context.transaction.animation != nil {
            // 跟输入框用同一个动画（键盘升起收起时 SwiftUI 带过来的那个）。
            animate = { changes in context.animate(changes: changes) }
        } else {
            animate = { changes in controller.animateLikeKeyboard(changes) }
        }
        controller.update(top: topInset, bottom: bottomInset, sendTick: sendTick, bottomTick: bottomTick, animate: animate)
    }
}

// MARK: - 列表本体

final class ChatCollectionView: UICollectionView {
    var beforeLayout: (() -> Void)?
    var afterLayout: (() -> Void)?

    override func layoutSubviews() {
        beforeLayout?()
        super.layoutSubviews()
        afterLayout?()
    }
}

/// 一行一行往下摆的列表排版。系统那套（compositional）每行先按同一个估计高度摆，翻到了才量真高度，
/// 量出来跟估计差得多，屏幕上的内容就跟着跳；它自己补不补位置也说不准，我们再补就补成两次。
/// 这里每行的高度自己记着（量过的用量过的），屏幕上面整行看不见的那些量出新高度时，
/// 同时把位置挪回同样多，看着的那条纹丝不动。
final class ChatStackLayout: UICollectionViewLayout {
    private let heights: ChatHeightCache
    var itemKey: (IndexPath) -> String? = { _ in nil }
    private let topPadding: CGFloat = 14
    private let estimate: CGFloat = 90
    private var items: [UICollectionViewLayoutAttributes] = []
    private var contentHeight: CGFloat = 0

    init(heights: ChatHeightCache) {
        self.heights = heights
        super.init()
    }

    required init?(coder: NSCoder) { fatalError("init(coder:) has not been implemented") }

    override func prepare() {
        super.prepare()
        guard let list = collectionView else { return }
        let width = list.bounds.width
        let count = list.numberOfSections > 0 ? list.numberOfItems(inSection: 0) : 0
        var y = topPadding
        var built: [UICollectionViewLayoutAttributes] = []
        built.reserveCapacity(count)
        for index in 0..<count {
            let indexPath = IndexPath(item: index, section: 0)
            let height = itemKey(indexPath).flatMap { heights.height($0, width: width) } ?? estimate
            let attributes = UICollectionViewLayoutAttributes(forCellWith: indexPath)
            attributes.frame = CGRect(x: 0, y: y, width: width, height: height)
            built.append(attributes)
            y += height
        }
        items = built
        contentHeight = y
    }

    override var collectionViewContentSize: CGSize {
        CGSize(width: collectionView?.bounds.width ?? 0, height: contentHeight)
    }

    override func layoutAttributesForElements(in rect: CGRect) -> [UICollectionViewLayoutAttributes]? {
        // 二分找到第一行露进来的，往下拿到出了范围为止。
        var low = 0, high = items.count
        while low < high {
            let mid = (low + high) / 2
            if items[mid].frame.maxY <= rect.minY { low = mid + 1 } else { high = mid }
        }
        var found: [UICollectionViewLayoutAttributes] = []
        var index = low
        while index < items.count, items[index].frame.minY < rect.maxY {
            found.append(items[index])
            index += 1
        }
        return found
    }

    override func layoutAttributesForItem(at indexPath: IndexPath) -> UICollectionViewLayoutAttributes? {
        guard indexPath.section == 0, indexPath.item < items.count else { return nil }
        return items[indexPath.item]
    }

    override func shouldInvalidateLayout(forBoundsChange newBounds: CGRect) -> Bool {
        abs(newBounds.width - (collectionView?.bounds.width ?? 0)) > 0.5
    }

    override func shouldInvalidateLayout(forPreferredLayoutAttributes preferred: UICollectionViewLayoutAttributes,
                                         withOriginalAttributes original: UICollectionViewLayoutAttributes) -> Bool {
        abs(preferred.size.height - original.size.height) > 0.5
    }

    override func invalidationContext(forPreferredLayoutAttributes preferred: UICollectionViewLayoutAttributes,
                                      withOriginalAttributes original: UICollectionViewLayoutAttributes) -> UICollectionViewLayoutInvalidationContext {
        let context = super.invalidationContext(forPreferredLayoutAttributes: preferred, withOriginalAttributes: original)
        guard let list = collectionView, let key = itemKey(original.indexPath) else { return context }
        let delta = preferred.size.height - original.size.height
        heights.set(key, width: list.bounds.width, height: preferred.size.height)
        context.contentSizeAdjustment = CGSize(width: 0, height: delta)
        // 整行都在看得见的范围上面（含伸出去被裁掉的那截）：它变高多少，位置就往下挪多少。
        let visibleTop = list.contentOffset.y + list.contentInset.top
        if original.frame.maxY <= visibleTop + 0.5 {
            context.contentOffsetAdjustment = CGPoint(x: 0, y: delta)
        }
        return context
    }
}

/// 量过的行高：按「哪一行、多宽」记着。翻回来的行不用再让 SwiftUI 重新量一遍，
/// 估计高度也不会跟真高度差一截、翻着翻着内容总高变来变去（Telegram、Signal 都这么做）。
final class ChatHeightCache {
    private var heights: [String: (width: CGFloat, height: CGFloat)] = [:]

    func height(_ key: String, width: CGFloat) -> CGFloat? {
        guard let entry = heights[key], abs(entry.width - width) < 0.5 else { return nil }
        return entry.height
    }

    func set(_ key: String, width: CGFloat, height: CGFloat) {
        heights[key] = (width, height)
    }
}

final class ChatHostCell: UICollectionViewCell {
    private var host: UIHostingController<AnyView>?
    private var contentHeight: CGFloat?
    /// 这一格现在摆的是哪一行。
    var key = ""
    weak var heights: ChatHeightCache?

    func show(_ view: AnyView, in parent: UIViewController) {
        if let host {
            host.rootView = view
            return
        }
        let host = UIHostingController(rootView: view)
        host.view.backgroundColor = .clear
        host.view.isOpaque = false
        host.safeAreaRegions = []
        parent.addChild(host)
        contentView.addSubview(host.view)
        host.didMove(toParent: parent)
        self.host = host
        clipsToBounds = false
        contentView.clipsToBounds = false
        setNeedsLayout()
    }

    /// SwiftUI 量出的真高度变了：格子跟着变。
    func contentHeightChanged(_ height: CGFloat) {
        guard abs((contentHeight ?? -1) - height) > 0.5 else { return }
        contentHeight = height
        setNeedsLayout()
        let width = bounds.width
        let rounded = max(1, ceil(height))
        // 跟记着的一样（刚摆上、量出来和上次一样）就不用让列表重新排。
        if width > 0, heights?.height(key, width: width) == rounded { return }
        if width > 0 { heights?.set(key, width: width, height: rounded) }
        invalidateIntrinsicContentSize()
    }

    override func prepareForReuse() {
        super.prepareForReuse()
        contentHeight = nil
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        // 顶着格子的上边摆，高度给足内容要的：格子还没跟着长高的那一下，多出来的往下溢，不会居中跳一下。
        host?.view.frame = CGRect(x: 0, y: 0, width: bounds.width, height: max(bounds.height, contentHeight ?? 0))
    }

    override func preferredLayoutAttributesFitting(_ attributes: UICollectionViewLayoutAttributes) -> UICollectionViewLayoutAttributes {
        guard let host else { return super.preferredLayoutAttributesFitting(attributes) }
        let fitted = attributes.copy() as! UICollectionViewLayoutAttributes
        let width = attributes.size.width
        if let known = heights?.height(key, width: width) {
            fitted.size.height = known
            return fitted
        }
        let size = host.sizeThatFits(in: CGSize(width: attributes.size.width, height: .greatestFiniteMagnitude))
        let height = size.height.isFinite ? size.height : (contentHeight ?? attributes.size.height)
        fitted.size.height = max(1, ceil(height))
        heights?.set(key, width: width, height: fitted.size.height)
        return fitted
    }
}

@MainActor
final class ChatListController: UIViewController, UICollectionViewDelegate, UIGestureRecognizerDelegate {
    private let store: ChatStore
    private let ui: ChatRowUI
    private var collectionView: ChatCollectionView!
    private var dataSource: UICollectionViewDiffableDataSource<Int, String>!
    private var itemIDs: [String] = []
    private let heightCache = ChatHeightCache()
    /// 列表顶上的渐隐：滑进顶栏的字慢慢淡掉，不透出来跟标题叠在一起。
    private let topFade = CAGradientLayer()

    var onAtBottom: (Bool) -> Void = { _ in }
    var onDragging: () -> Void = {}
    var onTap: () -> Void = {}
    var onDrawerPull: (CGFloat?) -> Void = { _ in }
    var onDrawerEnd: (CGFloat, CGFloat, CGFloat) -> Void = { _, _, _ in }
    var drawerOpen = false

    /// 被顶栏挡住的高度、被输入框（和键盘）挡住的高度。都已经加上了伸出去的那截（overscan），
    /// 是在列表自己的坐标里量的。
    private var topInset: CGFloat = 0
    private var baseBottom: CGFloat = 0
    private var insetsReady = false
    /// 顶到上面的那句（她刚发的）。nil 就是没有。
    private var anchorID: String?
    /// 还按着它顶在上面：她自己一翻就松开。
    private var pinned = false
    private var anchorScrollPending = false
    /// 正在动画滚过去（顶上去、回到底部）：这段时间排版时别插手。手指一碰就作废。
    private var animatingUntil: Date?
    /// 按了发送、还在等她那条出现：记下按之前最后一条她的消息。
    private var waitingAnchor = false
    private var lastMeBeforeSend: String?
    /// 刚打开、整页换过：这一小会儿一直钉在底，等气泡高度都量准。
    private var openingUntil: Date?
    /// 往上拿更早的一页：把原来那条留在屏幕上原来的位置。
    private var preserve: (id: String, y: CGFloat, until: Date)?
    /// 搜索里点开的那条：摆在正中，等高度量准。
    private var centerTarget: (id: String, until: Date)?
    /// 最近一次看到时在不在最底下。
    private var wasAtBottom = true
    private var stickThisLayout = false
    private var revealed = false
    private var openedAt = Date()
    private var lastOpeningHeight: CGFloat = -1
    private var reportedAtBottom = true
    private var inAfterLayout = false
    private var lastSendTick: Int?
    private var lastBottomTick: Int?
    private var lastPageSwap: Int?
    private var lastJump: String?
    private var lastDragNote = Date.distantPast
    /// 键盘上一次动的时长和曲线：iOS 17 上照着它一起动。
    private var keyboardAnimation: (duration: Double, curve: UInt, at: Date)?

    /// 顶着的那句比这高的话，只露出底下这么一截，屏幕留给回复。
    private let anchorPeek: CGFloat = 120
    /// 列表上下各比屏幕多伸出去这么一截（伸出去的部分被裁掉看不见）。系统只给摆在列表范围里的行
    /// 生成格子，伸出去之后，翻到之前大半屏的气泡已经在屏幕外排好、量好高度，翻过来就不会看见它们现排。
    /// 位置的算法不受影响：上下边距各加同样多，可见的那一段跟原来一模一样。
    private let overscan: CGFloat = 640

    init(store: ChatStore, ui: ChatRowUI) {
        self.store = store
        self.ui = ui
        super.init(nibName: nil, bundle: nil)
    }

    required init?(coder: NSCoder) { fatalError("init(coder:) has not been implemented") }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .clear

        let layout = ChatStackLayout(heights: heightCache)
        layout.itemKey = { [weak self] indexPath in self?.dataSource?.itemIdentifier(for: indexPath) }

        view.clipsToBounds = true
        let list = ChatCollectionView(frame: view.bounds.insetBy(dx: 0, dy: -overscan), collectionViewLayout: layout)
        list.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        list.backgroundColor = .clear
        list.contentInsetAdjustmentBehavior = .never
        list.alwaysBounceVertical = true
        // 原生 app 最舒服的一点：往下一拖，键盘跟着手指收回去。
        list.keyboardDismissMode = .interactive
        list.selfSizingInvalidation = .enabled
        list.delegate = self
        list.beforeLayout = { [weak self] in self?.beforeLayout() }
        list.afterLayout = { [weak self] in self?.afterLayout() }
        // 刚打开先藏着，等这一屏的气泡量好、钉到底了再淡进来，不然会看见它们一个个排进来。
        list.alpha = 0
        view.addSubview(list)
        collectionView = list
        topFade.colors = [UIColor.clear.cgColor, UIColor.black.cgColor, UIColor.black.cgColor]
        view.layer.mask = topFade

        let registration = UICollectionView.CellRegistration<ChatHostCell, String> { [weak self] cell, _, item in
            guard let self else { return }
            cell.key = item
            cell.heights = self.heightCache
            cell.show(self.content(for: item, cell: cell), in: self)
        }
        dataSource = UICollectionViewDiffableDataSource(collectionView: list) { view, indexPath, item in
            view.dequeueConfiguredReusableCell(using: registration, for: indexPath, item: item)
        }

        // 点一下聊天记录的空白处，键盘收起来（跟系统信息 app 一样）。
        let tap = UITapGestureRecognizer(target: self, action: #selector(tapped))
        tap.cancelsTouchesInView = false
        tap.delegate = self
        list.addGestureRecognizer(tap)
        // 在聊天记录上任何地方往右拉，侧边栏就跟着手指出来；上下走的才是翻聊天记录。
        let pull = UIPanGestureRecognizer(target: self, action: #selector(pulled(_:)))
        pull.delegate = self
        list.addGestureRecognizer(pull)
        list.panGestureRecognizer.require(toFail: pull)
        drawerPan = pull

        NotificationCenter.default.addObserver(self, selector: #selector(keyboardWillChange(_:)),
                                               name: UIResponder.keyboardWillChangeFrameNotification, object: nil)

        ui.onLoadOlder = { [weak self] in self?.loadOlder() }
        openingUntil = Date().addingTimeInterval(1)
        openedAt = Date()
        lastPageSwap = store.pageSwapTick
        // 万一一直没量稳，也别让她对着空白：最多藏这么久。
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.4) { [weak self] in self?.reveal() }
    }

    private func reveal() {
        guard !revealed else { return }
        revealed = true
        UIView.animate(withDuration: 0.18, delay: 0, options: [.allowUserInteraction, .beginFromCurrentState]) {
            self.collectionView.alpha = 1
        }
    }

    private var drawerPan: UIPanGestureRecognizer?

    override func viewDidLayoutSubviews() {
        super.viewDidLayoutSubviews()
        layoutTopFade()
    }

    /// 顶栏那一段全透明，到顶栏下沿前 28 点开始渐渐显出来，到下沿正好全显（顶在上面的那句不受影响）。
    private func layoutTopFade() {
        let height = max(view.bounds.height, 1)
        let header = topInset - overscan
        let clearUntil = max(0, header - 28) / height
        let solidFrom = max(header, 1) / height
        CATransaction.begin()
        CATransaction.setDisableActions(true)
        topFade.frame = view.bounds
        topFade.locations = [NSNumber(value: Double(clearUntil)), NSNumber(value: Double(solidFrom)), 1]
        CATransaction.commit()
    }

    private func content(for item: String, cell: ChatHostCell) -> AnyView {
        let report: (CGFloat) -> Void = { [weak cell] height in cell?.contentHeightChanged(height) }
        let view: AnyView
        switch item {
        case "older": view = AnyView(ChatCellRoot(content: ChatOlderRow(), onHeight: report))
        case "newer": view = AnyView(ChatCellRoot(content: ChatNewerRow(), onHeight: report))
        case "tail": view = AnyView(ChatCellRoot(content: ChatTailRow(), onHeight: report))
        default: view = AnyView(ChatCellRoot(content: ChatMessageRow(id: String(item.dropFirst(2))), onHeight: report))
        }
        // 每一格按它是哪一行来认：格子复用给别的消息时，里面的小状态（弹窗开没开、出场动画）不会串过去。
        return AnyView(view.id(item).environmentObject(store).environmentObject(ui))
    }

    // MARK: 外面传进来的变化

    func update(top: CGFloat, bottom: CGFloat, sendTick: Int, bottomTick: Int,
                animate: (@escaping () -> Void) -> Void) {
        guard collectionView != nil else { return }
        if lastSendTick == nil { lastSendTick = sendTick }
        if lastBottomTick == nil { lastBottomTick = bottomTick }

        if store.pageSwapTick != lastPageSwap {
            lastPageSwap = store.pageSwapTick
            HangWatch.shared.note("list page swap")
            // 等着顶上去的那条不清：在看旧消息时发，会先整页换回最新，她那条接着才出现。
            anchorID = nil
            pinned = false
            preserve = nil
            centerTarget = nil
            wasAtBottom = true
            openingUntil = Date().addingTimeInterval(1)
        }
        if store.holdScroll {
            // 看旧消息时换的那一段：别拽到底。
            store.holdScroll = false
            wasAtBottom = false
            openingUntil = nil
        }
        if sendTick != lastSendTick {
            lastSendTick = sendTick
            waitingAnchor = true
            lastMeBeforeSend = store.messages.last(where: { $0.kind == .me })?.id
        }
        resolveAnchor()

        applyInsets(top: top, bottom: bottom, animate: animate)
        applySnapshot()

        if bottomTick != lastBottomTick {
            lastBottomTick = bottomTick
            scrollToBottom(animated: true)
        }
        if let target = store.jumpTarget, target != lastJump {
            lastJump = target
            jump(to: target)
        }
    }

    /// 她那条出现了就顶上去；本地那条换成服务器那条（id 变了）就跟着换。
    private func resolveAnchor() {
        let lastMe = store.messages.last(where: { $0.kind == .me })
        if waitingAnchor, let lastMe, lastMe.id != lastMeBeforeSend {
            waitingAnchor = false
            HangWatch.shared.note("list anchor sent message")
            anchorID = lastMe.id
            pinned = true
            anchorScrollPending = true
            openingUntil = nil
            preserve = nil
            centerTarget = nil
        } else if let id = anchorID, !store.messages.contains(where: { $0.id == id }) {
            if let lastMe, anchorWasLocal(id) {
                anchorID = lastMe.id
            } else {
                anchorID = nil
                pinned = false
            }
        }
    }

    private func anchorWasLocal(_ id: String) -> Bool { id.hasPrefix("local-") }

    private func applySnapshot() {
        var ids: [String] = []
        if store.hasMore { ids.append("older") }
        var seen = Set<String>()
        for message in store.messages where seen.insert(message.id).inserted {
            ids.append("m:" + message.id)
        }
        if store.hasNewer { ids.append("newer") }
        ids.append("tail")
        guard ids != itemIDs else { return }
        itemIDs = ids
        var snapshot = NSDiffableDataSourceSnapshot<Int, String>()
        snapshot.appendSections([0])
        snapshot.appendItems(ids)
        dataSource.apply(snapshot, animatingDifferences: false)
    }

    // MARK: 键盘、输入框

    private func applyInsets(top: CGFloat, bottom: CGFloat, animate: (@escaping () -> Void) -> Void) {
        let top = top + overscan
        let bottom = bottom + overscan
        if abs(top - topInset) > 0.5 || !insetsReady {
            topInset = top
            collectionView.contentInset.top = top
            collectionView.verticalScrollIndicatorInsets.top = top
            layoutTopFade()
        }
        if !insetsReady {
            insetsReady = true
            baseBottom = bottom
            updateFiller()
            return
        }
        let delta = bottom - baseBottom
        guard abs(delta) > 0.5 else { return }
        HangWatch.shared.note("list bottom inset \(Int(delta))")
        animate { [self] in
            // 先记下原来的位置：底边距一变小，系统自己就会把位置往回收一截（收到新的底），
            // 再在它收过的位置上加一次，就等于落了两次，消息掉到输入框底下去。
            let before = collectionView.contentOffset.y
            baseBottom = bottom
            updateFiller()
            // 键盘长高多少，内容就往上挪多少，像被输入框顶上去；收回去就跟着落下来。
            // 手指正按着在翻（往下拖着收键盘）就不动，位置归手指管。
            // 她那句顶在上面时收键盘不往下落，免得把它挤下去。
            if !collectionView.isTracking && !(pinned && delta < 0) {
                setOffset(before + delta)
            }
            collectionView.layoutIfNeeded()
        }
    }

    func animateLikeKeyboard(_ changes: @escaping () -> Void) {
        if let keyboard = keyboardAnimation, Date().timeIntervalSince(keyboard.at) < 0.3 {
            UIView.animate(withDuration: keyboard.duration, delay: 0,
                           options: [UIView.AnimationOptions(rawValue: keyboard.curve << 16), .beginFromCurrentState],
                           animations: changes)
        } else {
            changes()
        }
    }

    @objc private func keyboardWillChange(_ note: Notification) {
        let info = note.userInfo ?? [:]
        let duration = (info[UIResponder.keyboardAnimationDurationUserInfoKey] as? Double) ?? 0.25
        let curve = (info[UIResponder.keyboardAnimationCurveUserInfoKey] as? UInt) ?? 7
        keyboardAnimation = (duration, curve, Date())
    }

    /// 顶着的那句下面不够一屏时补的空白，算进底边距里。
    private func updateFiller() {
        var filler: CGFloat = 0
        if let id = anchorID, let frame = frame(of: id) {
            let visible = collectionView.bounds.height - topInset - baseBottom
            let into = max(0, frame.height - anchorPeek)
            let below = collectionView.contentSize.height - (frame.minY + into)
            filler = max(0, visible - below)
        }
        let want = baseBottom + filler
        if abs(collectionView.contentInset.bottom - want) > 0.5 {
            collectionView.contentInset.bottom = want
        }
        if abs(collectionView.verticalScrollIndicatorInsets.bottom - baseBottom) > 0.5 {
            collectionView.verticalScrollIndicatorInsets.bottom = baseBottom
        }
    }

    // MARK: 排版那一刻

    private func beforeLayout() {
        stickThisLayout = wasAtBottom
    }

    private func afterLayout() {
        guard !inAfterLayout, insetsReady else { return }
        inAfterLayout = true
        defer { inAfterLayout = false }
        updateFiller()
        let list = collectionView!
        let now = Date()
        if !revealed, openingUntil != nil {
            // 连着两次排出来总高一样，说明这一屏量稳了。
            if now.timeIntervalSince(openedAt) > 0.08, abs(list.contentSize.height - lastOpeningHeight) < 0.5 {
                DispatchQueue.main.async { [weak self] in self?.reveal() }
            }
            lastOpeningHeight = list.contentSize.height
        }
        guard !list.isTracking else { return }

        if let keep = preserve {
            if now < keep.until, let frame = frame(of: keep.id) {
                setOffset(frame.minY - keep.y, stopping: true)
                return
            }
            preserve = nil
        }
        if let until = animatingUntil {
            if now < until { return }
            animatingUntil = nil
        }
        if list.isDecelerating { return }
        if let center = centerTarget {
            if now < center.until, let frame = frame(of: center.id) {
                let visible = list.bounds.height - topInset - baseBottom
                setOffset(frame.midY - topInset - visible / 2)
                return
            }
            centerTarget = nil
        }
        if pinned, let id = anchorID, let frame = frame(of: id) {
            let target = frame.minY + max(0, frame.height - anchorPeek) - topInset
            if anchorScrollPending {
                anchorScrollPending = false
                let clamped = clamp(target)
                if abs(clamped - list.contentOffset.y) > 1 {
                    animatingUntil = now.addingTimeInterval(0.6)
                    list.setContentOffset(CGPoint(x: 0, y: clamped), animated: true)
                    return
                }
            }
            setOffset(target)
            return
        }
        if let until = openingUntil, now < until {
            setOffset(maxOffset)
            return
        }
        openingUntil = nil
        if stickThisLayout && !pinned {
            setOffset(maxOffset)
        }
    }

    // MARK: 位置

    private func frame(of id: String) -> CGRect? {
        guard let indexPath = dataSource.indexPath(for: "m:" + id) else { return nil }
        return collectionView.layoutAttributesForItem(at: indexPath)?.frame
    }

    private var minOffset: CGFloat { -collectionView.contentInset.top }

    private var maxOffset: CGFloat {
        max(minOffset, collectionView.contentSize.height + collectionView.contentInset.bottom - collectionView.bounds.height)
    }

    private func clamp(_ y: CGFloat) -> CGFloat { min(max(y, minOffset), maxOffset) }

    private func setOffset(_ y: CGFloat, stopping: Bool = false) {
        let target = clamp(y)
        guard abs(target - collectionView.contentOffset.y) > 0.5 else { return }
        if stopping {
            // 还在回弹：这一下同时把回弹停掉，不然它接着弹，刚摆好的位置又跑了。
            collectionView.setContentOffset(CGPoint(x: collectionView.contentOffset.x, y: target), animated: false)
        } else {
            collectionView.contentOffset.y = target
        }
    }

    private func scrollToBottom(animated: Bool) {
        HangWatch.shared.note("list scroll to bottom")
        pinned = false
        anchorScrollPending = false
        centerTarget = nil
        preserve = nil
        wasAtBottom = true
        let target = maxOffset
        if animated && abs(target - collectionView.contentOffset.y) > 1 {
            animatingUntil = Date().addingTimeInterval(0.6)
            collectionView.setContentOffset(CGPoint(x: 0, y: target), animated: true)
        } else {
            setOffset(target)
        }
    }

    private func jump(to id: String) {
        HangWatch.shared.note("list jump")
        DispatchQueue.main.async { [store] in store.jumpTarget = nil }
        guard let indexPath = dataSource.indexPath(for: "m:" + id) else { return }
        pinned = false
        anchorScrollPending = false
        openingUntil = nil
        preserve = nil
        wasAtBottom = false
        collectionView.scrollToItem(at: indexPath, at: .centeredVertically, animated: false)
        centerTarget = (id, Date().addingTimeInterval(0.5))
        collectionView.setNeedsLayout()
        Task { @MainActor [store] in
            try? await Task.sleep(for: .milliseconds(250))
            withAnimation(.easeOut(duration: 0.2)) { store.flashID = id }
            try? await Task.sleep(for: .milliseconds(900))
            withAnimation(.easeOut(duration: 0.6)) { store.flashID = nil }
        }
    }

    /// 拿更早的一页，插在上面，把屏幕上原来那条留在原位。
    func loadOlder() {
        guard store.hasMore, !store.loadingOlder else { return }
        HangWatch.shared.note("list load older")
        let firstVisible = collectionView.indexPathsForVisibleItems
            .sorted()
            .compactMap { dataSource.itemIdentifier(for: $0) }
            .first { $0.hasPrefix("m:") }
        if let item = firstVisible {
            let id = String(item.dropFirst(2))
            if let frame = frame(of: id) {
                preserve = (id, frame.minY - collectionView.contentOffset.y, .distantFuture)
            }
        }
        Task { @MainActor in
            await store.loadOlder()
            if let keep = preserve {
                preserve = (keep.id, keep.y, Date().addingTimeInterval(0.6))
            }
            collectionView.setNeedsLayout()
        }
    }

    // MARK: 手指

    func scrollViewWillBeginDragging(_ scrollView: UIScrollView) {
        // 她自己一翻：顶着的那句松开，刚打开的贴底、搜索跳过去的居中都让给手指。
        pinned = false
        anchorScrollPending = false
        animatingUntil = nil
        openingUntil = nil
        centerTarget = nil
        if preserve.map({ $0.until != .distantFuture }) ?? false { preserve = nil }
        onDragging()
    }

    func scrollViewDidScroll(_ scrollView: UIScrollView) {
        let atBottom = scrollView.contentOffset.y >= maxOffset - 12
        wasAtBottom = atBottom
        if atBottom != reportedAtBottom {
            reportedAtBottom = atBottom
            DispatchQueue.main.async { [weak self] in self?.onAtBottom(atBottom) }
        }
        if scrollView.isDragging {
            let now = Date()
            if now.timeIntervalSince(lastDragNote) > 0.3 {
                lastDragNote = now
                onDragging()
            }
            let pulled = -(scrollView.contentOffset.y - minOffset)
            let ready = store.hasMore && !store.loadingOlder && pulled > 70
            if ready != ui.pullReady { ui.pullReady = ready }
        }
    }

    func scrollViewDidEndDragging(_ scrollView: UIScrollView, willDecelerate decelerate: Bool) {
        if ui.pullReady {
            ui.pullReady = false
            loadOlder()
        }
    }

    func scrollViewDidEndScrollingAnimation(_ scrollView: UIScrollView) {
        animatingUntil = nil
        collectionView.setNeedsLayout()
    }

    @objc private func tapped() { onTap() }

    @objc private func pulled(_ pan: UIPanGestureRecognizer) {
        let move = pan.translation(in: collectionView)
        switch pan.state {
        case .began, .changed:
            onDrawerPull(max(0, move.x))
        case .ended:
            let speed = pan.velocity(in: collectionView)
            onDrawerEnd(move.x, move.y, move.x + speed.x * 0.25)
        default:
            onDrawerPull(nil)
        }
    }

    func gestureRecognizerShouldBegin(_ gesture: UIGestureRecognizer) -> Bool {
        guard gesture === drawerPan, let pan = gesture as? UIPanGestureRecognizer else { return true }
        let speed = pan.velocity(in: collectionView)
        return !drawerOpen && speed.x > 0 && speed.x > abs(speed.y) * 1.2
    }

    func gestureRecognizer(_ gesture: UIGestureRecognizer,
                           shouldRecognizeSimultaneouslyWith other: UIGestureRecognizer) -> Bool {
        // 列表自己的上下翻要等往右拉侧栏不算了才动，其余（气泡上的点按、长按）一起认。
        other !== collectionView.panGestureRecognizer
    }
}
