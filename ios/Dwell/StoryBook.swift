import SwiftUI
import UIKit

/// 写完的故事做成一本书：系统自带的卷页（跟「图书」app 一样，纸跟着手指弯），
/// 点左右边缘或用手指拖都能翻。第一页上面是版头、标题、纸条，正文从下半页开始。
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
    /// 页面上留给顶上按钮和底下朗读条的地方。
    let insets: UIEdgeInsets
    /// 正在读的段和这段读到几分之几；没在读是 -1。
    let readingPara: Int
    let readingFraction: Double
    let onLongPress: (Int) -> Void

    func makeUIViewController(context: Context) -> StoryBookController {
        let controller = StoryBookController()
        controller.onLongPress = onLongPress
        controller.configure(story: story, header: header, insets: insets)
        return controller
    }

    func updateUIViewController(_ controller: StoryBookController, context: Context) {
        controller.onLongPress = onLongPress
        controller.configure(story: story, header: header, insets: insets)
        controller.setReading(para: readingPara, fraction: readingFraction)
    }
}

final class StoryBookController: UIViewController, UIPageViewControllerDataSource, UIPageViewControllerDelegate {
    var onLongPress: ((Int) -> Void)?

    private let pager = UIPageViewController(transitionStyle: .pageCurl, navigationOrientation: .horizontal)
    private var pages: [StoryPageController] = []
    private var current = 0

    private var storyID = ""
    private var paragraphs: [String] = []
    private var language = "zh"
    private var header = StoryBookHeader()
    private var insets = UIEdgeInsets.zero
    private var laidOutSize = CGSize.zero
    private var needsLayout = true

    private let storage = NSTextStorage()
    private let layout = NSLayoutManager()
    /// 每个自然段在 storage 里的范围（UTF-16）。
    private var paraRanges: [NSRange] = []
    private var highlighted = -1
    private var readingPage = -1

