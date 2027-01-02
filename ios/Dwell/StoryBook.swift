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
///
/// 小物件（specimen 刻的实物）放在它第一次出现的那一行旁边，左右轮流；字沿着它的外形绕（container 的 exclusionPaths），
/// 图下一行小字写名字。第一页不放，一页最多一件。最后一页收尾：一行花饰、「完」、一弯月亮。

/// 第一页顶上那一块。
struct StoryBookHeader: Equatable {
    var image: UIImage?
    var imageDimmed = false
    var caption = ""
    var title = ""
    var subtitle = ""
    var slip = ""
}

struct BookSpotImages {
    let version: Int
    let day: UIImage
    let night: UIImage
}

/// 一件画好的小物件，交给书去排：放在第几段的哪几个字旁边，图的大小、外形，昼夜两张图。
struct BookSpot: Equatable {
    let index: Int
    let version: Int
    let name: String
    let para: Int
    let at: Int
    let quote: String
    let size: CGSize
    /// 从上到下每一行最左、最右有东西的地方（0–1），空行是 nil。
    let rows: [ClosedRange<Double>?]
    let day: UIImage
    let night: UIImage

    static func == (a: BookSpot, b: BookSpot) -> Bool {
        a.index == b.index && a.version == b.version && a.para == b.para && a.at == b.at && a.name == b.name
    }
}

/// 排在某一页上的一件：图和名字在这页 text container 里的位置，字躲开的那条外形。
struct PlacedSpot {
    let spot: BookSpot
    let image: CGRect
    let caption: CGRect
    let path: UIBezierPath

    static let maxSize = CGSize(width: 80, height: 96)
    /// 字离外形多远。
    static let gap: CGFloat = 7
    static let captionGap: CGFloat = 2

    /// 放在这页 top 那一行旁边（放不下就往上挪）；right 是靠右。页太矮放不下就是 nil。
    static func place(_ spot: BookSpot, top: CGFloat, width: CGFloat, height: CGFloat, right: Bool, zh: Bool) -> PlacedSpot? {
        guard spot.size.width > 0, spot.size.height > 0 else { return nil }
        let scale = min(maxSize.width / spot.size.width, maxSize.height / spot.size.height)
        let w = (spot.size.width * scale).rounded(), h = (spot.size.height * scale).rounded()
        let font = BookStyle.spotCaption(zh)
        let captionHeight = ceil(font.lineHeight)
        let textWidth = ceil((spot.name as NSString).size(withAttributes: [.font: font]).width)
        let captionWidth = min(max(w, textWidth), width * 0.45)
        let total = h + captionGap + captionHeight
        guard total + 4 < height, w + gap * 2 < width * 0.6 else { return nil }
        let y = max(0, min(top, height - total - 4))
        let x = right ? width - w : 0
        let image = CGRect(x: x, y: y, width: w, height: h)
        let captionX = min(max(0, image.midX - captionWidth / 2), width - captionWidth)
        let caption = CGRect(x: captionX, y: y + h + captionGap, width: captionWidth, height: captionHeight)

        // 外形：每行取上下各一行里最宽的那段，免得锯齿；字停在外形外面 gap 的地方。
        let rows = spot.rows, n = max(rows.count, 1)
        func edge(_ i: Int) -> ClosedRange<Double>? {
            var lo = 1.0, hi = 0.0
            for k in max(0, i - 1)...min(n - 1, i + 1) where k < rows.count {
                if let row = rows[k] { lo = min(lo, row.lowerBound); hi = max(hi, row.upperBound) }
            }
            return lo > hi ? nil : lo...hi
        }
        let path = UIBezierPath()
        let bottom = caption.maxY + 4
        if right {
            path.move(to: CGPoint(x: width, y: y))
            for i in 0..<n {
                let e: ClosedRange<Double>? = rows.isEmpty ? 0.0...1.0 : edge(i)
                let ex = e.map { x + CGFloat($0.lowerBound) * w - gap } ?? width
                path.addLine(to: CGPoint(x: ex, y: y + CGFloat(i) * h / CGFloat(n)))
                path.addLine(to: CGPoint(x: ex, y: y + CGFloat(i + 1) * h / CGFloat(n)))
            }
            path.addLine(to: CGPoint(x: min(caption.minX, x) - gap, y: y + h))
            path.addLine(to: CGPoint(x: min(caption.minX, x) - gap, y: bottom))
            path.addLine(to: CGPoint(x: width, y: bottom))
        } else {
            path.move(to: CGPoint(x: 0, y: y))
            for i in 0..<n {
                let e: ClosedRange<Double>? = rows.isEmpty ? 0.0...1.0 : edge(i)
                let ex = e.map { x + CGFloat($0.upperBound) * w + gap } ?? 0
                path.addLine(to: CGPoint(x: ex, y: y + CGFloat(i) * h / CGFloat(n)))
                path.addLine(to: CGPoint(x: ex, y: y + CGFloat(i + 1) * h / CGFloat(n)))
            }
            path.addLine(to: CGPoint(x: max(caption.maxX, x + w) + gap, y: y + h))
            path.addLine(to: CGPoint(x: max(caption.maxX, x + w) + gap, y: bottom))
            path.addLine(to: CGPoint(x: 0, y: bottom))
        }
        path.close()
        return PlacedSpot(spot: spot, image: image, caption: caption, path: path)
    }
}

struct StoryBookView: UIViewControllerRepresentable {
    let story: Story
    let header: StoryBookHeader
    var spots: [BookSpot] = []
    var capital = CapitalStyle()
    /// 屏幕的安全区（刘海、底下的横条），书页的边框和字躲开它。
    let insets: UIEdgeInsets
    /// 正在读的段和这段读到几分之几；没在读是 -1。
    let readingPara: Int
    let readingFraction: Double
    /// 朗读停下来正在念的那条留言；没在念是 -1。
    var readingNote = -1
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
        controller.setSpeaking(readingNote)
    }

    private func update(_ controller: StoryBookController) {
        controller.onLongPress = onLongPress
        controller.onClose = onClose
        controller.onSettings = onSettings
        controller.configure(story: story, header: header, spots: spots, capital: capital, insets: insets)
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
    // 正文的字体、字号、行距跟着阅读设置；标题、页码这些照旧。
    static func title(_ zh: Bool) -> UIFont { zh ? ReadingFont.zh.font(27) : font("IM_FELL_English_Roman", 30) }
    static func body(_ zh: Bool) -> UIFont {
        let size = (zh ? 17.5 : 18.5) + ReadingFont.sizeStep(zh)
        return zh ? ReadingFont.zh.font(size) : font(ReadingFont.en.regular, size)
    }
    static func caption(_ zh: Bool) -> UIFont {
        zh ? ReadingFont.zh.font(13.5) : font(ReadingFont.en.italic, 14.5, italic: true)
    }
    static func meta(_ zh: Bool) -> UIFont { zh ? ReadingFont.zh.font(12.5) : font("IM_FELL_English_SC", 13.5) }
    /// 行和行之间多空多少。
    static func lineSpacing(_ zh: Bool) -> CGFloat {
        let steps: [CGFloat] = zh ? [5, 9, 14] : [3, 6, 10]
        return steps[min(max(ReadingFont.spacing, 0), 2)]
    }
    /// 小物件图下的名字。
    static func spotCaption(_ zh: Bool) -> UIFont { zh ? ReadingFont.zh.font(11.5) : font("EBGaramond-Italic", 12.5, italic: true) }
    /// 最后一页的「完」/ The End。
    static func theEnd(_ zh: Bool) -> UIFont { zh ? ReadingFont.zh.font(23) : font("EBGaramond-Italic", 25, italic: true) }
    static let fleuron = font("EBGaramond-Regular", 16)
    static let pageNumber = font("IM_FELL_English_Roman", 13)
    /// 页眉的书名。
    static func runningHead(_ zh: Bool) -> UIFont { zh ? ReadingFont.zh.font(11.5) : font("IM_FELL_English_SC", 12) }

    private static func font(_ name: String, _ size: CGFloat, italic: Bool = false) -> UIFont {
        if let font = UIFont(name: name, size: size) { return font }
        let base = italic ? UIFont.italicSystemFont(ofSize: size) : UIFont.systemFont(ofSize: size)
        return base.fontDescriptor.withDesign(.serif).map { UIFont(descriptor: $0, size: size) } ?? base
    }
}

/// 阅读设置里选的字体、字号、行距。
enum ReadingFont {
    static let enKey = "storyBookFontEn"
    static let zhKey = "storyBookFontZh"
    static let spacingKey = "storyBookSpacing"

    struct English {
        let regular: String
        let italic: String
    }

    static let english: [String: English] = [
        "garamond": English(regular: "EBGaramond-Regular", italic: "EBGaramond-Italic"),
        "iowan": English(regular: "IowanOldStyle-Roman", italic: "IowanOldStyle-Italic"),
        "charter": English(regular: "Charter-Roman", italic: "Charter-Italic"),
    ]
    static let chinese: [String: SystemFont] = [
        "song": SystemFont(name: "STSongti-SC-Regular", download: true),
        "kai": SystemFont(name: "STKaitiSC-Regular", download: true),
        "pingfang": SystemFont(name: "PingFangSC-Regular", download: false),
    ]

    static var en: English { english[UserDefaults.standard.string(forKey: enKey) ?? ""] ?? english["garamond"]! }
    static var zh: SystemFont { chinese[UserDefaults.standard.string(forKey: zhKey) ?? ""] ?? chinese["song"]! }
    /// 字号比默认大几号（-3…+5）。
    /// 每种字体各记各的字号（换字体时滑杆跳到那种字体自己的大小）。
    static func sizeKey(_ zh: Bool) -> String {
        let defaults = UserDefaults.standard
        let font = zh ? (defaults.string(forKey: zhKey) ?? "song") : (defaults.string(forKey: enKey) ?? "garamond")
        return "storyBookSize." + font
    }
    static func sizeStep(_ zh: Bool) -> CGFloat { CGFloat(UserDefaults.standard.integer(forKey: sizeKey(zh))) }
    /// 行距：0 紧凑、1 适中、2 宽松。
    static var spacing: Int { UserDefaults.standard.object(forKey: spacingKey) as? Int ?? 1 }
}

