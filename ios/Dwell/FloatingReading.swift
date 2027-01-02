import Combine
import SwiftUI
import UIKit

/// 离开书以后还浮着的朗读球：有故事在读（或暂停着）就浮在整个 app 上面，聊天、记忆、设置里都看得到。
/// 书开着的时候它藏起来（书上有自己的球，两个球的位置是同一份）。读完、点 ✕ 停掉，它就收起来。
///
/// 球放在单独的一扇窗里，这样盖得住 app 里弹出来的整页和半页。窗只有一条那么高（不是整屏），
/// 不然它会接管状态栏的颜色；拖球上下走的时候挪的是这扇窗。
@MainActor
final class FloatingReading: ObservableObject {
    static let shared = FloatingReading()

    /// 点了「回到书」或灵动岛：要打开的那篇。Bedtime 页接手后清掉。
    @Published var openStory: String?

    private var window: BallWindow?
    private var controller: FloatingBallController?
    private var storyID = ""
    /// 开着的书有几本（书推进来、退出去时各报一次）。
    private var books = 0
    private var bag = Set<AnyCancellable>()

    private var shouldShow: Bool { !storyID.isEmpty && books == 0 }

    func start() {
        guard bag.isEmpty else { return }
        // @Published 在改之前发，所以用发过来的值，不回头去读 player。
        StoryPlayer.shared.$storyID.removeDuplicates().sink { [weak self] id in
            self?.storyID = id
            self?.update()
        }.store(in: &bag)
        Appearance.shared.$theme.sink { [weak self] theme in
            self?.window?.overrideUserInterfaceStyle = Self.style(theme)
        }.store(in: &bag)
    }

    func bookAppeared() {
        books += 1
        update()
    }

    func bookDisappeared() {
        books = max(0, books - 1)
        update()
    }

    /// 灵动岛、锁屏点进来：dwell://story?id=…
    func handle(_ url: URL) -> Bool {
        guard url.scheme == "dwell", url.host == "story" else { return false }
        let id = URLComponents(url: url, resolvingAgainstBaseURL: false)?.queryItems?.first { $0.name == "id" }?.value ?? ""
        if !id.isEmpty { openStory = id }
        return true
    }

    private func openBook() {
        controller?.model.expanded = false
        if !storyID.isEmpty { openStory = storyID }
    }

    private func update() {
        if shouldShow {
            guard let window = ensureWindow(), let controller else { return }
            if window.isHidden {
                controller.model.expanded = false
                controller.place()
                window.isHidden = false
            }
            // 刚开始收又要出来（收到一半）也要回来。
            controller.reveal(true)
        } else if let window, !window.isHidden {
            controller?.model.expanded = false
            if books > 0 {
                // 书推进来了：书上有自己的球，这个直接藏。
                window.isHidden = true
            } else {
                controller?.reveal(false)
                DispatchQueue.main.asyncAfter(deadline: .now() + 0.22) { [weak self] in
                    guard let self, !self.shouldShow else { return }
                    self.window?.isHidden = true
                }
            }
        }
    }

    private func ensureWindow() -> BallWindow? {
        if let window { return window }
        let scenes = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
        guard let scene = scenes.first(where: { $0.activationState == .foregroundActive }) ?? scenes.first else { return nil }
        let window = BallWindow(windowScene: scene)
        window.windowLevel = .normal + 1
        window.backgroundColor = .clear
        window.overrideUserInterfaceStyle = Self.style(Appearance.shared.theme)
        let controller = FloatingBallController()
        controller.area = { [weak scene] in
            let main = scene?.windows.first { !($0 is BallWindow) }
            return (main?.bounds ?? UIScreen.main.bounds, main?.safeAreaInsets ?? .zero)
        }
        controller.model.onOpenBook = { [weak self] in self?.openBook() }
        controller.model.onClose = { StoryPlayer.shared.stop() }
        controller.hostWindow = window
        window.rootViewController = controller
        window.frame = CGRect(x: 0, y: 0, width: scene.coordinateSpace.bounds.width, height: FloatingBallController.height)
        window.isHidden = true
        self.window = window
        self.controller = controller
        return window
    }

    private static func style(_ theme: String) -> UIUserInterfaceStyle {
        switch theme {
        case "light": return .light
        case "dark": return .dark
        default: return .unspecified
        }
    }
}

/// 只有球和播放条接手指，别的地方点下去都落到下面的 app 上。
private final class BallWindow: UIWindow {
    override func hitTest(_ point: CGPoint, with event: UIEvent?) -> UIView? {
        let hit = super.hitTest(point, with: event)
        return hit === rootViewController?.view || hit === self ? nil : hit
    }
}

/// 窗里的球和播放条。拖、甩、贴边跟书上的球一样，位置也记在同一个地方。
private final class FloatingBallController: UIViewController {
    /// 窗的高度：球在正中，上面留出睡帽。
    static let height: CGFloat = 150

    let model = ReadingBallModel()
    weak var hostWindow: UIWindow?
    var area: () -> (bounds: CGRect, insets: UIEdgeInsets) = { (UIScreen.main.bounds, .zero) }

    private lazy var ball = UIHostingController(rootView: ReadingBallOrb(model: model))
    private lazy var panel = UIHostingController(rootView: ReadingBallPanel(model: model))
    private var ballLeading: NSLayoutConstraint?
    private var ballTrailing: NSLayoutConstraint?
    private var panelBeside: NSLayoutConstraint?

