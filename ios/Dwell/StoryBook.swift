import CoreText
import SwiftUI
import UIKit

/// 写完的故事做成一本旧故事书：系统自带的卷页（跟「图书」app 一样，纸跟着手指弯），整屏都是纸。
/// 点左右两边或拖着翻；点中间叫出右上角的 ✕ 和右下角的菜单；朗读是一个能拖开的悬浮球。
///
/// 第一页：标题在最上，下面一行小花饰、版头、版头那段话、日期和纸条，正文从下半页开始，第一个字放进描金的方框。
/// 纸是米黄的旧纸（`ios/tools/paper_texture.py` 生成），四周两道金线、四角卷草，左边装订处一道阴影；夜里换深色纸。
///
/// 分页用 TextKit：整篇正文放进一份 NSTextStorage，一页一个 NSTextContainer，排满一页再开下一页；
/// 每页的 UITextView 就显示它那个 container，所以算出来的分页和画出来的字一模一样。
/// 正在读的那段染一层粉；读过这一页的最后一个字就自动翻到下一页。长按一段从那段读。

/// 第一页顶上那一块。
struct StoryBookHeader: Equatable {
    var image: UIImage?
    var imageDimmed = false
    var caption = ""
    var title = ""
    var subtitle = ""
    var slip = ""
}

struct StoryBookView: UIViewControllerRepresentable {
    let story: Story
    let header: StoryBookHeader
    /// 屏幕的安全区（刘海、底下的横条），书页的边框和字躲开它。
    let insets: UIEdgeInsets
    /// 正在读的段和这段读到几分之几；没在读是 -1。
    let readingPara: Int
    let readingFraction: Double
    let onLongPress: (Int) -> Void
    let onClose: () -> Void
    let onSettings: () -> Void

    func makeUIViewController(context: Context) -> StoryBookController {
        let controller = StoryBookController()
        update(controller)
        return controller
    }

    func updateUIViewController(_ controller: StoryBookController, context: Context) {
        update(controller)
        controller.setReading(para: readingPara, fraction: readingFraction)
    }

    private func update(_ controller: StoryBookController) {
        controller.onLongPress = onLongPress
        controller.onClose = onClose
        controller.onSettings = onSettings
        controller.configure(story: story, header: header, insets: insets)
    }
}

// MARK: - 纸、墨、金

enum BookStyle {
    static func ink(_ dark: Bool) -> UIColor { dark ? UIColor(hex6: 0xEADFCE) : UIColor(hex6: 0x4A3B33) }
    static func dim(_ dark: Bool) -> UIColor { dark ? UIColor(hex6: 0xBBA994) : UIColor(hex6: 0x8A7868) }
    static func meta(_ dark: Bool) -> UIColor { dark ? UIColor(hex6: 0xA8957F) : UIColor(hex6: 0x9A8670) }
    static func gold(_ dark: Bool) -> UIColor { dark ? UIColor(hex6: 0xC9A45A) : UIColor(hex6: 0xB08A3E) }
    static func capFill(_ dark: Bool) -> UIColor { dark ? UIColor(hex6: 0x5A3F49) : UIColor(hex6: 0xE9CFD6) }
    static func capRing(_ dark: Bool) -> UIColor { dark ? UIColor(hex6: 0x2C2521) : UIColor(hex6: 0xF3E8D7) }
    static func capLetter(_ dark: Bool) -> UIColor { dark ? UIColor(hex6: 0xD9B462) : UIColor(hex6: 0xA27B2F) }
    static func edge(_ dark: Bool) -> UIColor {
        dark ? UIColor.black.withAlphaComponent(0.32) : UIColor(red: 0.47, green: 0.31, blue: 0.16, alpha: 0.15)
    }
    static func highlight(_ dark: Bool) -> UIColor { UIColor(Theme.accent).withAlphaComponent(dark ? 0.28 : 0.26) }

    static func paper(_ dark: Bool) -> UIColor {
        if let image = UIImage(named: dark ? "PaperNight" : "PaperDay") { return UIColor(patternImage: image) }
        return dark ? UIColor(hex6: 0x2C2521) : UIColor(hex6: 0xF3E8D7)
    }

    // 字：英文标题 IM Fell，正文 EB Garamond；中文用宋体（系统里没装就先下载，下好之前用系统字）。
    static func title(_ zh: Bool) -> UIFont { zh ? Songti.font(27) : font("IM_FELL_English_Roman", 30) }
    static func body(_ zh: Bool) -> UIFont { zh ? Songti.font(17.5) : font("EBGaramond-Regular", 18.5) }
    static func caption(_ zh: Bool) -> UIFont { zh ? Songti.font(13.5) : font("EBGaramond-Italic", 14.5, italic: true) }
    static func meta(_ zh: Bool) -> UIFont { zh ? Songti.font(12.5) : font("IM_FELL_English_SC", 13.5) }
    static func capital(_ zh: Bool) -> UIFont { zh ? Songti.font(34) : font("IM_FELL_English_Roman", 46) }
    static let fleuron = font("EBGaramond-Regular", 16)
    static let pageNumber = font("IM_FELL_English_Roman", 13)

    private static func font(_ name: String, _ size: CGFloat, italic: Bool = false) -> UIFont {
        if let font = UIFont(name: name, size: size) { return font }
        let base = italic ? UIFont.italicSystemFont(ofSize: size) : UIFont.systemFont(ofSize: size)
        return base.fontDescriptor.withDesign(.serif).map { UIFont(descriptor: $0, size: size) } ?? base
    }
}

/// 宋体：iOS 自带，但要用的时候才从苹果那里下载一次。下好之前先用系统字，下好了通知书重新排一遍。
enum Songti {
    static let name = "STSongti-SC-Regular"
    static var ready: Bool { UIFont(name: name, size: 12) != nil }
    private static var requested = false

    static func font(_ size: CGFloat) -> UIFont { UIFont(name: name, size: size) ?? .systemFont(ofSize: size) }