/// 中文字体：宋体、楷体是 iOS 自带但要用时才从苹果那里下载一次；下好之前先用系统字，下好了通知书重新排一遍。
struct SystemFont {
    let name: String
    let download: Bool
    private static var requested: Set<String> = []

    var ready: Bool { UIFont(name: name, size: 12) != nil }

    func font(_ size: CGFloat) -> UIFont { UIFont(name: name, size: size) ?? .systemFont(ofSize: size) }

    func request(_ done: @escaping () -> Void) {
        guard download, !ready, !Self.requested.contains(name) else { return }
        Self.requested.insert(name)
        let descriptor = CTFontDescriptorCreateWithAttributes([kCTFontNameAttribute: name] as CFDictionary)
        CTFontDescriptorMatchFontDescriptorsWithProgressHandler([descriptor] as CFArray, nil) { state, _ in
            if state == .didFinish { DispatchQueue.main.async(execute: done) }
            return true
        }
    }
}

extension UIColor {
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
    /// 停在哪个字：翻页时记下，重排（换字号、字体、行距）都回到有它的那页。
    /// 不用「重排前这一页的第一个字」，否则连着调几次会一页页往前漂。
    private var anchorCharacter = 0

    private var story: Story?
    private var storyID = ""
    private var paragraphs: [String] = []
    private var language = "zh"
    private var header = StoryBookHeader()
    private var spots: [BookSpot] = []
    private var notes: [StoryNote] = []
    private var speakingNote = -1
    private var noteBubble: UIHostingController<NoteBubble>?
    private var capitalStyle = CapitalStyle()
    private var insets = UIEdgeInsets.zero
    private var laidOutSize = CGSize.zero
    private var laidOutDark = false
    private var needsLayout = true

    private let storage = NSTextStorage()
    private let layout = NSLayoutManager()
    /// 每个自然段在 storage 里的范围（UTF-16）。第一段的第一个字放进了方框，不在 storage 里。
    private var paraRanges: [NSRange] = []
    /// 第一段的第一个字拿去放方框了（小物件按位置找字时要少算一个）。
    private var capitalTaken = false
    private var highlighted = -1
    private var readingPage = -1

    // 点中间叫出来的那些
    private let centerTap = UITapGestureRecognizer()
    private var chromeShown = false
    private let topBar = UIHostingController(rootView: BookTopBar(remaining: "", onClose: {}))
    private let menuButton = UIHostingController(rootView: BookMenuButton(open: false, onTap: {}))
    private let menuRows = UIHostingController(rootView: BookMenuRows(dark: false, awake: false, onStory: {}, onReading: {},
                                                                      onDark: {}, onAwake: {}))
    private var menuOpen = false
    private var topBarTop: NSLayoutConstraint?
    private var menuBottom: NSLayoutConstraint?

    // 悬浮球
    private let ballModel = ReadingBallModel()
    private lazy var ball = UIHostingController(rootView: ReadingBallOrb(model: ballModel))
    private lazy var panel = UIHostingController(rootView: ReadingBallPanel(model: ballModel))
    private var panelBeside: NSLayoutConstraint?
    private var ballLeading: NSLayoutConstraint?
    private var ballTrailing: NSLayoutConstraint?
    private var ballY: NSLayoutConstraint?
    private var ballDragOffset = CGPoint.zero

    private var dark: Bool { traitCollection.userInterfaceStyle == .dark }
    private var pagerDelegates: [ObjectIdentifier: UIGestureRecognizerDelegate] = [:]
    /// 手指正翻着的时候不自动翻（两边同时翻卷页会出错）。
    private var turning = false
    /// 点左右两边自己翻的那一下还在卷（卷完之前不再接着翻，也不让手指拖）。
    private var flipping = false
    /// 手指拖着正要翻到的那页（翻完或放手之前）。
    private var pendingPage: Int?

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = BookStyle.paper(dark)
        storage.addLayoutManager(layout)

