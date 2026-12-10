import SwiftUI

/// 冷启动的开屏：小兔子从左边跳进来，跳上一个小台子坐一下，再跳下来坐好，然后淡出到聊天。
/// 帧是她用生图模型做的 5 张剪影（Assets 里 Bunny1…5），动作的数是她在预览页上自己调好的那组（2026-12-10）。
/// 只在 app 彻底关掉再打开时播；点一下屏幕跳过；系统开了「减弱动态效果」就只显示坐着的兔子，一会儿就淡掉。
struct BunnySplash: View {
    var onFinish: () -> Void

    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var start = Date()
    @State private var leaving = false

    var body: some View {
        TimelineView(.animation(paused: leaving)) { context in
            // 减弱动态效果：直接停在最后坐好的那一下。
            let t = reduceMotion ? BunnyMotion.hopsEnd + BunnyMotion.loaf + 0.01 : context.date.timeIntervalSince(start)
            ZStack {
                Theme.background
                Canvas { gc, size in
                    BunnyMotion.draw(&gc, size: size, t: t)
                }
            }
            .opacity(leaving ? 0 : BunnyMotion.opacity(at: t))
        }
        .ignoresSafeArea()
        .contentShape(Rectangle())
        .onTapGesture { leave(after: 0) }
        .accessibilityLabel("开屏动画，点一下跳过")
        .accessibilityAddTraits(.isButton)
        .task {
            // 减弱动态效果时只停一小会儿；正常时等动画自己淡完。
            let wait = reduceMotion ? 0.5 : BunnyMotion.total
            try? await Task.sleep(for: .seconds(wait))
            leave(after: reduceMotion ? 0.3 : 0)
        }
    }

    private func leave(after fade: Double) {
        guard !leaving else { return }
        withAnimation(.easeOut(duration: fade > 0 ? fade : 0.22)) { leaving = true }
        Task {
            try? await Task.sleep(for: .seconds(fade > 0 ? fade : 0.22))
            onFinish()
        }
    }
}

/// 动作的计算。跟预览页（兔子开屏）里的那套一样，换成 Swift。
private enum BunnyMotion {
    // 她调好的数。
    static let foot = 1.0, push = 0.12, y2 = 0.1, y3 = 0.72
    static let d2 = 0.07, d3 = 0.18, d4 = 0.11
    static let hIn = 0.112, fIn = 1.0
    static let hUp = 0.134, fUp = 1.2
    static let hDown = 0.072, fDown = 0.5
    static let y2Up = 0.5, d2Up = 0.14, d3Up = 0.11
    static let sit = 0.25, land4 = 0.08, loaf = 0.07, sit5 = 0.8

    // 时间轴（秒）。
    static let hop = d2 + d3 + d4
    static let hopUp = d2Up + d3Up + d4
    static let ent = hop
    static let s0 = ent + sit
    static let up1 = s0 + hopUp
    static let down0 = up1 + land4 + loaf + sit5
    static let hopsEnd = down0 + hop
    static let settle = 0.4, fade = 0.42
    static let total = hopsEnd + settle + fade

    /// 每张图的像素尺寸、重心 x、最低点 y、后脚 x、面积（从生成的图里量出来的）。
    struct Frame { let name: String; let w, h, cx, base, foot, area: Double }
    static let frames = [
        Frame(name: "Bunny1", w: 210, h: 191, cx: 108.8, base: 187, foot: 97.9, area: 20957),
        Frame(name: "Bunny2", w: 203, h: 231, cx: 101.4, base: 227, foot: 17.5, area: 22046),
        Frame(name: "Bunny3", w: 237, h: 198, cx: 127.0, base: 194, foot: 28.7, area: 22827),
        Frame(name: "Bunny4", w: 233, h: 186, cx: 131.9, base: 182, foot: 164.4, area: 22787),
        Frame(name: "Bunny5", w: 183, h: 216, cx: 96.1, base: 212, foot: 86.3, area: 20775),
    ]

    static let platformColor = Color(light: 0xF3DDE5, dark: 0x4A3F44)
    static let starColor = Color(red: 0xE0 / 255, green: 0x37 / 255, blue: 0x2C / 255)

    /// 第 i 张画多大：都按面积缩成一样大，再定成屏宽的 18%。
    static func scale(_ i: Int, _ W: Double) -> Double {
        W * 0.18 / frames[0].w * (frames[0].area / frames[i].area).squareRoot()
    }

    struct Layout {
        let W, H: Double
        var ground: Double { H * 0.6 }
        var x0: Double { W * 0.24 }
        var step: Double { W * 0.27 }
        var R: Double { W * 0.14 }
        /// 第 2 张后脚到重心的距离：换上第 2 张时后脚踩在起跳前身体中心的位置。
        var footOff: Double { (BunnyMotion.frames[1].cx - BunnyMotion.frames[1].foot) * BunnyMotion.scale(1, W) }
    }

    struct Pose { var frame = 0; var x: Double; var ground: Double; var lift = 0.0 }

    /// 一跳里的第 u 秒：哪一张、往前走到哪（qx）、弧线走到哪（p）。
    static func hopAt(_ u: Double, A: Double, d2: Double, d3: Double, y2: Double) -> (frame: Int, k: Int, m: Double, qx: Double, p: Double) {
        let y2c = min(y2, y3 - 0.01)
        let keys: [(f: Int, d: Double, x: Double, y: Double)] = [
            (1, d2, A, 0),
            (2, d3, max(A + push, y2c + 0.03), y2c),
            (3, d4, max(A + push, y3 + 0.03), y3),
        ]
        var u = u, k = 0
        while k < 2 && u > keys[k].d { u -= keys[k].d; k += 1 }
        let a = keys[k]
        let b = k < 2 ? (x: keys[k + 1].x, y: keys[k + 1].y) : (x: 1.0, y: 1.0)
        let m = min(1, max(0, u / a.d))
        return (a.f, k, m, a.x + (b.x - a.x) * m, min(1, a.y + (b.y - a.y) * m))
    }