    static let paper = UIColor(Theme.background)

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = Self.paper
        storage.addLayoutManager(layout)
        pager.dataSource = self
        pager.delegate = self
        pager.isDoubleSided = false
        addChild(pager)
        pager.view.frame = view.bounds
        pager.view.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        view.addSubview(pager.view)
        pager.didMove(toParent: self)
    }

    override func viewDidLayoutSubviews() {
        super.viewDidLayoutSubviews()
        if view.bounds.size != laidOutSize { needsLayout = true }
        if needsLayout { paginate() }
    }

    func configure(story: Story, header: StoryBookHeader, insets: UIEdgeInsets) {
        let paragraphs = story.paragraphs
        if story.id != storyID || paragraphs != self.paragraphs || story.language != language {
            storyID = story.id
            self.paragraphs = paragraphs
            language = story.language
            current = 0
            readingPage = -1
            highlighted = -1
            needsLayout = true
        }
        if header != self.header || insets != self.insets {
            self.header = header
            self.insets = insets
            needsLayout = true
        }
        if needsLayout && isViewLoaded { view.setNeedsLayout() }
    }

    // MARK: - 分页

    private func paginate() {
        let size = view.bounds.size
        guard size.width > 0, size.height > 0 else { return }
        needsLayout = false
        laidOutSize = size
        // 重排前记住这一页的第一个字，排完翻回有这个字的那页。
        let anchor = pages.indices.contains(current) ? pages[current].firstCharacter : 0

        build()
        while !layout.textContainers.isEmpty { layout.removeTextContainer(at: 0) }

        let width = size.width - StoryPageController.margin * 2
        let fullHeight = size.height - insets.top - insets.bottom - StoryPageController.footer
        let headerView = StoryPageController.makeHeader(header, width: width)
        let headerHeight = (headerView.subviews.first ?? headerView).systemLayoutSizeFitting(
            CGSize(width: width, height: UIView.layoutFittingCompressedSize.height),
            withHorizontalFittingPriority: .required, verticalFittingPriority: .fittingSizeLevel).height
        // 正文从第一页的下半页开始：版头一块不够高也空到一半。
        let headerSpace = max(headerHeight + 24, fullHeight * 0.45)
        let firstHeight = max(0, fullHeight - headerSpace)

        var made: [StoryPageController] = []
        var glyphEnd = 0
        let total = layout.numberOfGlyphs
        repeat {
            let height = made.isEmpty ? firstHeight : fullHeight
            let container = NSTextContainer(size: CGSize(width: width, height: max(height, 1)))
            container.lineFragmentPadding = 0
            layout.addTextContainer(container)
            let range = layout.glyphRange(for: container)
            if range.length == 0 && !made.isEmpty { layout.removeTextContainer(at: layout.textContainers.count - 1); break }
            glyphEnd = NSMaxRange(range)
            let page = StoryPageController(index: made.count, container: container, layout: layout,
                                           header: made.isEmpty ? headerView : nil, headerSpace: headerSpace,
                                           insets: insets)
            page.firstCharacter = range.length > 0 ? layout.characterIndexForGlyph(at: range.location) : 0
            page.onLongPress = { [weak self] index in self?.pressed(at: index) }
            made.append(page)
        } while glyphEnd < total && made.count < 400
        made.forEach { $0.count = made.count }
        pages = made

        current = page(containing: anchor)
        readingPage = -1
        let shown = highlighted
        highlighted = -1
        paint(shown)
        pager.setViewControllers([pages[current]], direction: .forward, animated: false)
    }

    private func build() {
        let font: UIFont
        if language == "zh" {
            font = .systemFont(ofSize: 17)
        } else {
            let base = UIFont.systemFont(ofSize: 17)
            font = base.fontDescriptor.withDesign(.serif).map { UIFont(descriptor: $0, size: 17) } ?? base
        }
        let style = NSMutableParagraphStyle()
        style.lineSpacing = language == "zh" ? 9 : 7
        style.paragraphSpacing = 12
        let attributes: [NSAttributedString.Key: Any] = [
            .font: font, .paragraphStyle: style, .foregroundColor: UIColor(Theme.text),
        ]
        let text = NSMutableAttributedString()
        paraRanges = []
        for (i, paragraph) in paragraphs.enumerated() {
            let start = text.length
            text.append(NSAttributedString(string: paragraph, attributes: attributes))
            paraRanges.append(NSRange(location: start, length: text.length - start))
            if i < paragraphs.count - 1 { text.append(NSAttributedString(string: "\n", attributes: attributes)) }
        }
        storage.setAttributedString(text)
    }

    private func page(containing character: Int) -> Int {
        guard storage.length > 0, let last = pages.indices.last else { return 0 }
        let glyph = layout.glyphIndexForCharacter(at: min(max(0, character), storage.length - 1))
        guard let container = layout.textContainer(forGlyphAt: glyph, effectiveRange: nil) else { return last }
        return pages.firstIndex { $0.container === container } ?? 0
    }

    // MARK: - 读到哪

    func setReading(para: Int, fraction: Double) {
        guard isViewLoaded, !pages.isEmpty else { return }
        if para != highlighted { paint(para) }
        guard paraRanges.indices.contains(para) else { readingPage = -1; return }
        let range = paraRanges[para]
        let character = range.location + min(range.length - 1, max(0, Int(Double(range.length) * fraction)))
        let page = page(containing: character)
        // 只在读到的那页变了的时候翻：她自己往前翻着看，不会每半秒被拽回来。
        guard page != readingPage else { return }
        readingPage = page
        turn(to: page)
    }

    private func turn(to page: Int) {
        guard pages.indices.contains(page), page != current else { return }
        let direction: UIPageViewController.NavigationDirection = page > current ? .forward : .reverse
        let animate = abs(page - current) == 1 && !UIAccessibility.isReduceMotionEnabled
        current = page
        pager.setViewControllers([pages[page]], direction: direction, animated: animate)
    }

    private func paint(_ para: Int) {
        let full = NSRange(location: 0, length: storage.length)
        storage.beginEditing()
        storage.removeAttribute(.backgroundColor, range: full)
        if paraRanges.indices.contains(para) {
            storage.addAttribute(.backgroundColor, value: UIColor(Theme.accent).withAlphaComponent(0.22),
                                 range: paraRanges[para])
        }
        storage.endEditing()
        highlighted = para
    }

    private func pressed(at character: Int) {
        guard let para = paraRanges.firstIndex(where: { NSLocationInRange(character, $0) || NSMaxRange($0) == character })
        else { return }
        UIImpactFeedbackGenerator(style: .light).impactOccurred()
        paint(para)
        onLongPress?(para)
    }

    // MARK: - 翻页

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

    func pageViewController(_ controller: UIPageViewController, didFinishAnimating finished: Bool,
                            previousViewControllers: [UIViewController], transitionCompleted completed: Bool) {
        if completed, let page = controller.viewControllers?.first as? StoryPageController { current = page.index }
    }
}

/// 书里的一页：纸色的底，第一页顶上一块版头和标题，正文是它那份 text container，底下一个页码。
final class StoryPageController: UIViewController {
    static let margin: CGFloat = 26
    static let footer: CGFloat = 26

    let index: Int
    let container: NSTextContainer
    var count = 1
    var firstCharacter = 0
    var onLongPress: ((Int) -> Void)?