    static func request(_ done: @escaping () -> Void) {
        guard !ready, !requested else { return }
        requested = true
        let descriptor = CTFontDescriptorCreateWithAttributes([kCTFontNameAttribute: name] as CFDictionary)
        CTFontDescriptorMatchFontDescriptorsWithProgressHandler([descriptor] as CFArray, nil) { state, _ in
            if state == .didFinish { DispatchQueue.main.async(execute: done) }
            return true
        }
    }
}

private extension UIColor {
    convenience init(hex6: UInt32) {
        self.init(red: CGFloat((hex6 >> 16) & 0xFF) / 255, green: CGFloat((hex6 >> 8) & 0xFF) / 255,
                  blue: CGFloat(hex6 & 0xFF) / 255, alpha: 1)
    }
}

// MARK: - 书

final class StoryBookController: UIViewController, UIPageViewControllerDataSource, UIPageViewControllerDelegate,
    UIGestureRecognizerDelegate {
    var onLongPress: ((Int) -> Void)?
    var onClose: (() -> Void)?
    var onSettings: (() -> Void)?

    private let pager = UIPageViewController(transitionStyle: .pageCurl, navigationOrientation: .horizontal)
    private var pages: [StoryPageController] = []
    private var current = 0

    private var story: Story?
    private var storyID = ""
    private var paragraphs: [String] = []
    private var language = "zh"
    private var header = StoryBookHeader()
    private var insets = UIEdgeInsets.zero
    private var laidOutSize = CGSize.zero
    private var laidOutDark = false
    private var needsLayout = true

    private let storage = NSTextStorage()
    private let layout = NSLayoutManager()
    /// 每个自然段在 storage 里的范围（UTF-16）。第一段的第一个字放进了方框，不在 storage 里。
    private var paraRanges: [NSRange] = []
    private var highlighted = -1
    private var readingPage = -1

    // 点中间叫出来的那些
    private let centerTap = UITapGestureRecognizer()
    private var chromeShown = false
    private let topBar = UIHostingController(rootView: BookTopBar(remaining: "", onClose: {}))
    private let menu = UIHostingController(rootView: AnyView(EmptyView()))
    private var menuToken = 0
    private var topBarTop: NSLayoutConstraint?
    private var menuBottom: NSLayoutConstraint?

    // 悬浮球
    private let ballModel = ReadingBallModel()
    private lazy var ball = UIHostingController(rootView: ReadingBall(model: ballModel))
    private var ballLeading: NSLayoutConstraint?
    private var ballTrailing: NSLayoutConstraint?
    private var ballY: NSLayoutConstraint?
    private var ballDragOffset = CGPoint.zero

    private var dark: Bool { traitCollection.userInterfaceStyle == .dark }
    private var pagerDelegates: [ObjectIdentifier: UIGestureRecognizerDelegate] = [:]
    /// 手指正翻着的时候不自动翻（两边同时翻卷页会出错）。
    private var turning = false

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = BookStyle.paper(dark)
        storage.addLayoutManager(layout)

        pager.dataSource = self
        pager.delegate = self
        pager.isDoubleSided = false
        addChild(pager)
        pager.view.frame = view.bounds
        pager.view.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        view.addSubview(pager.view)
        pager.didMove(toParent: self)
        // 点中间不翻页（留给叫出按钮），按钮出来的时候整个都不翻。
        // 卷页原来的手势代理（系统自己判断前后还有没有页）记下来，我们只在它前面多拦几种情况，其余都问它。
        for gesture in pager.gestureRecognizers {
            if let original = gesture.delegate { pagerDelegates[ObjectIdentifier(gesture)] = original }
            gesture.delegate = self
        }

        centerTap.addTarget(self, action: #selector(tapped(_:)))
        centerTap.cancelsTouchesInView = false
        centerTap.delegate = self
        view.addGestureRecognizer(centerTap)

        setUpChrome()
        setUpBall()

        registerForTraitChanges([UITraitUserInterfaceStyle.self]) { (controller: StoryBookController, _: UITraitCollection) in
            controller.view.backgroundColor = BookStyle.paper(controller.dark)
            controller.needsLayout = true
            controller.view.setNeedsLayout()
        }
    }

    override func viewDidLayoutSubviews() {
        super.viewDidLayoutSubviews()
        if view.bounds.size != laidOutSize || dark != laidOutDark { needsLayout = true }
        if needsLayout { paginate() }
    }

    func configure(story: Story, header: StoryBookHeader, insets: UIEdgeInsets) {
        self.story = story
        ballModel.story = story
        let paragraphs = story.paragraphs
        if story.id != storyID || paragraphs != self.paragraphs || story.language != language {
            storyID = story.id
            self.paragraphs = paragraphs
            language = story.language
            current = 0
            readingPage = -1
            highlighted = -1
            needsLayout = true
            if language == "zh" && !Songti.ready {
                Songti.request { [weak self] in
                    self?.needsLayout = true
                    self?.view.setNeedsLayout()
                }
            }
        }
        if header != self.header || insets != self.insets {
            self.header = header
            self.insets = insets
            topBarTop?.constant = insets.top
            menuBottom?.constant = -(max(insets.bottom, 12) + 6)
            needsLayout = true
        }
        if needsLayout && isViewLoaded { view.setNeedsLayout() }
    }

    // MARK: 分页

    private func paginate() {
        let size = view.bounds.size
        guard size.width > 0, size.height > 0 else { return }
        needsLayout = false
        laidOutSize = size
        laidOutDark = dark
        let zh = language == "zh"
        // 重排前记住这一页的第一个字，排完翻回有这个字的那页。
        let anchor = pages.indices.contains(current) ? pages[current].firstCharacter : 0

        let capital = build()
        while !layout.textContainers.isEmpty { layout.removeTextContainer(at: 0) }

        let geometry = PageGeometry(size: size, insets: insets)
        let width = geometry.text.width
        let headerView = StoryPageController.makeHeader(header, width: width, zh: zh, dark: dark)
        let headerHeight = (headerView.subviews.first ?? headerView).systemLayoutSizeFitting(
            CGSize(width: width, height: UIView.layoutFittingCompressedSize.height),
            withHorizontalFittingPriority: .required, verticalFittingPriority: .fittingSizeLevel).height
        // 正文接在版头那一块下面，至少从半页开始；剩下不到三行就整页留给标题和版头。
        let headerSpace = max(headerHeight + 18, geometry.text.height * 0.45)
        let lineHeight = BookStyle.body(zh).lineHeight + (zh ? 9 : 6)
        var firstHeight = geometry.text.height - headerSpace
        if firstHeight < lineHeight * 3 { firstHeight = 0 }

        let capSize: CGFloat = zh ? 52 : 56
        var made: [StoryPageController] = []
        var glyphEnd = 0
        var capPage = -1
        let total = layout.numberOfGlyphs
        repeat {
            let index = made.count
            let height = index == 0 ? firstHeight : geometry.text.height
            let container = NSTextContainer(size: CGSize(width: width, height: max(height, 1)))
            container.lineFragmentPadding = 0
            // 方框放在第一个有字的那页左上角，字绕着它排。
            if capital != nil && capPage < 0 && height > 0 {
                capPage = index
                container.exclusionPaths = [UIBezierPath(rect: CGRect(x: 0, y: 0, width: capSize + 9, height: capSize + 3))]
            }
            layout.addTextContainer(container)
            let range = layout.glyphRange(for: container)
            if range.length == 0 && index > 0 {
                layout.removeTextContainer(at: layout.textContainers.count - 1)
                break
            }
            glyphEnd = NSMaxRange(range)
            let page = StoryPageController(
                index: index, container: container, layout: layout, geometry: geometry, dark: dark,
                header: index == 0 ? headerView : nil, headerSpace: index == 0 ? (firstHeight > 0 ? headerSpace : geometry.text.height) : 0,
                capital: index == capPage ? capital : nil, capSize: capSize, zh: zh)
            page.firstCharacter = range.length > 0 ? layout.characterIndexForGlyph(at: range.location) : 0
            page.onLongPress = { [weak self] index in self?.pressed(at: index) }
            made.append(page)
        } while glyphEnd < total && made.count < 400
        made.forEach { $0.count = made.count }
        pages = made

        // 第一页可能整页都是标题和版头（没有字），一开始就停在它上面。
        current = anchor == 0 ? 0 : page(containing: anchor)
        readingPage = -1
        let shown = highlighted
        highlighted = -1
        paint(shown)
        pager.setViewControllers([pages[current]], direction: .forward, animated: false)
        updateChrome()
    }

    /// 把正文排进 storage；第一个字拿出来放方框，返回它（没有能放的就是 nil）。
    private func build() -> String? {
        let zh = language == "zh"
        let style = NSMutableParagraphStyle()
        style.lineSpacing = zh ? 9 : 6
        style.paragraphSpacing = zh ? 10 : 9
        style.alignment = .justified
        style.hyphenationFactor = zh ? 0 : 0.7
        let attributes: [NSAttributedString.Key: Any] = [
            .font: BookStyle.body(zh), .paragraphStyle: style, .foregroundColor: BookStyle.ink(dark),
        ]
        var capital: String?
        var texts = paragraphs
        if let first = texts.first?.first, first.isLetter || first.isNumber {
            capital = String(first)
            texts[0].removeFirst()
        }
        let text = NSMutableAttributedString()
        paraRanges = []
        for (i, paragraph) in texts.enumerated() {
            let start = text.length
            text.append(NSAttributedString(string: paragraph, attributes: attributes))
            paraRanges.append(NSRange(location: start, length: text.length - start))
            if i < texts.count - 1 { text.append(NSAttributedString(string: "\n", attributes: attributes)) }
        }
        // 故事完了，一朵小花。
        let end = NSMutableParagraphStyle()
        end.alignment = .center
        end.paragraphSpacingBefore = 6
        text.append(NSAttributedString(string: "\n❦", attributes: [
            .font: BookStyle.fleuron.withSize(22), .paragraphStyle: end, .foregroundColor: BookStyle.gold(dark),
        ]))
        storage.setAttributedString(text)
        return capital
    }

    private func page(containing character: Int) -> Int {
        guard storage.length > 0, let last = pages.indices.last else { return 0 }
        let glyph = layout.glyphIndexForCharacter(at: min(max(0, character), storage.length - 1))
        guard let container = layout.textContainer(forGlyphAt: glyph, effectiveRange: nil) else { return last }
        return pages.firstIndex { $0.container === container } ?? 0
    }

    // MARK: 读到哪

    func setReading(para: Int, fraction: Double) {
        guard isViewLoaded, !pages.isEmpty else { return }
        if para != highlighted { paint(para) }
        guard paraRanges.indices.contains(para) else { readingPage = -1; return }
        let range = paraRanges[para]
        let character = range.location + min(max(range.length - 1, 0), max(0, Int(Double(range.length) * fraction)))
        let page = page(containing: character)
        // 只在读到的那页变了的时候翻：自己往前翻着看，不会每半秒被拽回来。
        guard page != readingPage else { return }
        readingPage = page
        turn(to: page)
    }

    private func turn(to page: Int) {
        guard pages.indices.contains(page), page != current else { return }
        // 正翻着：先不动，下一次读到哪的时候再试。
        if turning { readingPage = -1; return }
        let direction: UIPageViewController.NavigationDirection = page > current ? .forward : .reverse
        let animate = abs(page - current) == 1 && !UIAccessibility.isReduceMotionEnabled
        current = page
        pager.setViewControllers([pages[page]], direction: direction, animated: animate)
        updateChrome()
    }

    private func paint(_ para: Int) {
        let full = NSRange(location: 0, length: storage.length)
        storage.beginEditing()
        storage.removeAttribute(.backgroundColor, range: full)
        if paraRanges.indices.contains(para), paraRanges[para].length > 0 {
            storage.addAttribute(.backgroundColor, value: BookStyle.highlight(dark), range: paraRanges[para])
        }
        storage.endEditing()
        highlighted = para
    }

    private func pressed(at character: Int) {
        guard !chromeShown,
              let para = paraRanges.firstIndex(where: { NSLocationInRange(character, $0) || NSMaxRange($0) == character })
        else { return }
        UIImpactFeedbackGenerator(style: .light).impactOccurred()
        paint(para)
        onLongPress?(para)
    }

    // MARK: 翻页

    func pageViewController(_ controller: UIPageViewController,
                            viewControllerBefore viewController: UIViewController) -> UIViewController? {
        guard let page = viewController as? StoryPageController, page.index > 0 else { return nil }
        return pages[page.index - 1]
    }

    func pageViewController(_ controller: UIPageViewController,
                            viewControllerAfter viewController: UIViewController) -> UIViewController? {
        guard let page = viewController as? StoryPageController, page.index + 1 < pages.count else { return nil }
        return pages[page.index + 1]
    }

    func pageViewController(_ controller: UIPageViewController,
                            willTransitionTo pendingViewControllers: [UIViewController]) {
        turning = true
    }

    func pageViewController(_ controller: UIPageViewController, didFinishAnimating finished: Bool,
                            previousViewControllers: [UIViewController], transitionCompleted completed: Bool) {
        if finished { turning = false }
        if completed, let page = controller.viewControllers?.first as? StoryPageController {
            current = page.index
            updateChrome()
        }
    }

    // MARK: 点中间

    func gestureRecognizer(_ gestureRecognizer: UIGestureRecognizer, shouldReceive touch: UITouch) -> Bool {
        if gestureRecognizer === centerTap {
            // 点在按钮、菜单、球上的，交给它们自己。
            guard let touched = touch.view else { return true }
            return ![topBar.view, menu.view, ball.view].contains { $0 != nil && touched.isDescendant(of: $0!) }
        }
        // 卷页自己的手势：按钮出来的时候不翻；点中间那一条也不翻。
        if chromeShown { return false }
        if gestureRecognizer is UITapGestureRecognizer && isMiddle(touch.location(in: view)) { return false }
        return pagerDelegates[ObjectIdentifier(gestureRecognizer)]?
            .gestureRecognizer?(gestureRecognizer, shouldReceive: touch) ?? true
    }

    /// 翻之前看前后还有没有页：最后一页往后、第一页往前都不翻（不拦的话卷页会去要一页不存在的纸，app 直接退出）。
    func gestureRecognizerShouldBegin(_ gestureRecognizer: UIGestureRecognizer) -> Bool {
        if gestureRecognizer === centerTap { return true }
        if pagerDelegates[ObjectIdentifier(gestureRecognizer)]?.gestureRecognizerShouldBegin?(gestureRecognizer) == false {
            return false
        }
        let forward: Bool
        if let pan = gestureRecognizer as? UIPanGestureRecognizer {
            let velocity = pan.velocity(in: view)
            let moved = pan.translation(in: view)
            let dx = velocity.x != 0 ? velocity.x : moved.x
            if dx == 0 { return false }
            forward = dx < 0
        } else {
            forward = gestureRecognizer.location(in: view).x > view.bounds.midX
        }
        return forward ? current + 1 < pages.count : current > 0
    }

    func gestureRecognizer(_ gestureRecognizer: UIGestureRecognizer,
                           shouldRecognizeSimultaneouslyWith other: UIGestureRecognizer) -> Bool {
        if gestureRecognizer === centerTap { return true }
        return pagerDelegates[ObjectIdentifier(gestureRecognizer)]?
            .gestureRecognizer?(gestureRecognizer, shouldRecognizeSimultaneouslyWith: other) ?? false
    }

    private func isMiddle(_ point: CGPoint) -> Bool {
        let w = view.bounds.width
        return point.x > w * 0.3 && point.x < w * 0.7
    }

    @objc private func tapped(_ gesture: UITapGestureRecognizer) {
        if chromeShown {
            setChrome(false)
        } else if isMiddle(gesture.location(in: view)) {
            setChrome(true)
        }
        ballModel.expanded = false
    }

    private func setUpChrome() {
        for host in [topBar, menu] as [UIViewController] {
            addChild(host)
            host.view.backgroundColor = .clear
            host.view.translatesAutoresizingMaskIntoConstraints = false
            host.view.alpha = 0
            host.view.isUserInteractionEnabled = false
            view.addSubview(host.view)
            host.didMove(toParent: self)
        }
        menu.sizingOptions = .intrinsicContentSize
        let top = topBar.view.topAnchor.constraint(equalTo: view.topAnchor, constant: insets.top)
        let bottom = menu.view.bottomAnchor.constraint(equalTo: view.bottomAnchor, constant: -(max(insets.bottom, 12) + 6))
        topBarTop = top
        menuBottom = bottom
        NSLayoutConstraint.activate([
            topBar.view.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            topBar.view.trailingAnchor.constraint(equalTo: view.trailingAnchor),
            top,
            topBar.view.heightAnchor.constraint(equalToConstant: 56),
            menu.view.trailingAnchor.constraint(equalTo: view.trailingAnchor, constant: -16),
            bottom,
        ])
        resetMenu()
    }

    private func resetMenu() {
        menuToken += 1
        menu.rootView = AnyView(BookMenu(onSettings: { [weak self] in
            self?.setChrome(false)
            self?.onSettings?()
        }).id(menuToken))
    }

    private func setChrome(_ shown: Bool) {
        guard shown != chromeShown else { return }
        chromeShown = shown
        if !shown { resetMenu() }
        updateChrome()
        for host in [topBar.view, menu.view] {
            host?.isUserInteractionEnabled = shown
        }
        let animate = { [self] in
            topBar.view.alpha = shown ? 1 : 0
            menu.view.alpha = shown ? 1 : 0
        }
        if UIAccessibility.isReduceMotionEnabled { animate() } else {
            UIView.animate(withDuration: shown ? 0.2 : 0.15, delay: 0, options: [.curveEaseOut, .allowUserInteraction],
                           animations: animate)
        }
    }

    private func updateChrome() {
        let left = max(0, pages.count - 1 - current)
        topBar.rootView = BookTopBar(remaining: left == 0 ? "最后一页" : "还剩 \(left) 页",
                                     onClose: { [weak self] in self?.onClose?() })
    }

    // MARK: 悬浮球

    private func setUpBall() {
        addChild(ball)
        ball.view.backgroundColor = .clear
        ball.view.translatesAutoresizingMaskIntoConstraints = false
        ball.sizingOptions = .intrinsicContentSize
        view.addSubview(ball.view)
        ball.didMove(toParent: self)

        let defaults = UserDefaults.standard
        let right = defaults.object(forKey: "storyBallRight") as? Bool ?? true
        let y = defaults.object(forKey: "storyBallY") as? Double ?? 0.72
        ballLeading = ball.view.leadingAnchor.constraint(equalTo: view.leadingAnchor, constant: 10)
        ballTrailing = ball.view.trailingAnchor.constraint(equalTo: view.trailingAnchor, constant: -10)
        ballY = ball.view.centerYAnchor.constraint(equalTo: view.topAnchor, constant: 0)
        ballY?.isActive = true
        ballModel.right = right
        (right ? ballTrailing : ballLeading)?.isActive = true
        ballModel.yFraction = y

        let pan = UIPanGestureRecognizer(target: self, action: #selector(draggedBall(_:)))
        ball.view.addGestureRecognizer(pan)
    }

    override func viewWillLayoutSubviews() {
        super.viewWillLayoutSubviews()
        if ballDragOffset == .zero { ballY?.constant = clampedBallY(ballModel.yFraction * view.bounds.height) }
    }

    private func clampedBallY(_ y: CGFloat) -> CGFloat {
        let top = insets.top + 70
        let bottom = view.bounds.height - insets.bottom - 50
        return min(max(y, top), max(top, bottom))
    }

    @objc private func draggedBall(_ gesture: UIPanGestureRecognizer) {
        guard let ballView = ball.view else { return }
        let point = gesture.location(in: view)
        switch gesture.state {
        case .began:
            ballModel.expanded = false
            ballDragOffset = CGPoint(x: point.x - ballView.center.x, y: point.y - ballView.center.y)
            if ballDragOffset == .zero { ballDragOffset = CGPoint(x: 0.01, y: 0) }
            ballLeading?.isActive = false
            ballTrailing?.isActive = false
            ballLeading?.constant = ballView.frame.minX
            ballLeading?.isActive = true
        case .changed:
            ballLeading?.constant = point.x - ballDragOffset.x - ballView.bounds.width / 2
            ballY?.constant = point.y - ballDragOffset.y
        default:
            // 松手：贴到近的那一边，记住位置。
            let right = ballView.center.x > view.bounds.width / 2
            let y = clampedBallY(ballY?.constant ?? 0)
            ballDragOffset = .zero
            ballModel.right = right
            ballModel.yFraction = y / max(view.bounds.height, 1)
            UserDefaults.standard.set(right, forKey: "storyBallRight")
            UserDefaults.standard.set(ballModel.yFraction, forKey: "storyBallY")
            ballLeading?.isActive = false
            ballLeading?.constant = 10
            (right ? ballTrailing : ballLeading)?.isActive = true
            ballY?.constant = y
            let settle = { self.view.layoutIfNeeded() }
            if UIAccessibility.isReduceMotionEnabled { settle() } else {
                UIView.animate(withDuration: 0.45, delay: 0, usingSpringWithDamping: 0.82, initialSpringVelocity: 0.4,
                               options: [.allowUserInteraction], animations: settle)
            }
        }
    }
}

/// 一页上字放在哪：边框躲开刘海和底下的横条，字在边框里面。
struct PageGeometry {
    let size: CGSize
    let frame: CGRect
    let text: CGRect

    init(size: CGSize, insets: UIEdgeInsets) {
        self.size = size
        let top = max(insets.top, 20) + 2
        let bottom = max(insets.bottom, 14) + 2
        frame = CGRect(x: 12, y: top, width: size.width - 24, height: size.height - top - bottom)
        text = frame.inset(by: UIEdgeInsets(top: 24, left: 24, bottom: 44, right: 24))
    }
}

// MARK: - 一页

/// 书里的一页：纸、边框、四角花饰、装订处的阴影；第一页上面是标题和版头；正文是它那份 text container；底下页码。
final class StoryPageController: UIViewController {
    let index: Int
    let container: NSTextContainer
    var count = 1
    var firstCharacter = 0
    var onLongPress: ((Int) -> Void)?

    private let layout: NSLayoutManager
    private let geometry: PageGeometry
    private let dark: Bool
    private let header: UIView?
    private let headerSpace: CGFloat
    private let capital: String?
    private let capSize: CGFloat
    private let zh: Bool
    private var textView: UITextView?

    init(index: Int, container: NSTextContainer, layout: NSLayoutManager, geometry: PageGeometry, dark: Bool,
         header: UIView?, headerSpace: CGFloat, capital: String?, capSize: CGFloat, zh: Bool) {
        self.index = index
        self.container = container
        self.layout = layout
        self.geometry = geometry
        self.dark = dark
        self.header = header
        self.headerSpace = headerSpace
        self.capital = capital
        self.capSize = capSize
        self.zh = zh
        super.init(nibName: nil, bundle: nil)
    }

    required init?(coder: NSCoder) { fatalError("init(coder:) has not been implemented") }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = BookStyle.paper(dark)
        drawPaper()

        let textRect = geometry.text
        var top = textRect.minY
        if let header {
            header.frame = CGRect(x: textRect.minX, y: top, width: textRect.width, height: max(0, headerSpace - 18))
            view.addSubview(header)
            top += headerSpace
        }
        let text = UITextView(frame: CGRect(origin: CGPoint(x: textRect.minX, y: top), size: container.size),
                              textContainer: container)
        text.isEditable = false
        text.isSelectable = false
        text.isScrollEnabled = false
        text.backgroundColor = .clear
        text.textContainerInset = .zero
        view.addSubview(text)
        textView = text

        if let capital { text.addSubview(makeCapital(capital)) }

        let press = UILongPressGestureRecognizer(target: self, action: #selector(longPressed(_:)))
        press.minimumPressDuration = 0.52
        press.allowableMovement = 10
        text.addGestureRecognizer(press)

        let number = UILabel()
        number.text = "\(index + 1)"
        number.font = BookStyle.pageNumber
        number.textColor = BookStyle.meta(dark)
        number.textAlignment = .center
        number.frame = CGRect(x: geometry.frame.minX, y: geometry.frame.maxY - 30, width: geometry.frame.width, height: 16)
        view.addSubview(number)
    }

    /// 四周微暗、左边装订处一道阴影、两道金线、四角卷草。
    private func drawPaper() {
        let bounds = CGRect(origin: .zero, size: geometry.size)
        let edge = BookStyle.edge(dark).cgColor
        let vignette = CAGradientLayer()
        vignette.type = .radial
        vignette.frame = bounds
        vignette.colors = [UIColor.clear.cgColor, UIColor.clear.cgColor, edge]
        vignette.locations = [0, 0.62, 1]
        vignette.startPoint = CGPoint(x: 0.55, y: 0.5)
        vignette.endPoint = CGPoint(x: 1.15, y: 1.02)
        view.layer.addSublayer(vignette)

        let gutter = CAGradientLayer()
        gutter.frame = CGRect(x: 0, y: 0, width: bounds.width * 0.08, height: bounds.height)
        gutter.colors = [edge, UIColor.clear.cgColor]
        gutter.startPoint = CGPoint(x: 0, y: 0.5)
        gutter.endPoint = CGPoint(x: 1, y: 0.5)
        view.layer.addSublayer(gutter)

        let gold = BookStyle.gold(dark)
        let frame = geometry.frame
        for (rect, alpha) in [(frame, 0.55), (frame.insetBy(dx: 5, dy: 5), 0.35)] {
            let line = CAShapeLayer()
            line.path = UIBezierPath(rect: rect).cgPath
            line.fillColor = nil
            line.strokeColor = gold.withAlphaComponent(alpha).cgColor
            line.lineWidth = 1
            view.layer.addSublayer(line)
        }
        let corners: [(CGPoint, CGFloat, CGFloat)] = [
            (CGPoint(x: frame.minX - 6, y: frame.minY - 6), 1, 1),
            (CGPoint(x: frame.maxX + 6, y: frame.minY - 6), -1, 1),
            (CGPoint(x: frame.minX - 6, y: frame.maxY + 6), 1, -1),
            (CGPoint(x: frame.maxX + 6, y: frame.maxY + 6), -1, -1),
        ]
        for (origin, sx, sy) in corners {
            let flourish = CAShapeLayer()
            flourish.path = Self.flourish
            flourish.fillColor = nil
            flourish.strokeColor = gold.cgColor
            flourish.lineWidth = 1.2
            flourish.lineCap = .round
            flourish.setAffineTransform(CGAffineTransform(translationX: origin.x, y: origin.y).scaledBy(x: sx, y: sy))
            view.layer.addSublayer(flourish)
            let dots = CAShapeLayer()
            dots.path = Self.flourishDots
            dots.fillColor = gold.cgColor
            dots.setAffineTransform(flourish.affineTransform())
            view.layer.addSublayer(dots)
        }
    }

    /// 一个角的卷草（46×46，原点在角上）。
    private static let flourish: CGPath = {
        let p = UIBezierPath()
        p.move(to: CGPoint(x: 12, y: 30)); p.addCurve(to: CGPoint(x: 30, y: 12), controlPoint1: CGPoint(x: 12, y: 18), controlPoint2: CGPoint(x: 18, y: 12))
        p.move(to: CGPoint(x: 30, y: 12))
        p.addCurve(to: CGPoint(x: 34, y: 21), controlPoint1: CGPoint(x: 36, y: 12), controlPoint2: CGPoint(x: 38, y: 18))
        p.addCurve(to: CGPoint(x: 28, y: 17), controlPoint1: CGPoint(x: 31, y: 23), controlPoint2: CGPoint(x: 27, y: 21))
        p.move(to: CGPoint(x: 12, y: 30))
        p.addCurve(to: CGPoint(x: 21, y: 34), controlPoint1: CGPoint(x: 12, y: 36), controlPoint2: CGPoint(x: 18, y: 38))
        p.addCurve(to: CGPoint(x: 17, y: 28), controlPoint1: CGPoint(x: 23, y: 31), controlPoint2: CGPoint(x: 21, y: 27))
        p.move(to: CGPoint(x: 22, y: 22))
        p.addQuadCurve(to: CGPoint(x: 28, y: 24), controlPoint: CGPoint(x: 26, y: 20))
        p.addQuadCurve(to: CGPoint(x: 22, y: 22), controlPoint: CGPoint(x: 24, y: 26))
        return p.cgPath
    }()

    private static let flourishDots: CGPath = UIBezierPath(ovalIn: CGRect(x: 12.2, y: 12.2, width: 3.6, height: 3.6)).cgPath

    /// 第一个字的方框：粉底、一圈纸色、一道金线，字是金的。
    private func makeCapital(_ letter: String) -> UIView {
        let box = UIView(frame: CGRect(x: 0, y: 3, width: capSize, height: capSize))
        box.backgroundColor = BookStyle.capFill(dark)
        box.layer.borderColor = BookStyle.gold(dark).cgColor
        box.layer.borderWidth = 1
        let ring = CALayer()
        ring.frame = box.bounds.insetBy(dx: 1, dy: 1)
        ring.borderColor = BookStyle.capRing(dark).cgColor
        ring.borderWidth = 3
        box.layer.addSublayer(ring)
        let line = CALayer()
        line.frame = box.bounds.insetBy(dx: 4, dy: 4)
        line.borderColor = BookStyle.gold(dark).withAlphaComponent(0.6).cgColor
        line.borderWidth = 1
        box.layer.addSublayer(line)
        let label = UILabel(frame: box.bounds.offsetBy(dx: 0, dy: zh ? 0 : 3))
        label.text = letter
        label.font = BookStyle.capital(zh)
        label.textColor = BookStyle.capLetter(dark)
        label.textAlignment = .center
        box.addSubview(label)
        box.isAccessibilityElement = false
        return box
    }

    @objc private func longPressed(_ gesture: UILongPressGestureRecognizer) {
        guard gesture.state == .began, let text = textView else { return }
        let point = gesture.location(in: text)
        let character = layout.characterIndex(for: point, in: container, fractionOfDistanceBetweenInsertionPoints: nil)
        onLongPress?(character)
    }

    /// 第一页顶上：标题、一行小花饰、版头、图下那段话、日期语言、纸条。
    static func makeHeader(_ header: StoryBookHeader, width: CGFloat, zh: Bool, dark: Bool) -> UIView {
        let stack = UIStackView()
        stack.axis = .vertical
        stack.alignment = .fill
        stack.spacing = 6
        stack.translatesAutoresizingMaskIntoConstraints = false

        let title = label(header.title, font: BookStyle.title(zh), color: BookStyle.ink(dark), width: width)
        stack.addArrangedSubview(title)
        stack.setCustomSpacing(4, after: title)
        let ornament = label("❧  ✦  ☙", font: BookStyle.fleuron, color: BookStyle.gold(dark), width: width)
        stack.addArrangedSubview(ornament)

        if let image = header.image {
            let art = UIImageView(image: image)
            art.contentMode = .scaleAspectFit
            art.alpha = header.imageDimmed ? 0.55 : 1
            let ratio = image.size.width > 0 ? image.size.height / image.size.width : 0.4
            art.heightAnchor.constraint(equalToConstant: min(170, width * ratio)).isActive = true
            art.accessibilityLabel = "版头"
            stack.addArrangedSubview(art)
        }
        if !header.caption.isEmpty {
            stack.addArrangedSubview(label(header.caption, font: BookStyle.caption(zh), color: BookStyle.dim(dark),
                                           width: width, spacing: zh ? 4 : 1))
        }
        if let last = stack.arrangedSubviews.last { stack.setCustomSpacing(10, after: last) }
        let sub = label(header.subtitle, font: BookStyle.meta(zh), color: BookStyle.meta(dark), width: width)
        stack.addArrangedSubview(sub)
        stack.setCustomSpacing(2, after: sub)
        stack.addArrangedSubview(label(header.slip, font: BookStyle.meta(zh), color: BookStyle.meta(dark), width: width))

        let box = UIView()
        box.addSubview(stack)
        NSLayoutConstraint.activate([
            stack.leadingAnchor.constraint(equalTo: box.leadingAnchor),
            stack.trailingAnchor.constraint(equalTo: box.trailingAnchor),
            stack.topAnchor.constraint(equalTo: box.topAnchor),
            stack.bottomAnchor.constraint(lessThanOrEqualTo: box.bottomAnchor),
        ])
        return box
    }

    private static func label(_ text: String, font: UIFont, color: UIColor, width: CGFloat, spacing: CGFloat = 0) -> UILabel {
        let label = UILabel()
        let style = NSMutableParagraphStyle()
        style.alignment = .center
        style.lineSpacing = spacing
        label.attributedText = NSAttributedString(string: text, attributes: [
            .font: font, .foregroundColor: color, .paragraphStyle: style,
        ])
        label.numberOfLines = 0
        label.preferredMaxLayoutWidth = width
        return label
    }
}

// MARK: - 点中间叫出来的

/// 顶上：还剩几页，右上角 ✕。
struct BookTopBar: View {
    let remaining: String
    let onClose: () -> Void

    var body: some View {
        ZStack {
            // 垫一块磨砂，压在字上也看得清。
            Text(remaining)
                .font(.system(size: 13).monospacedDigit())
                .foregroundStyle(Theme.dim)
                .padding(.horizontal, 14)
                .frame(height: 32)
                .background(Capsule().fill(.regularMaterial))
                .shadow(color: .black.opacity(0.06), radius: 6, y: 2)
            HStack {
                Spacer()
                Button(action: onClose) {
                    Image(systemName: "xmark")
                        .font(.system(size: 16, weight: .semibold))
                        .foregroundStyle(Theme.text)
                        .frame(width: 44, height: 44)
                        .background(Circle().fill(.regularMaterial))
                        .shadow(color: .black.opacity(0.08), radius: 8, y: 2)
                }
                .buttonStyle(BedtimePressStyle())
                .accessibilityLabel("关闭")
            }
            .padding(.horizontal, 16)
        }
    }
}

/// 右下角的菜单：点开往上展开几行。以后字体、字号也放这里。
struct BookMenu: View {
    let onSettings: () -> Void
    @State private var open = false

    var body: some View {
        VStack(alignment: .trailing, spacing: 8) {
            if open {
                row("这一篇的设置", icon: "slider.horizontal.3", action: onSettings)
                    .transition(.opacity.combined(with: .scale(scale: 0.96, anchor: .bottomTrailing)))
            }
            Button {
                withAnimation(.easeOut(duration: 0.2)) { open.toggle() }
            } label: {
                Image(systemName: open ? "xmark" : "line.3.horizontal")
                    .font(.system(size: 17, weight: .semibold))
                    .foregroundStyle(Theme.text)
                    .frame(width: 48, height: 48)
                    .background(Circle().fill(.regularMaterial))
                    .shadow(color: .black.opacity(0.08), radius: 8, y: 2)
            }
            .buttonStyle(BedtimePressStyle())
            .accessibilityLabel(open ? "收起菜单" : "菜单")
        }
    }

    private func row(_ title: String, icon: String, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            HStack(spacing: 14) {
                Text(title).font(.system(size: 16))
                Spacer(minLength: 0)
                Image(systemName: icon).font(.system(size: 16))
            }
            .foregroundStyle(Theme.text)
            .padding(.horizontal, 18)
            .frame(width: 230, height: 50)
            .background(Capsule().fill(.regularMaterial))
            .shadow(color: .black.opacity(0.08), radius: 8, y: 2)
        }
        .buttonStyle(BedtimePressStyle())
    }
}