    static func arc(_ p: Double, _ h: Double, _ fat: Double, _ W: Double) -> Double {
        h * W * pow(max(0, 4 * p * (1 - p)), fat)
    }

    static func pose(at t: Double, _ L: Layout) -> Pose {
        let A = L.footOff * foot / L.step
        if t < ent {
            let xs = -L.W * 0.15
            let q = hopAt(t, A: L.footOff * foot / (L.x0 - xs), d2: d2, d3: d3, y2: y2)
            return Pose(frame: q.frame, x: xs + (L.x0 - xs) * q.qx, ground: L.ground, lift: arc(q.p, hIn, fIn, L.W))
        } else if t < s0 {
            return Pose(x: L.x0, ground: L.ground)
        } else if t < up1 {
            let q = hopAt(t - s0, A: A, d2: d2Up, d3: d3Up, y2: y2Up)
            return Pose(frame: q.frame, x: L.x0 + L.step * q.qx, ground: L.ground - L.R * q.p, lift: arc(q.p, hUp, fUp, L.W))
        } else if t < down0 {
            // 台子上：前爪着地 → 趴一下 → 坐起来。
            let r = t - up1
            return Pose(frame: r < land4 ? 3 : r < land4 + loaf ? 0 : 4, x: L.x0 + L.step, ground: L.ground - L.R)
        } else if t < hopsEnd {
            let q = hopAt(t - down0, A: A, d2: d2, d3: d3, y2: y2)
            return Pose(frame: q.frame, x: L.x0 + L.step * (1 + q.qx), ground: L.ground - L.R + L.R * q.p, lift: arc(q.p, hDown, fDown, L.W))
        } else {
            return Pose(frame: t < hopsEnd + loaf ? 0 : 4, x: L.x0 + L.step * 2, ground: L.ground)
        }
    }

    /// 蹬地和落地时冒的小星星：什么时候、在哪。
    static func pops(_ L: Layout) -> [(t: Double, x: Double, y: Double)] {
        let landIn = d2 + d3 + 0.8 * d4
        let landUp = s0 + d2Up + d3Up + 0.8 * d4
        let landDown = down0 + d2 + d3 + 0.8 * d4
        return [
            (landIn, pose(at: landIn, L).x + L.W * 0.04, L.ground),
            (s0, pose(at: s0 + 0.0001, L).x - L.footOff, L.ground),
            (landUp, pose(at: landUp, L).x + L.W * 0.04, L.ground - L.R),
            (down0, pose(at: down0 + 0.0001, L).x - L.footOff, L.ground - L.R),
            (landDown, pose(at: landDown, L).x + L.W * 0.04, L.ground),
        ]
    }

    static func opacity(at t: Double) -> Double {
        let f = (t - hopsEnd - settle) / fade
        if f <= 0 { return 1 }
        let e = min(1, f)
        let eased = e < 0.5 ? 2 * e * e : 1 - pow(-2 * e + 2, 2) / 2
        return max(0, 1 - eased)
    }

    static func draw(_ gc: inout GraphicsContext, size: CGSize, t: Double) {
        let L = Layout(W: size.width, H: size.height)

        // 台子
        let pw = L.W * 0.2
        let platform = CGRect(x: L.x0 + L.step - pw / 2, y: L.ground - L.R, width: pw, height: L.R)
        gc.fill(UnevenRoundedRectangle(topLeadingRadius: 12, topTrailingRadius: 12).path(in: platform), with: .color(platformColor))

        // 小星星：每处 3 颗，0.7 秒里先长大再缩没，往上散开。
        for pop in pops(L) {
            let k = (t - pop.t) / 0.7
            guard k >= 0, k < 1 else { continue }
            let grow = k < 0.3 ? k / 0.3 : 1 - (k - 0.3) / 0.7
            for i in 0..<3 {
                let dx = Double(i - 1) * 16, dy = -(10 + Double(i % 2) * 12)
                let r = max(0, grow) * (4 + Double(i % 2) * 2)
                gc.fill(star(CGPoint(x: pop.x + dx * k, y: pop.y + dy * k), r), with: .color(starColor))
            }
        }

        // 兔子：这张图的最低点放在地面上方 lift 处，重心对准 x。
        let p = pose(at: t, L)
        let f = frames[p.frame], s = scale(p.frame, L.W)
        let rect = CGRect(x: p.x - f.cx * s, y: p.ground - p.lift - f.base * s, width: f.w * s, height: f.h * s)
        gc.draw(gc.resolve(Image(f.name)), in: rect)
    }

    static func star(_ c: CGPoint, _ r: Double) -> Path {
        Path { path in
            for i in 0..<10 {
                let a = Double.pi / 5 * Double(i) - Double.pi / 2
                let rr = i % 2 == 1 ? r * 0.45 : r
                let pt = CGPoint(x: c.x + rr * cos(a), y: c.y + rr * sin(a))
                if i == 0 { path.move(to: pt) } else { path.addLine(to: pt) }
            }
            path.closeSubpath()
        }
    }
}