        pager.dataSource = self
        pager.delegate = self
        // 试过双面（每页给一张纸的背面），iOS 26 上一设当前页就抛异常闪退，所以还是单面。
        pager.isDoubleSided = false
        addChild(pager)
        pager.view.frame = view.bounds
        pager.view.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        view.addSubview(pager.view)
        pager.didMove(toParent: self)
        // 点中间不翻页（留给叫出按钮）。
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
            controller.repaintForAppearance()
        }
    }

    override func viewDidLayoutSubviews() {
        super.viewDidLayoutSubviews()
        if view.bounds.size != laidOutSize || dark != laidOutDark { needsLayout = true }
        if needsLayout { paginate() }
    }

    func configure(story: Story, header: StoryBookHeader, spots: [BookSpot], capital: CapitalStyle, insets: UIEdgeInsets) {
        self.story = story
        ballModel.story = story
        let paragraphs = story.paragraphs
        if story.id != storyID || paragraphs != self.paragraphs || story.language != language {
            storyID = story.id
            self.paragraphs = paragraphs
            language = story.language
            current = 0
            anchorCharacter = 0
            readingPage = -1
            highlighted = -1
            needsLayout = true
        }
        if spots != self.spots {
            self.spots = spots
            needsLayout = true
        }
        if story.notes != notes {
            notes = story.notes
            closeNote(animated: false)
            needsLayout = true
        }
        if capital != capitalStyle {
            capitalStyle = capital
            needsLayout = true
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
        if zh && !ReadingFont.zh.ready {
            ReadingFont.zh.request { [weak self] in
                self?.needsLayout = true
                self?.view.setNeedsLayout()
            }
        }
        let anchor = anchorCharacter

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
        let lineHeight = BookStyle.body(zh).lineHeight + BookStyle.lineSpacing(zh)
        var firstHeight = geometry.text.height - headerSpace
        if firstHeight < lineHeight * 3 { firstHeight = 0 }
        // 首字（连藤）放得下才在第一页开始正文，放不下整页留给标题和版头。
        var capArt: CapitalArt?
        if let capital {
            let box = IlluminatedCapital.make(capital, style: capitalStyle, zh: zh, dark: dark, lineHeight: lineHeight).boxHeight
            if firstHeight > 0 && firstHeight < box + lineHeight { firstHeight = 0 }
            capArt = IlluminatedCapital.make(capital, style: capitalStyle, zh: zh, dark: dark, lineHeight: lineHeight,
                                             maxHeight: firstHeight > 0 ? firstHeight : geometry.text.height)
        }

        var made: [StoryPageController] = []
        var glyphEnd = 0
        var capPage = -1
        let total = layout.numberOfGlyphs
        let pending = spotAnchors()
        var nextSpot = 0
        repeat {
            let index = made.count
            let height = index == 0 ? firstHeight : geometry.text.height
            let container = NSTextContainer(size: CGSize(width: width, height: max(height, 1)))
            container.lineFragmentPadding = 0
            // 方框放在第一个有字的那页左上角，字绕着它排。
            if let capArt, capPage < 0, height > 0 {
                capPage = index
                container.exclusionPaths = capArt.exclusion
            }
            layout.addTextContainer(container)
            var range = layout.glyphRange(for: container)
            if range.length == 0 && index > 0 {
                layout.removeTextContainer(at: layout.textContainers.count - 1)
                break
            }
            // 小物件：第一页不放，一页最多一件。它那几个字落在这页（或在前面没放下）就放在那一行旁边，
            // 字绕开以后那几个字被挤到下一页了，就撤掉，留给下一页。
            var placed: PlacedSpot?
            if index > 0, nextSpot < pending.count, capPage != index {
                let (spot, character) = pending[nextSpot]
                let glyph = layout.glyphIndexForCharacter(at: min(character, max(storage.length - 1, 0)))
                if glyph < NSMaxRange(range) {
                    let top = glyph >= range.location ? layout.lineFragmentRect(forGlyphAt: glyph, effectiveRange: nil).minY : 0
                    if let spotPlace = PlacedSpot.place(spot, top: top, width: width, height: height,
                                                        right: nextSpot % 2 == 0, zh: zh) {
                        let before = container.exclusionPaths
                        container.exclusionPaths = before + [spotPlace.path]
                        range = layout.glyphRange(for: container)
                        if glyph < NSMaxRange(range) {
                            placed = spotPlace
                            nextSpot += 1
                        } else {
                            container.exclusionPaths = before
                            range = layout.glyphRange(for: container)
                        }
                    } else {
                        nextSpot += 1
                    }
                }
            }
            glyphEnd = NSMaxRange(range)
            let page = StoryPageController(
                index: index, container: container, layout: layout, geometry: geometry, dark: dark,
                header: index == 0 ? headerView : nil, headerSpace: index == 0 ? (firstHeight > 0 ? headerSpace : geometry.text.height) : 0,
                capital: index == capPage ? capArt : nil, zh: zh, spot: placed,
                runningHead: index > 0 ? header.title : nil)
            page.firstCharacter = range.length > 0 ? layout.characterIndexForGlyph(at: range.location) : 0
            page.onLongPress = { [weak self] index in self?.pressed(at: index) }
            page.onNote = { [weak self] number, rect in self?.showNote(number, at: rect) }
            page.speaking = speakingNote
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
        flipping = false
        pendingPage = nil
        pager.setViewControllers([pages[current]], direction: .forward, animated: false)
        updateChrome()
    }

    /// 把正文排进 storage；第一个字拿出来放方框，返回它（没有能放的就是 nil）。
    private func build() -> String? {
        let zh = language == "zh"
        let style = NSMutableParagraphStyle()
        style.lineSpacing = BookStyle.lineSpacing(zh)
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
        capitalTaken = capital != nil
        let text = NSMutableAttributedString()
        paraRanges = []
        for (i, paragraph) in texts.enumerated() {
            let start = text.length
            let marks = notes.filter { $0.para == i }.sorted { $0.at < $1.at }
            if marks.isEmpty {
                text.append(NSAttributedString(string: paragraph, attributes: attributes))
            } else {
                // 留言：服务器给的位置按 Unicode 字符数（Python 的算法），在那里放一个占位，星星盖在它上面。
                let scalars = Array(paragraph.unicodeScalars)
                let shift = i == 0 && capital != nil ? 1 : 0
                var from = 0
                for note in marks {
                    let at = min(max(note.at - shift, from), scalars.count)
                    text.append(NSAttributedString(string: Self.string(scalars[from..<at]), attributes: attributes))
                    text.append(BookStar.mark(note.index, zh: zh, attributes: attributes))
                    from = at
                }
                text.append(NSAttributedString(string: Self.string(scalars[from...]), attributes: attributes))
            }
            paraRanges.append(NSRange(location: start, length: text.length - start))
            if i < texts.count - 1 { text.append(NSAttributedString(string: "\n", attributes: attributes)) }
        }
        // 故事完了：一行花饰、「完」、一弯月亮。
        let end = NSMutableParagraphStyle()
        end.alignment = .center
        end.paragraphSpacingBefore = 18
        text.append(NSAttributedString(string: "\n❧ ✦ ☙", attributes: [
            .font: BookStyle.fleuron.withSize(15), .paragraphStyle: end, .foregroundColor: BookStyle.gold(dark), .kern: 6,
        ]))
        let word = NSMutableParagraphStyle()
        word.alignment = .center
        word.paragraphSpacingBefore = 4
        text.append(NSAttributedString(string: zh ? "\n完" : "\nThe End", attributes: [
            .font: BookStyle.theEnd(zh), .paragraphStyle: word, .foregroundColor: BookStyle.ink(dark), .kern: zh ? 8 : 0.5,
        ]))
        let moon = NSTextAttachment()
        moon.image = PaperDecor.moon(dark)
        moon.bounds = CGRect(origin: .zero, size: PaperDecor.moonSize)
        let moonLine = NSMutableAttributedString(string: "\n", attributes: [.paragraphStyle: word])
        moonLine.append(NSAttributedString(attachment: moon))
        moonLine.addAttribute(.paragraphStyle, value: word, range: NSRange(location: 0, length: moonLine.length))
        text.append(moonLine)
        storage.setAttributedString(text)
        return capital
    }

    private static func string(_ scalars: ArraySlice<Unicode.Scalar>) -> String {
        var view = String.UnicodeScalarView()
        view.append(contentsOf: scalars)
        return String(view)
    }

    /// 每件小物件落在 storage 里哪个字：先在它那段里找引的那几个字，找不到就按服务器给的位置。按先后排。
    private func spotAnchors() -> [(BookSpot, Int)] {
        let text = storage.string as NSString
        let found: [(BookSpot, Int)] = spots.compactMap { spot in
            guard paraRanges.indices.contains(spot.para) else { return nil }
            let para = paraRanges[spot.para]
            if !spot.quote.isEmpty {
                let hit = text.range(of: spot.quote, options: [.caseInsensitive], range: para)
                if hit.location != NSNotFound { return (spot, hit.location) }
            }
            let shift = spot.para == 0 && capitalTaken ? 1 : 0
            return (spot, para.location + min(max(0, spot.at - shift), max(para.length - 1, 0)))
        }
        return found.sorted { $0.1 < $1.1 }
    }

    private func page(containing character: Int) -> Int {
        guard storage.length > 0, let last = pages.indices.last else { return 0 }
        let glyph = layout.glyphIndexForCharacter(at: min(max(0, character), storage.length - 1))
        guard let container = layout.textContainer(forGlyphAt: glyph, effectiveRange: nil) else { return last }
        return pages.firstIndex { $0.container === container } ?? 0
    }

    // MARK: 留言

    func setSpeaking(_ note: Int) {
        guard note != speakingNote else { return }
        speakingNote = note
        pages.forEach { $0.speaking = note }
        if note >= 0 { closeNote() }
    }

    /// 点星星：从星星那里长出一张描金框的卡片，写着留言，能听。
    private func showNote(_ number: Int, at windowRect: CGRect) {
        closeNote(animated: false)
        guard let story, let note = notes.first(where: { $0.index == number }) else { return }
        setChrome(false)
        ballModel.expanded = false
        let rect = view.convert(windowRect, from: nil)
        let host = UIHostingController(rootView: NoteBubble(story: story, note: note, zh: language == "zh", dark: dark))
        host.view.backgroundColor = .clear
        addChild(host)
        view.addSubview(host.view)
        host.didMove(toParent: self)
        let width = min(NoteBubble.maxWidth, view.bounds.width - 24)
        let size = host.sizeThatFits(in: CGSize(width: width, height: .greatestFiniteMagnitude))
        let x = min(max(12, rect.midX - size.width / 2), view.bounds.width - 12 - size.width)
        let below = rect.maxY + 8 + size.height < view.bounds.height - max(insets.bottom, 14) - 12
        let y = below ? rect.maxY + 8 : rect.minY - 8 - size.height
        host.view.layer.anchorPoint = CGPoint(x: min(max((rect.midX - x) / max(size.width, 1), 0), 1), y: below ? 0 : 1)
        host.view.frame = CGRect(x: x, y: y, width: size.width, height: size.height)
        noteBubble = host
        if UIAccessibility.isReduceMotionEnabled {
            host.view.alpha = 0
            UIView.animate(withDuration: 0.18) { host.view.alpha = 1 }
        } else {
            host.view.alpha = 0
            host.view.transform = CGAffineTransform(scaleX: 0.92, y: 0.92)
            UIView.animate(springDuration: 0.34, bounce: 0.12) {
                host.view.alpha = 1
                host.view.transform = .identity
            }
        }
        UISelectionFeedbackGenerator().selectionChanged()
    }

    private func closeNote(animated: Bool = true) {
        guard let host = noteBubble else { return }
        noteBubble = nil
        if StoryPlayer.shared.lone?.story == storyID { StoryPlayer.shared.stopLone() }
        let remove = {
            host.willMove(toParent: nil)
            host.view.removeFromSuperview()
            host.removeFromParent()
        }
        guard animated else { remove(); return }
        UIView.animate(withDuration: 0.14, delay: 0, options: [.curveEaseOut]) {
            host.view.alpha = 0
            host.view.transform = CGAffineTransform(scaleX: 0.97, y: 0.97)
        } completion: { _ in remove() }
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
        if turning || flipping { readingPage = -1; return }
        let direction: UIPageViewController.NavigationDirection = page > current ? .forward : .reverse
        let animate = abs(page - current) == 1 && !UIAccessibility.isReduceMotionEnabled
        closeNote()
        current = page
        anchorCharacter = pages[page].firstCharacter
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
        setChrome(false)
        guard let para = paraRanges.firstIndex(where: { NSLocationInRange(character, $0) || NSMaxRange($0) == character })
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
        closeNote()
        turning = true
        pendingPage = (pendingViewControllers.first as? StoryPageController)?.index
    }

    func pageViewController(_ controller: UIPageViewController, didFinishAnimating finished: Bool,
                            previousViewControllers: [UIViewController], transitionCompleted completed: Bool) {
        if finished {
            turning = false
            pendingPage = nil
        }
        if completed, let page = controller.viewControllers?.first as? StoryPageController {
            current = page.index
            anchorCharacter = page.firstCharacter
            updateChrome()
            // 翻过一页，按钮收起来。
            setChrome(false)
        }
    }

    // MARK: 点中间

    func gestureRecognizer(_ gestureRecognizer: UIGestureRecognizer, shouldReceive touch: UITouch) -> Bool {
        if gestureRecognizer === centerTap {
            // 点在按钮、菜单、球上的，交给它们自己。
            guard let touched = touch.view else { return true }
            // 点星星归星星（开卡片），点卡片归卡片（播放）。
            if touched is BookStar || touched.superview is BookStar { return false }
            return ![topBar.view, menuButton.view, menuRows.view, ball.view, panel.view, noteBubble?.view]
                .contains { $0 != nil && touched.isDescendant(of: $0!) }
        }
        // 卷页自己的点按不用：它在第一页往前、最后一页往后（或上一页还没卷完就又点）会去要一页不存在的纸，
        // app 直接退出。点左右两边由 centerTap 自己翻（flip），先看清前后有没有页。
        if gestureRecognizer is UITapGestureRecognizer { return false }
        return pagerDelegates[ObjectIdentifier(gestureRecognizer)]?
            .gestureRecognizer?(gestureRecognizer, shouldReceive: touch) ?? true
    }

    /// 拖着翻之前看前后还有没有页：最后一页往后、第一页往前都不翻。上一页还在卷的时候，按卷之前和要卷到的两页里更靠边的那页算。
    func gestureRecognizerShouldBegin(_ gestureRecognizer: UIGestureRecognizer) -> Bool {
        if gestureRecognizer === centerTap { return true }
        if flipping { return false }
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
        let pending = pendingPage ?? current
        return forward ? max(current, pending) + 1 < pages.count : min(current, pending) > 0
    }

    func gestureRecognizer(_ gestureRecognizer: UIGestureRecognizer,
                           shouldRecognizeSimultaneouslyWith other: UIGestureRecognizer) -> Bool {
        if gestureRecognizer === centerTap { return true }
        return pagerDelegates[ObjectIdentifier(gestureRecognizer)]?
            .gestureRecognizer?(gestureRecognizer, shouldRecognizeSimultaneouslyWith: other) ?? false
    }

    /// 点这里叫出菜单、不翻页：中间一条（左右各留四分之一给翻页），再加整个上面三分之一。
    /// 翻页平常点的是左右两边偏中间的高度；手指拖着翻哪里都照样能翻。
    private func isMiddle(_ point: CGPoint) -> Bool {
        let w = view.bounds.width
        let h = view.bounds.height
        return (point.x > w * 0.25 && point.x < w * 0.75) || point.y < h / 3
    }

    @objc private func tapped(_ gesture: UITapGestureRecognizer) {
        if noteBubble != nil {
            closeNote()
            return
        }
        let point = gesture.location(in: view)
        if !isMiddle(point) {
            // 按钮出来的时候照样能翻，翻完按钮收起。
            flip(forward: point.x > view.bounds.midX)
            if chromeShown { setChrome(false) }
        } else if chromeShown {
            setChrome(false)
        } else {
            setChrome(true)
        }
        ballModel.expanded = false
    }

    /// 点左右两边翻一页。第一页往前、最后一页往后、正在卷的时候都不动。
    private func flip(forward: Bool) {
        guard !turning, !flipping else { return }
        closeNote()
        let target = current + (forward ? 1 : -1)
        guard pages.indices.contains(target) else { return }
        current = target
        anchorCharacter = pages[target].firstCharacter
        let animate = !UIAccessibility.isReduceMotionEnabled
        flipping = animate
        pager.setViewControllers([pages[target]], direction: forward ? .forward : .reverse, animated: animate) { [weak self] _ in
            self?.flipping = false
        }
        updateChrome()
    }

    private func setUpChrome() {
        for host in [topBar, menuButton, menuRows] as [UIViewController] {
            addChild(host)
            host.view.backgroundColor = .clear
            host.view.translatesAutoresizingMaskIntoConstraints = false
            host.view.alpha = 0
            host.view.isUserInteractionEnabled = false
            view.addSubview(host.view)
            host.didMove(toParent: self)
        }
        menuButton.sizingOptions = .intrinsicContentSize
        menuRows.sizingOptions = .intrinsicContentSize
        let top = topBar.view.topAnchor.constraint(equalTo: view.topAnchor, constant: insets.top)
        let bottom = menuButton.view.bottomAnchor.constraint(equalTo: view.bottomAnchor, constant: -(max(insets.bottom, 12) + 6))
        topBarTop = top
        menuBottom = bottom
        NSLayoutConstraint.activate([
            topBar.view.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            topBar.view.trailingAnchor.constraint(equalTo: view.trailingAnchor),
            top,
            topBar.view.heightAnchor.constraint(equalToConstant: 56),
            menuButton.view.trailingAnchor.constraint(equalTo: view.trailingAnchor, constant: -16),
            bottom,
            menuRows.view.trailingAnchor.constraint(equalTo: menuButton.view.trailingAnchor),
            menuRows.view.bottomAnchor.constraint(equalTo: menuButton.view.topAnchor, constant: -10),
        ])
        updateMenuRows()
        setMenu(false, animated: false)
    }

    /// 右下角的菜单：几行从按钮那里往上长出来，收的时候原路回去，收得比开快。
    private func setMenu(_ open: Bool, animated: Bool = true) {
        menuOpen = open
        menuButton.rootView = BookMenuButton(open: open, onTap: { [weak self] in
            guard let self else { return }
            self.setMenu(!self.menuOpen)
        })
        menuRows.view.isUserInteractionEnabled = open
        Reveal.set(menuRows.view, shown: open, offset: CGPoint(x: 10, y: 16), animated: animated)
    }

    private func setChrome(_ shown: Bool) {
        guard shown != chromeShown else { return }
        chromeShown = shown
        if !shown { setMenu(false) }
        updateChrome()
        for host in [topBar.view, menuButton.view] {
            host?.isUserInteractionEnabled = shown
        }
        let animate = { [self] in
            topBar.view.alpha = shown ? 1 : 0
            menuButton.view.alpha = shown ? 1 : 0
        }
        if UIAccessibility.isReduceMotionEnabled { animate() } else {
            UIView.animate(withDuration: shown ? 0.22 : 0.16, delay: 0, options: [.curveEaseOut, .allowUserInteraction],
                           animations: animate)
        }
    }

    private func updateMenuRows() {
        menuRows.rootView = BookMenuRows(
            dark: dark,
            awake: UserDefaults.standard.bool(forKey: ReadingSettingsSheet.awakeKey),
            onStory: { [weak self] in
                self?.setChrome(false)
                self?.onSettings?()
            },
            onReading: { [weak self] in
                self?.setChrome(false)
                self?.showReadingSettings()
            },
            onDark: { [weak self] in
                guard let self else { return }
                // 点一下换成另一种，之后这本书就不跟系统了。换色由外面的 SwiftUI 那层接手（见 BedtimeStory）。
                UserDefaults.standard.set(self.dark ? "light" : "dark", forKey: ReadingSettingsSheet.appearanceKey)
            },
            onAwake: { [weak self] in
                let defaults = UserDefaults.standard
                defaults.set(!defaults.bool(forKey: ReadingSettingsSheet.awakeKey), forKey: ReadingSettingsSheet.awakeKey)
                self?.applyAwake()
                self?.updateMenuRows()
            })
    }

    /// 日 / 夜换了：纸用淡入淡出换色，书页按新颜色重排。
    /// 不在这里设 overrideUserInterfaceStyle：外层 SwiftUI 会把 app 的明暗压在上面，设了也不生效。
    private func repaintForAppearance() {
        let change = {
            self.view.backgroundColor = BookStyle.paper(self.dark)
            self.needsLayout = true
            self.view.setNeedsLayout()
            self.view.layoutIfNeeded()
        }
        if UIAccessibility.isReduceMotionEnabled || view.window == nil { change() } else {
            UIView.transition(with: view, duration: 0.3, options: [.transitionCrossDissolve, .allowUserInteraction],
                              animations: change)
        }
        updateMenuRows()
    }

    /// 屏幕常亮：开着的时候看书不自动熄屏，离开这本书就恢复。
    private func applyAwake() {
        UIApplication.shared.isIdleTimerDisabled = view.window != nil
            && UserDefaults.standard.bool(forKey: ReadingSettingsSheet.awakeKey)
    }

    override func viewWillAppear(_ animated: Bool) {
        super.viewWillAppear(animated)
        // 书上有自己的球：外面那个浮着的先藏起来，位置照它挪过的放。
        if !bookCounted {
            bookCounted = true
            FloatingReading.shared.bookAppeared()
        }
        syncBallPosition()
    }

    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)
        applyAwake()
    }

    override func viewWillDisappear(_ animated: Bool) {
        super.viewWillDisappear(animated)
        UIApplication.shared.isIdleTimerDisabled = false
        // 离开书（退出去，或者推进本篇设置）：外面那个球接着浮。半页的阅读设置盖上来不算。
        if bookCounted {
            bookCounted = false
            FloatingReading.shared.bookDisappeared()
        }
    }

    private var bookCounted = false

    /// 外面浮着的球挪过：回到书时书上的球也在那儿。
    private func syncBallPosition() {
        let defaults = UserDefaults.standard
        let right = defaults.object(forKey: "storyBallRight") as? Bool ?? true
        ballModel.yFraction = defaults.object(forKey: "storyBallY") as? Double ?? 0.72
        if right != ballModel.right {
            ballModel.right = right
            ballLeading?.isActive = false
            ballTrailing?.isActive = false
            ballLeading?.constant = 10
            (right ? ballTrailing : ballLeading)?.isActive = true
            placePanel()
        }
        view.setNeedsLayout()
    }

    private func showReadingSettings() {
        let sheet = UIHostingController(rootView: ReadingSettingsSheet(zh: language == "zh", onChange: { [weak self] in
            self?.needsLayout = true
            self?.view.setNeedsLayout()
        }))
        sheet.overrideUserInterfaceStyle = traitCollection.userInterfaceStyle
        sheet.view.backgroundColor = BookStyle.paper(traitCollection.userInterfaceStyle == .dark)
        if let controller = sheet.sheetPresentationController {
            controller.detents = [.medium(), .large()]
            controller.prefersGrabberVisible = true
        }
        present(sheet, animated: true)
    }

    private func updateChrome() {
        let left = max(0, pages.count - 1 - current)
        topBar.rootView = BookTopBar(remaining: left == 0 ? "Last page" : left == 1 ? "1 page left" : "\(left) pages left",
                                     onClose: { [weak self] in self?.onClose?() })
    }

    // MARK: 悬浮球

    private func setUpBall() {
        for host in [ball, panel] as [UIViewController] {
            addChild(host)
            host.view.backgroundColor = .clear
            host.view.translatesAutoresizingMaskIntoConstraints = false
            view.addSubview(host.view)
            host.didMove(toParent: self)
        }
        ball.sizingOptions = .intrinsicContentSize
        panel.sizingOptions = .intrinsicContentSize
        panel.view.alpha = 0
        panel.view.isUserInteractionEnabled = false

        let defaults = UserDefaults.standard
        let right = defaults.object(forKey: "storyBallRight") as? Bool ?? true
        let y = defaults.object(forKey: "storyBallY") as? Double ?? 0.72
        ballLeading = ball.view.leadingAnchor.constraint(equalTo: view.leadingAnchor, constant: 10)
        ballTrailing = ball.view.trailingAnchor.constraint(equalTo: view.trailingAnchor, constant: -18)
        ballY = ball.view.centerYAnchor.constraint(equalTo: view.topAnchor, constant: 0)
        ballY?.isActive = true
        panel.view.centerYAnchor.constraint(equalTo: ball.view.centerYAnchor).isActive = true
        ballModel.right = right
        (right ? ballTrailing : ballLeading)?.isActive = true
        placePanel()
        ballModel.yFraction = y
        ballModel.onExpand = { [weak self] open in self?.setPanel(open) }

        let pan = UIPanGestureRecognizer(target: self, action: #selector(draggedBall(_:)))
        ball.view.addGestureRecognizer(pan)
    }

    /// 播放条放在球朝屏幕中间的那一边。
    private func placePanel() {
        panelBeside?.isActive = false
        panelBeside = ballModel.right
            ? panel.view.trailingAnchor.constraint(equalTo: ball.view.leadingAnchor, constant: -8)
            : panel.view.leadingAnchor.constraint(equalTo: ball.view.trailingAnchor, constant: 8)
        panelBeside?.isActive = true
    }

    /// 播放条从球那边长出来：球不动，条淡入、从球的方向挪过来一点；收回去走原路，比出来快。
    private func setPanel(_ open: Bool) {
        panel.view.isUserInteractionEnabled = open
        Reveal.set(panel.view, shown: open, offset: CGPoint(x: ballModel.right ? 18 : -18, y: 0))
    }

    override func viewWillLayoutSubviews() {
        super.viewWillLayoutSubviews()
        if ballDragOffset == .zero { ballY?.constant = clampedBallY(ballModel.yFraction * view.bounds.height) }
    }

    private func clampedBallY(_ y: CGFloat) -> CGFloat {
        let top = insets.top + 92  // 帽子高出球 38，别碰到右上角的 ✕
        let bottom = view.bounds.height - insets.bottom - 50
        return min(max(y, top), max(top, bottom))
    }

    @objc private func draggedBall(_ gesture: UIPanGestureRecognizer) {
        guard let ballView = ball.view else { return }
        let point = gesture.location(in: view)
        switch gesture.state {
        case .began:
            ballModel.expanded = false
            // 记住按在球的哪儿，拖的时候球跟着手指，不会一下跳到手指正中。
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
            // 松手：按甩出去的速度估一个落点，贴到离落点近的那一边，速度接着带进回弹里。
            let velocity = gesture.velocity(in: view)
            let projected = ballView.center.x + Reveal.project(velocity.x)
            let right = projected > view.bounds.width / 2
            let y = clampedBallY((ballY?.constant ?? 0) + Reveal.project(velocity.y) * 0.35)
            ballDragOffset = .zero
            ballModel.right = right
            ballModel.yFraction = y / max(view.bounds.height, 1)
            UserDefaults.standard.set(right, forKey: "storyBallRight")
            UserDefaults.standard.set(ballModel.yFraction, forKey: "storyBallY")
            let targetX = right ? view.bounds.width - 10 - ballView.bounds.width / 2 : 10 + ballView.bounds.width / 2
            let distance = targetX - ballView.center.x
            let springVelocity = abs(distance) > 1 ? velocity.x / distance : 0
            ballLeading?.isActive = false
            ballLeading?.constant = 10
            (right ? ballTrailing : ballLeading)?.isActive = true
            ballY?.constant = y
            placePanel()
            let settle = { self.view.layoutIfNeeded() }
            if UIAccessibility.isReduceMotionEnabled { settle() } else {
                UIView.animate(springDuration: 0.42, bounce: 0.12, initialSpringVelocity: min(max(springVelocity, -8), 8),
                               delay: 0, options: [.allowUserInteraction], animations: settle)
            }
        }
    }
}