// MARK: - 悬浮球

final class ReadingBallModel: ObservableObject {
    @Published var story: Story?
    @Published var right = true
    @Published var expanded = false
    var yFraction: Double = 0.72
}

/// 朗读的悬浮球：读的时候里面的竖条跟着声音跳；点一下展开成播放 / 暂停和进度，几秒不碰自己收回。
struct ReadingBall: View {
    @ObservedObject var model: ReadingBallModel
    @ObservedObject private var player = StoryPlayer.shared
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var touched = 0

    private var current: Bool { model.story.map { player.isCurrent($0.id) } ?? false }

    var body: some View {
        HStack(spacing: 10) {
            if model.right {
                if model.expanded { panel }
                orb
            } else {
                orb
                if model.expanded { panel }
            }
        }
        .padding(model.expanded ? 5 : 0)
        .background {
            if model.expanded {
                Capsule().fill(.regularMaterial).shadow(color: .black.opacity(0.12), radius: 10, y: 3)
            }
        }
        .animation(reduceMotion ? nil : .spring(response: 0.32, dampingFraction: 0.86), value: model.expanded)
        .task(id: "\(model.expanded)-\(touched)") {
            guard model.expanded else { return }
            try? await Task.sleep(nanoseconds: 5_000_000_000)
            if !Task.isCancelled { model.expanded = false }
        }
    }