    private let layout: NSLayoutManager
    private let header: UIView?
    private let headerSpace: CGFloat
    private let insets: UIEdgeInsets
    private var textView: UITextView?
    private let number = UILabel()

    init(index: Int, container: NSTextContainer, layout: NSLayoutManager, header: UIView?, headerSpace: CGFloat,
         insets: UIEdgeInsets) {
        self.index = index
        self.container = container
        self.layout = layout
        self.header = header
        self.headerSpace = headerSpace
        self.insets = insets
        super.init(nibName: nil, bundle: nil)
    }

    required init?(coder: NSCoder) { fatalError("init(coder:) has not been implemented") }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = StoryBookController.paper
        let m = Self.margin
        var top = insets.top
        if let header {
            header.frame = CGRect(x: m, y: top, width: view.bounds.width - m * 2, height: headerSpace - 24)
            header.autoresizingMask = [.flexibleWidth]
            view.addSubview(header)
            top += headerSpace
        }
        let text = UITextView(frame: CGRect(origin: CGPoint(x: m, y: top), size: container.size), textContainer: container)
        text.isEditable = false
        text.isSelectable = false
        text.isScrollEnabled = false
        text.backgroundColor = .clear
        text.textContainerInset = .zero
        text.autoresizingMask = []
        view.addSubview(text)
        textView = text

        let press = UILongPressGestureRecognizer(target: self, action: #selector(longPressed(_:)))
        press.minimumPressDuration = 0.52
        press.allowableMovement = 10
        text.addGestureRecognizer(press)

        number.text = "\(index + 1)"
        number.font = .monospacedDigitSystemFont(ofSize: 11, weight: .regular)
        number.textColor = UIColor(Theme.dim)
        number.textAlignment = .center
        number.frame = CGRect(x: 0, y: view.bounds.height - insets.bottom - Self.footer + 6,
                              width: view.bounds.width, height: 14)
        number.autoresizingMask = [.flexibleWidth, .flexibleTopMargin]
        view.addSubview(number)
    }

    @objc private func longPressed(_ gesture: UILongPressGestureRecognizer) {
        guard gesture.state == .began, let text = textView else { return }
        let point = gesture.location(in: text)
        let character = layout.characterIndex(for: point, in: container, fractionOfDistanceBetweenInsertionPoints: nil)
        onLongPress?(character)
    }

    /// 第一页顶上：版头图、图下那句、标题、日期语言、纸条。
    static func makeHeader(_ header: StoryBookHeader, width: CGFloat) -> UIView {
        let stack = UIStackView()
        stack.axis = .vertical
        stack.alignment = .fill
        stack.spacing = 6
        stack.translatesAutoresizingMaskIntoConstraints = false

        if let image = header.image {
            let art = UIImageView(image: image)
            art.contentMode = .scaleAspectFit
            art.alpha = header.imageDimmed ? 0.55 : 1
            art.heightAnchor.constraint(equalToConstant: 170).isActive = true
            art.accessibilityLabel = "版头"
            stack.addArrangedSubview(art)
        }
        if !header.caption.isEmpty {
            let caption = label(header.caption, size: 14, color: UIColor(Theme.dim), width: width, italic: true)
            stack.addArrangedSubview(caption)
            stack.setCustomSpacing(16, after: caption)
        } else if let last = stack.arrangedSubviews.last {
            stack.setCustomSpacing(16, after: last)
        }
        let title = UILabel()
        title.text = header.title
        title.numberOfLines = 0
        let base = UIFont.systemFont(ofSize: 26)
        title.font = base.fontDescriptor.withDesign(.serif).map { UIFont(descriptor: $0, size: 26) } ?? base
        title.textColor = UIColor(Theme.text)
        title.preferredMaxLayoutWidth = width
        stack.addArrangedSubview(title)
        stack.setCustomSpacing(2, after: title)
        let sub = label(header.subtitle, size: 12.5, color: UIColor(Theme.dim), width: width)
        stack.addArrangedSubview(sub)
        stack.setCustomSpacing(12, after: sub)
        stack.addArrangedSubview(label(header.slip, size: 13, color: UIColor(Theme.dim), width: width))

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

    private static func label(_ text: String, size: CGFloat, color: UIColor, width: CGFloat,
                              italic: Bool = false) -> UILabel {
        let label = UILabel()
        label.preferredMaxLayoutWidth = width
        label.text = text
        label.numberOfLines = 0
        label.font = italic ? .italicSystemFont(ofSize: size) : .systemFont(ofSize: size)
        label.textColor = color
        return label
    }
}