/// 出现、收起的统一做法：出来用不回弹的弹簧（damping 1，约 0.38 秒），收回去 0.18 秒 ease-out；
/// 从触发它的那边挪过来一点、稍微小一点开始。减弱动态效果时只淡入淡出。
enum Reveal {
    static func set(_ view: UIView, shown: Bool, offset: CGPoint, animated: Bool = true) {
        let hidden = CGAffineTransform(translationX: offset.x, y: offset.y).scaledBy(x: 0.95, y: 0.95)
        let reduce = UIAccessibility.isReduceMotionEnabled
        if shown && view.alpha < 0.01 { view.transform = reduce ? .identity : hidden }
        let changes = {
            view.alpha = shown ? 1 : 0
            view.transform = shown || reduce ? .identity : hidden
        }
        guard animated else { changes(); return }
        if reduce {
            UIView.animate(withDuration: 0.18, delay: 0, options: [.allowUserInteraction, .beginFromCurrentState],
                           animations: changes)
        } else if shown {
            UIView.animate(springDuration: 0.38, bounce: 0, initialSpringVelocity: 0, delay: 0,
                           options: [.allowUserInteraction, .beginFromCurrentState], animations: changes)
        } else {
            UIView.animate(withDuration: 0.18, delay: 0, options: [.curveEaseOut, .allowUserInteraction, .beginFromCurrentState],
                           animations: changes)
        }
    }