    // 拖的时候：按在球的哪儿、最近的速度（窗跟着手指走，系统算的速度不准，自己算）。
    private var grab = CGPoint.zero
    private var lastSample: (point: CGPoint, time: CFTimeInterval)?
    private var velocity = CGPoint.zero

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .clear
        model.floating = true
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
        ballLeading = ball.view.leadingAnchor.constraint(equalTo: view.leadingAnchor, constant: 10)
        ballTrailing = ball.view.trailingAnchor.constraint(equalTo: view.trailingAnchor, constant: -18)
        ball.view.centerYAnchor.constraint(equalTo: view.centerYAnchor).isActive = true
        panel.view.centerYAnchor.constraint(equalTo: ball.view.centerYAnchor).isActive = true
        model.onExpand = { [weak self] open in self?.setPanel(open) }
        ball.view.addGestureRecognizer(UIPanGestureRecognizer(target: self, action: #selector(dragged(_:))))
    }

    /// 照记下的位置放好（书上的球挪过，这边也跟着）。
    func place() {
        loadViewIfNeeded()
        let defaults = UserDefaults.standard
        let right = defaults.object(forKey: "storyBallRight") as? Bool ?? true
        let fraction = defaults.object(forKey: "storyBallY") as? Double ?? 0.72
        model.right = right
        model.yFraction = fraction
        setSide(right)
        let (bounds, _) = area()
        moveWindow(toCenterY: clamped(fraction * bounds.height))
        view.layoutIfNeeded()
    }

    func reveal(_ shown: Bool) {
        Reveal.set(ball.view, shown: shown, offset: CGPoint(x: 0, y: 10))
    }

    private func setSide(_ right: Bool) {
        ballLeading?.isActive = false
        ballTrailing?.isActive = false
        ballLeading?.constant = 10
        (right ? ballTrailing : ballLeading)?.isActive = true
        panelBeside?.isActive = false
        panelBeside = right
            ? panel.view.trailingAnchor.constraint(equalTo: ball.view.leadingAnchor, constant: -8)
            : panel.view.leadingAnchor.constraint(equalTo: ball.view.trailingAnchor, constant: 8)
        panelBeside?.isActive = true
    }

    private func setPanel(_ open: Bool) {
        panel.view.isUserInteractionEnabled = open
        Reveal.set(panel.view, shown: open, offset: CGPoint(x: model.right ? 18 : -18, y: 0))
    }

    private func moveWindow(toCenterY y: CGFloat) {
        hostWindow?.frame.origin.y = y - Self.height / 2
    }

    /// 球心能到的上下范围（屏幕坐标）：上面让开状态栏和睡帽，下面让开横条。
    private func clamped(_ y: CGFloat) -> CGFloat {
        let (bounds, insets) = area()
        let top = insets.top + 70
        let bottom = bounds.height - insets.bottom - 50
        return min(max(y, top), max(top, bottom))
    }

    @objc private func dragged(_ gesture: UIPanGestureRecognizer) {
        guard let window = hostWindow, let ballView = ball.view else { return }
        let local = gesture.location(in: view)
        // 窗只有一条高，而且跟着手指上下走：换成屏幕坐标再算。
        let point = CGPoint(x: local.x, y: local.y + window.frame.minY)
        let now = CACurrentMediaTime()
        switch gesture.state {
        case .began:
            model.expanded = false
            grab = CGPoint(x: point.x - ballView.center.x, y: point.y - (window.frame.minY + ballView.center.y))
            velocity = .zero
            lastSample = (point, now)
            ballTrailing?.isActive = false
            ballLeading?.constant = ballView.frame.minX
            ballLeading?.isActive = true
        case .changed:
            if let last = lastSample, now - last.time > 0.004 {
                let dt = CGFloat(now - last.time)
                let v = CGPoint(x: (point.x - last.point.x) / dt, y: (point.y - last.point.y) / dt)
                velocity = CGPoint(x: velocity.x * 0.25 + v.x * 0.75, y: velocity.y * 0.25 + v.y * 0.75)
                lastSample = (point, now)
            }
            ballLeading?.constant = point.x - grab.x - ballView.bounds.width / 2
            window.frame.origin.y = point.y - grab.y - Self.height / 2
        default:
            // 停住一会儿再松手，就不算甩。
            if let last = lastSample, now - last.time > 0.08 { velocity = .zero }
            lastSample = nil
            let right = ballView.center.x + Reveal.project(velocity.x) > view.bounds.width / 2
            let centerY = window.frame.minY + Self.height / 2
            let y = clamped(centerY + Reveal.project(velocity.y) * 0.35)
            let (bounds, _) = area()
            model.right = right
            model.yFraction = y / max(bounds.height, 1)
            UserDefaults.standard.set(right, forKey: "storyBallRight")
            UserDefaults.standard.set(model.yFraction, forKey: "storyBallY")
            let targetX = right ? view.bounds.width - 18 - ballView.bounds.width / 2 : 10 + ballView.bounds.width / 2
            let distance = targetX - ballView.center.x
            let springVelocity = abs(distance) > 1 ? velocity.x / distance : 0
            setSide(right)
            let settle = {
                self.moveWindow(toCenterY: y)
                self.view.layoutIfNeeded()
            }
            if UIAccessibility.isReduceMotionEnabled { settle() } else {
                UIView.animate(springDuration: 0.42, bounce: 0.12, initialSpringVelocity: min(max(springVelocity, -8), 8),
                               delay: 0, options: [.allowUserInteraction], animations: settle)
            }
        }
    }
}