    private var orb: some View {
        Button {
            model.expanded.toggle()
        } label: {
            Bars(active: current && player.playing && !player.loading, waiting: current && player.loading,
                 still: reduceMotion)
                .frame(width: 52, height: 52)
                .background {
                    if !model.expanded {
                        Circle().fill(.regularMaterial).shadow(color: .black.opacity(0.12), radius: 10, y: 3)
                    }
                }
                .contentShape(Circle())
        }
        .buttonStyle(BedtimePressStyle())
        .accessibilityLabel(model.expanded ? "收起朗读" : "朗读")
    }

    private var panel: some View {
        HStack(spacing: 12) {
            Button {
                touched += 1
                if let story = model.story { player.toggle(story) }
            } label: {
                Image(systemName: current && player.loading ? "ellipsis" : (current && player.playing ? "pause.fill" : "play.fill"))
                    .font(.system(size: 15))
                    .foregroundStyle(Theme.background)
                    .frame(width: 40, height: 40)
                    .background(Circle().fill(Theme.text))
            }
            .buttonStyle(BedtimePressStyle())
            .accessibilityLabel(current && player.playing ? "暂停" : "朗读")
            VStack(alignment: .leading, spacing: 7) {
                Text(lineText)
                    .font(.system(size: 12.5).monospacedDigit())
                    .foregroundStyle(Theme.dim)
                    .lineLimit(1)
                GeometryReader { geo in
                    ZStack(alignment: .leading) {
                        Capsule().fill(Theme.dim.opacity(0.18))
                        Capsule().fill(Theme.accent).frame(width: geo.size.width * (current ? player.progress : 0))
                    }
                }
                .frame(height: 3)
            }
            .frame(width: 140)
        }
        .padding(.horizontal, 4)
        .transition(.opacity)
    }