    /// 甩出去会滑多远（跟系统滚动减速一样的算法）。
    static func project(_ velocity: CGFloat, deceleration: CGFloat = 0.998) -> CGFloat {
        velocity / 1000 * deceleration / (1 - deceleration)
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
        // 上面留出页眉那一行。
        text = frame.inset(by: UIEdgeInsets(top: 34, left: 24, bottom: 44, right: 24))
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
    /// 点了第几条留言的星星（星星在窗口里的位置）。
    var onNote: ((Int, CGRect) -> Void)?
    /// 朗读停下来正在念的那条留言：它的星星亮着。
    var speaking = -1 {
        didSet { stars.forEach { $0.value.speaking = $0.key == speaking } }
    }
    private var stars: [Int: BookStar] = [:]

    private let layout: NSLayoutManager
    private let geometry: PageGeometry
    private let dark: Bool
    private let header: UIView?
    private let headerSpace: CGFloat
    private let capital: CapitalArt?
    private let zh: Bool
    private let spot: PlacedSpot?
    private let runningHead: String?
    private var textView: UITextView?

    init(index: Int, container: NSTextContainer, layout: NSLayoutManager, geometry: PageGeometry, dark: Bool,
         header: UIView?, headerSpace: CGFloat, capital: CapitalArt?, zh: Bool, spot: PlacedSpot? = nil,
         runningHead: String? = nil) {
        self.index = index
        self.container = container
        self.layout = layout
        self.geometry = geometry
        self.dark = dark
        self.header = header
        self.headerSpace = headerSpace
        self.capital = capital
        self.zh = zh
        self.spot = spot
        self.runningHead = runningHead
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

        if let capital {
            let image = UIImageView(image: capital.image)
            image.frame = CGRect(origin: CGPoint(x: 0, y: CapitalArt.top), size: capital.size)
            image.isAccessibilityElement = false
            text.addSubview(image)
        }
        if let spot {
            let image = UIImageView(image: dark ? spot.spot.night : spot.spot.day)
            image.frame = spot.image
            image.contentMode = .scaleAspectFit
            image.isAccessibilityElement = true
            image.accessibilityLabel = spot.spot.name
            text.addSubview(image)
            let caption = UILabel(frame: spot.caption)
            caption.text = spot.spot.name
            caption.font = BookStyle.spotCaption(zh)
            caption.textColor = BookStyle.meta(dark)
            caption.textAlignment = .center
            caption.adjustsFontSizeToFitWidth = true
            caption.minimumScaleFactor = 0.8
            caption.isAccessibilityElement = false
            text.addSubview(caption)
        }

        addStars(to: text)

        let press = UILongPressGestureRecognizer(target: self, action: #selector(longPressed(_:)))
        press.minimumPressDuration = 0.52
        press.allowableMovement = 10
        text.addGestureRecognizer(press)

        // 页码两边一对花：❧ 3 ☙
        let number = UILabel()
        let ornament: [NSAttributedString.Key: Any] = [.font: BookStyle.fleuron.withSize(13), .foregroundColor: BookStyle.gold(dark)]
        let digits = NSMutableAttributedString(string: "❧", attributes: ornament)
        digits.append(NSAttributedString(string: "  \(index + 1)  ", attributes: [
            .font: BookStyle.pageNumber, .foregroundColor: BookStyle.meta(dark) as UIColor,
        ]))
        digits.append(NSAttributedString(string: "☙", attributes: ornament))
        number.attributedText = digits
        number.textAlignment = .center
        number.isAccessibilityElement = false
        number.frame = CGRect(x: geometry.frame.minX, y: geometry.frame.maxY - 30, width: geometry.frame.width, height: 16)
        view.addSubview(number)

        if let runningHead, !runningHead.isEmpty { addRunningHead(runningHead) }
    }

    /// 这页上的留言：占位那个字在哪，星星就放在哪。
    private func addStars(to text: UITextView) {
        guard let storage = layout.textStorage else { return }
        let glyphs = layout.glyphRange(for: container)
        guard glyphs.length > 0 else { return }
        let characters = layout.characterRange(forGlyphRange: glyphs, actualGlyphRange: nil)
        var order = 0
        storage.enumerateAttribute(.bookNote, in: characters) { value, range, _ in
            guard let number = value as? Int else { return }
            let rect = layout.boundingRect(forGlyphRange: layout.glyphRange(forCharacterRange: range, actualCharacterRange: nil),
                                           in: container)
            let star = BookStar(zh: zh, dark: dark, delay: Double(order) * 1.7)
            order += 1
            star.center = CGPoint(x: rect.midX, y: rect.midY)
            star.speaking = number == speaking
            star.onTap = { [weak self, weak star] in
                guard let star else { return }
                self?.onNote?(number, star.convert(star.bounds, to: nil))
            }
            text.addSubview(star)
            stars[number] = star
        }
    }

    /// 页眉：第二页起顶上一行小字写书名，两边各一道短金线（避开四角的卷草）。
    private func addRunningHead(_ title: String) {
        let frame = geometry.frame
        let label = UILabel()
        label.attributedText = NSAttributedString(string: zh ? title : title.uppercased(), attributes: [
            .font: BookStyle.runningHead(zh), .foregroundColor: BookStyle.meta(dark) as UIColor, .kern: zh ? 3 : 1.6,
        ])
        label.lineBreakMode = .byTruncatingTail
        label.isAccessibilityElement = false
        let rule: CGFloat = 18, gap: CGFloat = 8, corner: CGFloat = 46
        let room = frame.width - corner * 2 - (rule + gap) * 2
        let size = label.sizeThatFits(CGSize(width: room, height: 20))
        let width = min(ceil(size.width), room)
        let y = frame.minY + 11
        label.frame = CGRect(x: frame.midX - width / 2, y: y, width: width, height: ceil(size.height))
        view.addSubview(label)
        let gold = BookStyle.gold(dark).withAlphaComponent(0.7)
        for x in [label.frame.minX - gap - rule, label.frame.maxX + gap] {
            let line = UIView(frame: CGRect(x: x, y: label.frame.midY, width: rule, height: 0.6))
            line.backgroundColor = gold
            view.addSubview(line)
        }
    }

    private func drawPaper() {
        PaperDecor.draw(on: view.layer, geometry: geometry, dark: dark, back: false)
    }

    /// 一个角的卷草（46×46，原点在角上）。
    static let flourish: CGPath = {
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

    static let flourishDots: CGPath = UIBezierPath(ovalIn: CGRect(x: 12.2, y: 12.2, width: 3.6, height: 3.6)).cgPath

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
            art.accessibilityLabel = "Headpiece"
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

/// 纸上的装饰：书页和背面共用。
enum PaperDecor {
    static let moonSize = CGSize(width: 120, height: 62)

    /// 最后一页的一弯月亮：金线画的月牙、两颗小星星、左右两道短线和两个点（照 2026-12-27 的草图）。
    static func moon(_ dark: Bool) -> UIImage {
        let gold = BookStyle.gold(dark)
        return UIGraphicsImageRenderer(size: moonSize).image { _ in
            gold.setStroke()
            gold.setFill()
            let line = UIBezierPath()
            line.lineWidth = 1.1
            line.lineCapStyle = .round
            line.lineJoinStyle = .round
            // 月牙：外弧（半径 22）和里弧接起来
            line.move(to: CGPoint(x: 52, y: 10))
            line.addArc(withCenter: CGPoint(x: 53.527, y: 31.947), radius: 22, startAngle: -1.6403, endAngle: 0.3748,
                        clockwise: false)
            line.addArc(withCenter: CGPoint(x: 63, y: 25), radius: 18.601, startAngle: 0.9380, endAngle: -2.2035,
                        clockwise: true)
            line.close()
            // 闭着的眼睛和嘴角
            line.move(to: CGPoint(x: 50, y: 30)); line.addQuadCurve(to: CGPoint(x: 54, y: 30), controlPoint: CGPoint(x: 52, y: 32))
            line.move(to: CGPoint(x: 58, y: 37)); line.addQuadCurve(to: CGPoint(x: 51, y: 38), controlPoint: CGPoint(x: 55, y: 40))
            // 两边的短线和小弯
            for (a, b) in [(18.0, 34.0), (86.0, 102.0)] {
                line.move(to: CGPoint(x: a, y: 30)); line.addLine(to: CGPoint(x: b, y: 30))
            }
            for x in [34.0, 78.0] {
                line.move(to: CGPoint(x: x, y: 30)); line.addQuadCurve(to: CGPoint(x: x + 8, y: 30), controlPoint: CGPoint(x: x + 4, y: 25))
            }
            // 两颗四角星
            for (cx, cy, k) in [(84.0, 10.0, 1.0), (96.0, 20.0, 0.667)] {
                let steps: [(Double, Double)] = [(1.2, 3), (3, 1.2), (-3, 1.2), (-1.2, 3), (-1.2, -3), (-3, -1.2), (3, -1.2)]
                var point = CGPoint(x: cx, y: cy)
                line.move(to: point)
                for (dx, dy) in steps {
                    point = CGPoint(x: point.x + dx * k, y: point.y + dy * k)
                    line.addLine(to: point)
                }
                line.close()
            }
            line.stroke()
            for x in [12.0, 108.0] {
                UIBezierPath(ovalIn: CGRect(x: x - 1.6, y: 30 - 1.6, width: 3.2, height: 3.2)).fill()
            }
        }
    }

    /// 四周微暗、装订处一道阴影（阅读设置里能关）、两道金线、四角卷草。背面装订处在右边。
    static func draw(on layer: CALayer, geometry: PageGeometry, dark: Bool, back: Bool) {
        let defaults = UserDefaults.standard
        let bounds = CGRect(origin: .zero, size: geometry.size)
        let edge = BookStyle.edge(dark).cgColor
        let vignette = CAGradientLayer()
        vignette.type = .radial
        vignette.frame = bounds
        vignette.colors = [UIColor.clear.cgColor, UIColor.clear.cgColor, edge]
        vignette.locations = [0, 0.62, 1]
        vignette.startPoint = CGPoint(x: 0.55, y: 0.5)
        vignette.endPoint = CGPoint(x: 1.15, y: 1.02)
        if defaults.object(forKey: ReadingSettingsSheet.vignetteKey) as? Bool ?? true { layer.addSublayer(vignette) }

        let gutter = CAGradientLayer()
        let gutterWidth = bounds.width * 0.08
        gutter.frame = CGRect(x: back ? bounds.width - gutterWidth : 0, y: 0, width: gutterWidth, height: bounds.height)
        gutter.colors = back ? [UIColor.clear.cgColor, edge] : [edge, UIColor.clear.cgColor]
        gutter.startPoint = CGPoint(x: 0, y: 0.5)
        gutter.endPoint = CGPoint(x: 1, y: 0.5)
        if defaults.object(forKey: ReadingSettingsSheet.gutterKey) as? Bool ?? true { layer.addSublayer(gutter) }

        let gold = BookStyle.gold(dark)
        let frame = geometry.frame
        for (rect, alpha) in [(frame, 0.55), (frame.insetBy(dx: 5, dy: 5), 0.35)] {
            let line = CAShapeLayer()
            line.path = UIBezierPath(rect: rect).cgPath
            line.fillColor = nil
            line.strokeColor = gold.withAlphaComponent(alpha).cgColor
            line.lineWidth = 1
            layer.addSublayer(line)
        }
        let corners: [(CGPoint, CGFloat, CGFloat)] = [
            (CGPoint(x: frame.minX - 6, y: frame.minY - 6), 1, 1),
            (CGPoint(x: frame.maxX + 6, y: frame.minY - 6), -1, 1),
            (CGPoint(x: frame.minX - 6, y: frame.maxY + 6), 1, -1),
            (CGPoint(x: frame.maxX + 6, y: frame.maxY + 6), -1, -1),
        ]
        for (origin, sx, sy) in corners {
            let flourish = CAShapeLayer()
            flourish.path = StoryPageController.flourish
            flourish.fillColor = nil
            flourish.strokeColor = gold.cgColor
            flourish.lineWidth = 1.2
            flourish.lineCap = .round
            flourish.setAffineTransform(CGAffineTransform(translationX: origin.x, y: origin.y).scaledBy(x: sx, y: sy))
            layer.addSublayer(flourish)
            let dots = CAShapeLayer()
            dots.path = StoryPageController.flourishDots
            dots.fillColor = gold.cgColor
            dots.setAffineTransform(flourish.affineTransform())
            layer.addSublayer(dots)
        }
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
                .background(BookGlass(shape: Capsule()))
            HStack {
                Spacer()
                Button(action: onClose) {
                    Image(systemName: "xmark")
                        .font(.system(size: 16, weight: .semibold))
                        .foregroundStyle(Theme.text)
                        .frame(width: 44, height: 44)
                        .background(BookGlass(shape: Circle()))
                }
                .buttonStyle(SoftPressStyle())
                .accessibilityLabel("Close")
            }
            .padding(.horizontal, 16)
        }
    }
}

/// 按下去轻轻缩一点，用不回弹的弹簧，按住和松开都跟着手指。
struct SoftPressStyle: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .scaleEffect(configuration.isPressed ? 0.95 : 1)
            .animation(.spring(response: 0.28, dampingFraction: 1), value: configuration.isPressed)
    }
}

/// 右下角的菜单按钮。
struct BookMenuButton: View {
    let open: Bool
    let onTap: () -> Void

    var body: some View {
        Button(action: onTap) {
            Image(systemName: open ? "xmark" : "line.3.horizontal")
                .font(.system(size: 17, weight: .semibold))
                .foregroundStyle(Theme.text)
                .contentTransition(.symbolEffect(.replace))
                .frame(width: 48, height: 48)
                .background(BookGlass(shape: Circle()))
        }
        .buttonStyle(SoftPressStyle())
        .accessibilityLabel(open ? "Close menu" : "Menu")
    }
}

/// 菜单展开的几行：本篇设置（这篇故事的版头、带了什么、删掉），阅读设置（怎么看：阴影，以后字体字号）。
struct BookMenuRows: View {
    let dark: Bool
    let awake: Bool
    let onStory: () -> Void
    let onReading: () -> Void
    let onDark: () -> Void
    let onAwake: () -> Void

    var body: some View {
        VStack(alignment: .trailing, spacing: 8) {
            row("This Story", icon: "book.closed", action: onStory)
            row("Reading", icon: "textformat.size", action: onReading)
            // 两个随手按的：日 / 夜，屏幕常亮。
            HStack(spacing: 8) {
                quick(dark ? "moon.fill" : "sun.max", on: false, label: dark ? "Day" : "Night", action: onDark)
                quick(awake ? "lightbulb.fill" : "lightbulb", on: awake, label: awake ? "Let screen sleep" : "Keep screen on", action: onAwake)
            }
        }
    }