    private var lineText: String {
        guard current, let story = model.story else { return "朗读" }
        if player.loading && player.chunks == 0 { return "在念…" }
        let count = story.paragraphs.count
        if player.para >= 0 && count > 0 { return "读到第 \(player.para + 1) / \(count) 段" }
        return player.chunks > 1 ? "第 \(player.index + 1) / \(player.chunks) 部分" : "朗读"
    }
}

/// 四根竖条：读的时候跟着音量跳（每根节奏不一样），等着的时候慢慢起伏，停着的时候是静止的短条。
private struct Bars: View {
    let active: Bool
    let waiting: Bool
    let still: Bool

    private static let rest: [CGFloat] = [0.32, 0.55, 0.42, 0.26]
    private static let speed: [Double] = [7.1, 9.3, 6.2, 8.4]
    private static let reach: [CGFloat] = [0.75, 1, 0.9, 0.65]

    var body: some View {
        TimelineView(.animation(minimumInterval: 1 / 30, paused: still || !(active || waiting))) { context in
            let t = context.date.timeIntervalSinceReferenceDate
            let level = active && !still ? CGFloat(StoryPlayer.shared.level()) : 0
            HStack(alignment: .center, spacing: 3.5) {
                ForEach(0..<4, id: \.self) { i in
                    Capsule()
                        .fill(active || waiting ? Theme.accent : Theme.dim.opacity(0.7))
                        .frame(width: 3.5, height: 22 * height(i, t: t, level: level))
                }
            }
            .animation(.linear(duration: 0.08), value: level)
        }
    }

    private func height(_ i: Int, t: Double, level: CGFloat) -> CGFloat {
        if still { return active ? Self.rest[i] + 0.2 : Self.rest[i] }
        if active {
            let wobble = CGFloat(0.55 + 0.45 * sin(t * Self.speed[i] + Double(i)))
            return max(0.18, min(1, 0.18 + level * Self.reach[i] * wobble))
        }
        if waiting { return Self.rest[i] + CGFloat(0.15 * sin(t * 2.4 + Double(i) * 0.9)) }
        return Self.rest[i]
    }
}