    private func quick(_ icon: String, on: Bool, label: String, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Image(systemName: icon)
                .font(.system(size: 18))
                .foregroundStyle(on ? Theme.accent : Theme.text)
                .contentTransition(.symbolEffect(.replace))
                .frame(width: 106, height: 50)
                .background(BookGlass(shape: Capsule()))
        }
        .buttonStyle(SoftPressStyle())
        .accessibilityLabel(label)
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
            .frame(width: 220, height: 50)
            .background(BookGlass(shape: Capsule()))
        }
        .buttonStyle(SoftPressStyle())
    }
}

/// 阅读设置：怎么看这本书。以后字体、字号也放这里。
struct ReadingSettingsSheet: View {
    static let gutterKey = "storyBookGutter"
    static let vignetteKey = "storyBookVignette"
    static let appearanceKey = "storyBookAppearance"
    static let awakeKey = "storyBookAwake"
    @AppStorage(ReadingFont.enKey) private var fontEn = "garamond"
    @AppStorage(ReadingFont.zhKey) private var fontZh = "song"
    @State private var size = 0
    @AppStorage(ReadingFont.spacingKey) private var spacing = 1
    @AppStorage(ReadingSettingsSheet.gutterKey) private var gutter = true
    @AppStorage(ReadingSettingsSheet.vignetteKey) private var vignette = true
    @AppStorage(BookGlassLevel.key) private var glass = BookGlassLevel.standard
    @AppStorage(StoryPlayer.notesAloudKey) private var notesAloud = true
    /// 这篇是中文还是英文：字号滑杆管的是这篇正在用的那种字体。
    let zh: Bool
    let onChange: () -> Void

    @Environment(\.colorScheme) private var scheme

    private static let glassNames = ["Off", "Faint", "Light", "Medium", "Heavy"]

    var body: some View {
        let c = scheme.book
        ScrollView {
            VStack(alignment: .leading, spacing: 0) {
                Text("Reading")
                    .font(BookFont.title(28))
                    .frame(maxWidth: .infinity)
                BookDivider().padding(.top, 14).padding(.bottom, 22)
                BookField(label: "English") {
                    BookChoices(options: [("garamond", "Garamond"), ("iowan", "Iowan"), ("charter", "Charter")],
                                selected: fontEn) { fontEn = $0 }
                }
                BookField(label: "Chinese") {
                    BookChoices(options: [("song", "Song"), ("kai", "Kai"), ("pingfang", "PingFang")],
                                selected: fontZh) { fontZh = $0 }
                }
                BookField(label: "Size", stacked: true) {
                    HStack(spacing: 14) {
                        Text("A").font(BookFont.title(14)).accessibilityHidden(true)
                        BookStepSlider(range: -3...5, value: size) { step in
                            size = step
                            UserDefaults.standard.set(step, forKey: ReadingFont.sizeKey(zh))
                            onChange()
                        }
                        Text("A").font(BookFont.title(22)).accessibilityHidden(true)
                    }
                }
                BookField(label: "Line spacing") {
                    BookChoices(options: [(0, "Tight"), (1, "Medium"), (2, "Loose")], selected: spacing) { spacing = $0 }
                }
                BookField(label: "Button glass") {
                    BookPicker(options: BookGlassLevel.options.map { ($0.0, Self.glassNames[min($0.0, 4)]) },
                               selected: glass) { glass = $0 }
                }
                BookTickRow(title: "Gutter shadow", on: gutter) { gutter.toggle() }
                BookTickRow(title: "Edge shadow", on: vignette) { vignette.toggle() }
                BookTickRow(title: "Read marginalia aloud", on: notesAloud) { notesAloud.toggle() }
            }
            .foregroundStyle(c.ink)
            .tint(c.gold)
            .padding(.horizontal, 30)
            .padding(.top, 30)
            .padding(.bottom, 24)
        }
        .background(BookPaper().ignoresSafeArea())
        .onChange(of: gutter) { onChange() }
        .onChange(of: vignette) { onChange() }
        .onAppear { size = UserDefaults.standard.integer(forKey: ReadingFont.sizeKey(zh)) }
        .onChange(of: fontEn) { fontChanged() }
        .onChange(of: fontZh) { fontChanged() }
        .onChange(of: spacing) { onChange() }
    }

    private func fontChanged() {
        size = UserDefaults.standard.integer(forKey: ReadingFont.sizeKey(zh))
        onChange()
    }
}

// MARK: - 悬浮球

final class ReadingBallModel: ObservableObject {
    @Published var story: Story?
    @Published var right = true
    @Published var expanded = false {
        didSet { if expanded != oldValue { onExpand?(expanded) } }
    }
    var yFraction: Double = 0.72
    var onExpand: ((Bool) -> Void)?
    /// 离开书以后浮在整个 app 上的那个球：不绑哪一篇，跟着正在读的走；播放条上多「回到书」和 ✕。
    var floating = false
    var onOpenBook: (() -> Void)?
    var onClose: (() -> Void)?

    /// 正在读的是不是这个球管的那篇。
    @MainActor func isCurrent(_ player: StoryPlayer) -> Bool {
        floating ? !player.storyID.isEmpty : (story.map { player.isCurrent($0.id) } ?? false)
    }
}

/// 朗读的悬浮球：读的时候里面的竖条跟着声音跳。点一下，播放条从它旁边长出来；球自己不动。
struct ReadingBallOrb: View {
    @ObservedObject var model: ReadingBallModel
    @ObservedObject private var player = StoryPlayer.shared
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    private var current: Bool { model.isCurrent(player) }

    var body: some View {
        Button {
            model.expanded.toggle()
        } label: {
            Bars(active: current && player.playing && !player.loading, waiting: current && player.loading,
                 still: reduceMotion)
                .frame(width: 52, height: 52)
                .background(BallGlass(shape: Circle()))
                .overlay(alignment: .topLeading) { hat }
                .contentShape(Circle())
        }
        .buttonStyle(SoftPressStyle())
        .accessibilityLabel(model.expanded ? "Hide player" : "Read aloud")
    }
}

extension ReadingBallOrb {
    /// 睡帽（Morry 画的）：戴在球顶，尾巴上的小绒球刚好碰到球的右边。只是装饰，点不到。
    var hat: some View {
        let width: CGFloat = 51.6
        return Image("StoryHat")
            .resizable()
            .frame(width: width, height: width * 757 / 861)
            .offset(x: 10.75, y: -12.2)
            .allowsHitTesting(false)
            .accessibilityHidden(true)
    }
}

/// 球旁边的播放条：播放 / 暂停、读到哪、进度。5 秒不碰自己收回。
struct ReadingBallPanel: View {
    @ObservedObject var model: ReadingBallModel
    @ObservedObject private var player = StoryPlayer.shared
    @State private var touched = 0

    private var current: Bool { model.isCurrent(player) }

    var body: some View {
        HStack(spacing: 12) {
            Button {
                touched += 1
                if model.floating {
                    player.playing ? player.pause() : player.resume()
                } else if let story = model.story {
                    player.toggle(story)
                }
            } label: {
                Image(systemName: current && player.loading ? "ellipsis" : (current && player.playing ? "pause.fill" : "play.fill"))
                    .font(.system(size: 15))
                    .foregroundStyle(Theme.background)
                    .contentTransition(.symbolEffect(.replace))
                    .frame(width: 40, height: 40)
                    .background(Circle().fill(Theme.text))
            }
            .buttonStyle(SoftPressStyle())
            .accessibilityLabel(current && player.playing ? "Pause" : "Read aloud")
            VStack(alignment: .leading, spacing: 7) {
                if model.floating {
                    Text(player.title)
                        .font(.system(size: 13.5, weight: .medium))
                        .foregroundStyle(Theme.text)
                        .lineLimit(1)
                        .padding(.bottom, -3)
                }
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
            .frame(width: model.floating ? 124 : 140)
            if model.floating { floatingButtons }
        }
        .padding(.leading, 6)
        .padding(.trailing, model.floating ? 6 : 16)
        .padding(.vertical, 6)
        .background(BallGlass(shape: Capsule()))
        .task(id: "\(model.expanded)-\(touched)") {
            guard model.expanded else { return }
            try? await Task.sleep(nanoseconds: 5_000_000_000)
            if !Task.isCancelled { model.expanded = false }
        }
    }

    /// 浮在书外面时：回到正在读的那本书；✕ 停掉朗读（球也跟着收起来）。
    private var floatingButtons: some View {
        HStack(spacing: 0) {
            Button {
                touched += 1
                model.onOpenBook?()
            } label: {
                Image(systemName: "book")
                    .font(.system(size: 15))
                    .foregroundStyle(Theme.text)
                    .frame(width: 36, height: 40)
                    .contentShape(Rectangle())
            }
            .buttonStyle(SoftPressStyle())
            .accessibilityLabel("Open book")
            Button {
                model.onClose?()
            } label: {
                Image(systemName: "xmark")
                    .font(.system(size: 13, weight: .medium))
                    .foregroundStyle(Theme.dim)
                    .frame(width: 32, height: 40)
                    .contentShape(Rectangle())
            }
            .buttonStyle(SoftPressStyle())
            .accessibilityLabel("Stop reading")
        }
    }

    private var lineText: String {
        guard current else { return "Read aloud" }
        if player.loading && player.chunks == 0 { return "Reading…" }
        let count = model.floating ? player.paragraphCount : (model.story?.paragraphs.count ?? 0)
        if player.para >= 0 && count > 0 { return "Paragraph \(player.para + 1) / \(count)" }
        return player.chunks > 1 ? "Part \(player.index + 1) / \(player.chunks)" : "Read aloud"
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


// MARK: - 留言的星星和卡片

extension NSAttributedString.Key {
    /// 正文里留言的占位字，值是第几条留言。
    static let bookNote = NSAttributedString.Key("DwellBookNote")
}

/// 句尾的一颗星星：隔几秒原地跳一下、转一圈（减弱动态效果时只是慢慢亮一下）；朗读念到这条留言时一直亮着。
final class BookStar: UIView {
    var onTap: (() -> Void)?
    var speaking = false { didSet { if speaking != oldValue { applySpeaking() } } }

    private let label: StarGlyph
    private let delay: Double
    private let dark: Bool
    static func size(_ zh: Bool) -> CGFloat { zh ? 17 : 16.5 }

    /// 正文里给星星留的位置：一个透明的小方块（星星本身是盖在上面的 view，才能动）。
    static func mark(_ index: Int, zh: Bool, attributes: [NSAttributedString.Key: Any]) -> NSAttributedString {
        let side = size(zh)
        let blank = UIGraphicsImageRenderer(size: CGSize(width: side + 4, height: side)).image { _ in }
        let attachment = NSTextAttachment()
        attachment.image = blank
        attachment.bounds = CGRect(x: 0, y: -2, width: side + 4, height: side)
        let mark = NSMutableAttributedString(attachment: attachment)
        var keep = attributes
        keep[.bookNote] = index
        mark.addAttributes(keep, range: NSRange(location: 0, length: mark.length))
        return mark
    }

    init(zh: Bool, dark: Bool, delay: Double) {
        self.delay = delay
        self.dark = dark
        label = StarGlyph(side: Self.size(zh), dark: dark)
        super.init(frame: CGRect(x: 0, y: 0, width: 34, height: 34))
        label.frame = bounds
        label.isUserInteractionEnabled = false
        addSubview(label)
        isAccessibilityElement = true
        accessibilityLabel = "Marginalia"
        accessibilityTraits = .button
        addGestureRecognizer(UITapGestureRecognizer(target: self, action: #selector(tap)))
    }

    required init?(coder: NSCoder) { fatalError("init(coder:) has not been implemented") }

    @objc private func tap() {
        UIView.animate(withDuration: 0.1, animations: { self.label.transform = CGAffineTransform(scaleX: 0.86, y: 0.86) }) { _ in
            UIView.animate(springDuration: 0.3, bounce: 0.3) { self.label.transform = .identity }
        }
        onTap?()
    }

    override func didMoveToWindow() {
        super.didMoveToWindow()
        guard window != nil else { return }
        if label.layer.animation(forKey: "idle") == nil { addIdle() }
        applySpeaking()
    }

    private func addIdle() {
        let cycle = 5.6
        let group = CAAnimationGroup()
        group.duration = cycle
        group.repeatCount = .infinity
        group.beginTime = CACurrentMediaTime() + delay
        group.isRemovedOnCompletion = false
        if UIAccessibility.isReduceMotionEnabled {
            let glow = CAKeyframeAnimation(keyPath: "opacity")
            glow.values = [0.7, 1, 0.7]
            glow.keyTimes = [0, 0.5, 1]
            glow.duration = cycle
            group.animations = [glow]
        } else {
            let times: [NSNumber] = [0, 0.84, 0.89, 0.94, 0.97, 1]
            let ease = CAMediaTimingFunction(controlPoints: 0.23, 1, 0.32, 1)
            let line = CAMediaTimingFunction(name: .linear)
            let spin = CAKeyframeAnimation(keyPath: "transform.rotation.z")
            spin.values = [0, 0, 200.0 * .pi / 180, 2 * Double.pi, 2 * Double.pi, 2 * Double.pi]
            spin.keyTimes = times
            spin.timingFunctions = [line, ease, ease, line, line]
            spin.duration = cycle
            let hop = CAKeyframeAnimation(keyPath: "transform.translation.y")
            hop.values = [0, 0, -5, 0, -1.5, 0]
            hop.keyTimes = times
            hop.timingFunctions = [line, ease, ease, ease, ease]
            hop.duration = cycle
            group.animations = [spin, hop]
        }
        label.layer.add(group, forKey: "idle")
    }

    private func applySpeaking() {
        label.layer.removeAnimation(forKey: "speak")
        layer.shadowOpacity = 0
        guard speaking else { return }
        layer.shadowColor = BookStyle.gold(dark).cgColor
        layer.shadowRadius = 7
        layer.shadowOffset = .zero
        let pulse = CABasicAnimation(keyPath: "shadowOpacity")
        pulse.fromValue = 0.2
        pulse.toValue = 0.9
        pulse.duration = 0.8
        pulse.autoreverses = true
        pulse.repeatCount = .infinity
        layer.shadowOpacity = 0.55
        layer.add(pulse, forKey: "speak")
    }
}

/// 星星本身：描金的四角星（边是往里收的弧线），里面填首字方框那种粉；夜里是暗粉、亮一点的金。
final class StarGlyph: UIView {
    private let side: CGFloat
    private let dark: Bool

    init(side: CGFloat, dark: Bool) {
        self.side = side
        self.dark = dark
        super.init(frame: .zero)
        isOpaque = false
        backgroundColor = .clear
        contentMode = .redraw
        isUserInteractionEnabled = false
    }

    required init?(coder: NSCoder) { fatalError("init(coder:) has not been implemented") }

    /// 24×24 的格子里画，跟网页那颗是同一条路径。
    static func path(in rect: CGRect) -> UIBezierPath {
        let k = rect.width / 24
        func p(_ x: CGFloat, _ y: CGFloat) -> CGPoint { CGPoint(x: rect.minX + x * k, y: rect.minY + y * k) }
        let path = UIBezierPath()
        path.move(to: p(12, 2.4))
        path.addCurve(to: p(21.6, 12), controlPoint1: p(12.8, 8.6), controlPoint2: p(15.4, 11.2))
        path.addCurve(to: p(12, 21.6), controlPoint1: p(15.4, 12.8), controlPoint2: p(12.8, 15.4))
        path.addCurve(to: p(2.4, 12), controlPoint1: p(11.2, 15.4), controlPoint2: p(8.6, 12.8))
        path.addCurve(to: p(12, 2.4), controlPoint1: p(8.6, 11.2), controlPoint2: p(11.2, 8.6))
        path.close()
        return path
    }

    override func draw(_ rect: CGRect) {
        let box = CGRect(x: bounds.midX - side / 2, y: bounds.midY - side / 2, width: side, height: side)
        let path = Self.path(in: box)
        path.lineWidth = max(1, side / 24 * 1.4)
        path.lineJoinStyle = .round
        BookStyle.capFill(dark).setFill()
        path.fill()
        BookStyle.gold(dark).setStroke()
        path.stroke()
    }
}

/// 本篇设置里留言前面那颗：跟书里的同一颗星星，跟着 app 的明暗。
struct NoteStarMark: View {
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        let dark = scheme == .dark
        Image(uiImage: UIGraphicsImageRenderer(size: CGSize(width: 15, height: 15)).image { _ in
            let path = StarGlyph.path(in: CGRect(x: 0.75, y: 0.75, width: 13.5, height: 13.5))
            path.lineWidth = 1
            path.lineJoinStyle = .round
            BookStyle.capFill(dark).setFill()
            path.fill()
            BookStyle.gold(dark).setStroke()
            path.stroke()
        })
    }
}

/// 点开星星出来的卡片：书页的纸，四周一圈描金藤蔓的框（九宫格：四角原样，只拉长中间的双线），他的留言，右边能听。
struct NoteBubble: View {
    /// 框图里四个角占的大小（点）。框的双线贴着边，角上的花往里长，字留在花里面。
    static let frameInsets = EdgeInsets(top: 59.5, leading: 70, bottom: 59.5, trailing: 70)
    static let maxWidth: CGFloat = 320

    let story: Story
    let note: StoryNote
    let zh: Bool
    let dark: Bool
    @ObservedObject private var player = StoryPlayer.shared
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    private var mine: Bool { player.lone?.story == story.id && player.lone?.index == note.index }
    private var loading: Bool { mine && player.loneLoading }
    private var playing: Bool { mine && !player.loneLoading }
    private var size: CGFloat { zh ? 15.5 : 16.5 }

    var body: some View {
        let shape = RoundedRectangle(cornerRadius: 12, style: .continuous)
        HStack(alignment: .top, spacing: 5) {
            // 句首的语音图标：侧着的三道弧，点了念；念的时候三道弧轮流亮，等语音时慢慢闪。
            Button {
                player.toggleLone(story, index: note.index)
            } label: {
                Image(systemName: "wave.3.right")
                    .font(.system(size: size - 1, weight: .semibold))
                    .foregroundStyle(Color(BookStyle.gold(dark)))
                    .symbolEffect(.variableColor.iterative, isActive: playing && !reduceMotion)
                    .symbolEffect(.pulse, isActive: loading)
                    .frame(width: size + 6, height: size * 1.45)
                    .contentShape(Rectangle().inset(by: -8))
            }
            .buttonStyle(SoftPressStyle())
            .accessibilityLabel(mine ? "Stop" : "Listen")
            Text(note.note)
                .font(Font(BookStyle.body(zh).withSize(size) as CTFont))
                .lineSpacing(3)
                .foregroundStyle(Color(BookStyle.ink(dark)))
                .fixedSize(horizontal: false, vertical: true)
                .frame(maxWidth: .infinity, alignment: .leading)
        }
        .padding(.vertical, 34)
        .padding(.horizontal, 40)
        .frame(minWidth: 150, maxWidth: Self.maxWidth, minHeight: 120, alignment: .leading)
        .background {
            Image(dark ? "NoteFrameNight" : "NoteFrameDay")
                .resizable(capInsets: Self.frameInsets, resizingMode: .stretch)
        }
        .background {
            // 跟书页同一张纸，平铺（UIColor 的图案色在 SwiftUI 里不一定画得出来）。
            Image(dark ? "PaperNight" : "PaperDay")
                .resizable(resizingMode: .tile)
                .clipShape(shape)
        }
        .compositingGroup()
        .shadow(color: .black.opacity(dark ? 0.4 : 0.16), radius: 14, y: 6)
    }
}
