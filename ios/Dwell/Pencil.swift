import SwiftUI

/// 彩铅笔迹：选项外面画的圈、勾、没选时的小圈。笔触是顺着走的几根细纤维，被纸纹打断；
/// 压力决定宽窄和浓淡，收笔变细出锋。同一个种子每次画出来一样（像同一个人同一笔）。
/// 先把一笔拆成很多小段（带透明度、走到第几），画的时候按进度截。
final class PencilStroke {
    struct Segment {
        let a: CGPoint
        let b: CGPoint
        let alpha: Double
        let s: Double
    }

    let size: CGSize
    let total: Double
    private let segments: [Segment]

    private init(size: CGSize, points: [CGPoint], width: Double, seed: UInt32, ring: Bool, alpha: Double) {
        self.size = size
        var r = PencilRandom(seed &* 7 &+ 3)
        var len: [Double] = [0]
        for i in 1..<points.count {
            len.append(len[i - 1] + Double(hypot(points[i].x - points[i - 1].x, points[i].y - points[i - 1].y)))
        }
        let total = len.last ?? 0
        self.total = total
        let fibers = 6
        var offs: [Double] = [], shade: [Double] = []
        for k in 0..<fibers {
            offs.append((Double(k) + 0.5) / Double(fibers) - 0.5 + (r.next() - 0.5) * 0.08)
            shade.append(0.75 + 0.5 * r.next())
        }
        let seedD = Double(seed % 1000)
        var prev = [CGPoint?](repeating: nil, count: fibers)
        var out: [Segment] = []
        out.reserveCapacity(Int(total / 0.35) * fibers)
        var i = 1
        var s = 0.0
        while s <= total && points.count > 1 {
            while i < points.count - 1 && len[i] < s { i += 1 }
            let a = points[i - 1], b = points[i]
            let f = (s - len[i - 1]) / max(1e-6, len[i] - len[i - 1])
            let x = Double(a.x) + Double(b.x - a.x) * f, y = Double(a.y) + Double(b.y - a.y) * f
            let dx = Double(b.x - a.x), dy = Double(b.y - a.y), dl = max(hypot(dx, dy), 1e-6)
            let nx = -dy / dl, ny = dx / dl
            let t = s / max(total, 1e-6)
            let tailFrom = ring ? 0.84 : 0.74
            let e = t > tailFrom ? (t - tailFrom) / (1 - tailFrom) : 0
            let base = ring ? (t < 0.06 ? 0.65 + 0.35 * t / 0.06 : 1) * (1 + 0.08 * sin(t * 11 + seedD))
                            : PencilStroke.pressure(t, seedD)
            let p = base * (1 - 0.35 * e)
            let w = width * max(pow(1 - e, 1.15), 0.06) * (ring ? 1 : 1 + 0.1 * sin(t * 23 + seedD))
            for k in 0..<fibers {
                let o = offs[k], edge = 1 - abs(o) * (1.1 - 0.6 * e)
                let fp = CGPoint(x: x + nx * o * w, y: y + ny * o * w)
                if let last = prev[k] {
                    let g = PencilGrain.at(Double(fp.x) * 3, Double(fp.y) * 3)
                    let th = 0.58 - 0.3 * p * edge   // 压得轻、靠边：纸纹留白多
                    if g > th {
                        let value = alpha * shade[k] * (0.22 + 0.42 * p) * edge * min(1, (g - th) * 3.2)
                        out.append(Segment(a: last, b: fp, alpha: min(1, value), s: s))
                    }
                }
                prev[k] = fp
            }
            s += 0.35
        }
        segments = out
    }

    private static func pressure(_ t: Double, _ seed: Double) -> Double {
        var p = t < 0.04 ? 0.7 + 0.3 * (t / 0.04) : 1
        p *= 1 + 0.12 * sin(t * 17 + seed) + 0.06 * sin(t * 41 + seed * 2)
        return p
    }

    /// 画到 progress（0…1）为止。透明度分成几档，一档一条路径，免得一段一段画。
    func draw(in context: inout GraphicsContext, progress: Double, color: Color) {
        let upto = total * progress
        let levels = 12
        var paths = [Path](repeating: Path(), count: levels)
        for seg in segments {
            if seg.s > upto { break }
            let level = min(levels - 1, Int(seg.alpha * Double(levels)))
            paths[level].move(to: seg.a)
            paths[level].addLine(to: seg.b)
        }
        let style = StrokeStyle(lineWidth: 0.42, lineCap: .round)
        for level in 0..<levels where !paths[level].isEmpty {
            let opacity = min(1, (Double(level) + 0.5) / Double(levels) * 1.15)
            context.stroke(paths[level], with: .color(color.opacity(opacity)), style: style)
        }
    }

    // MARK: 几种笔画（按尺寸、种子缓存）

    private static var cache: [String: PencilStroke] = [:]

    private static func cached(_ key: String, make: () -> PencilStroke) -> PencilStroke {
        if let hit = cache[key] { return hit }
        if cache.count > 300 { cache.removeAll() }
        let made = make()
        cache[key] = made
        return made
    }

    /// 选项外面那一圈：下笔很快，绕一圈多一点，收笔往外甩出锋。margin 留给甩出去的尾巴。
    static let loopMargin: CGFloat = 12

    static func loop(width w: CGFloat, height h: CGFloat, seed: UInt32, dark: Bool) -> PencilStroke {
        let key = "loop \(Int(w * 2)) \(Int(h * 2)) \(seed) \(dark)"
        return cached(key) {
            var r = PencilRandom(seed)
            let m = loopMargin
            let cx = Double(w) / 2, cy = Double(h) / 2, rx = Double(w) / 2 - 3, ry = Double(h) / 2 - 2.5
            let tilt = (r.next() - 0.5) * 0.1, start = -Double.pi * (0.62 + r.next() * 0.1)
            let wob1 = r.next() * 6, wob2 = r.next() * 6, turns = 1.1, n = 260
            var pts: [CGPoint] = []
            for i in 0...n {
                let t = Double(i) / Double(n), a = start - t * turns * 2 * .pi
                var k = 1 + 0.035 * sin(a * 2 + wob1) + 0.02 * sin(a * 3 + wob2)
                if t < 0.08 { k *= 0.93 + t }                                   // 起笔稍微靠里
                if t > 0.8 { k *= 1 + pow((t - 0.8) / 0.2, 1.6) * 0.16 }        // 收笔往外甩
                let x = cos(a) * rx * k, y = sin(a) * ry * k
                pts.append(CGPoint(x: cx + x * cos(tilt) - y * sin(tilt) + Double(m),
                                   y: cy + x * sin(tilt) + y * cos(tilt) + Double(m)))
            }
            return PencilStroke(size: CGSize(width: w + 2 * m, height: h + 2 * m), points: pts, width: 1.5,
                                seed: seed, ring: false, alpha: dark ? 1.1 : 1)
        }
    }

    /// 没选时的小圈：接近正圆，一圈多一点点，略有起伏。
    static func ring(diameter d: CGFloat, seed: UInt32, dark: Bool) -> PencilStroke {
        let key = "ring \(Int(d * 2)) \(seed) \(dark)"
        return cached(key) {
            var r = PencilRandom(seed)
            let c = Double(d) / 2 + 1.5, rad = Double(d) / 2
            let start = -Double.pi * (0.55 + r.next() * 0.2), wob = r.next() * 6, wob2 = r.next() * 6
            let turns = 1.08 + r.next() * 0.05, n = 120
            var pts: [CGPoint] = []
            for i in 0...n {
                let t = Double(i) / Double(n), a = start - t * turns * 2 * .pi
                let k = 1 + 0.05 * sin(a * 2 + wob) + 0.025 * sin(a * 3 + wob2) + (t > 0.88 ? -(t - 0.88) * 0.6 : 0)
                pts.append(CGPoint(x: c + cos(a) * rad * k * 1.04, y: c + sin(a) * rad * k))
            }
            return PencilStroke(size: CGSize(width: d + 3, height: d + 3), points: pts, width: 1.2,
                                seed: seed, ring: true, alpha: dark ? 1.1 : 1)
        }
    }

    /// 勾：短短往下一笔，拐角，长长往右上甩出去。
    static func tick(width w: CGFloat, height h: CGFloat, seed: UInt32, dark: Bool) -> PencilStroke {
        let key = "tick \(Int(w * 2)) \(Int(h * 2)) \(seed) \(dark)"
        return cached(key) {
            var r = PencilRandom(seed)
            let m = 4.0, W = Double(w), H = Double(h)
            let a = (W * 0.02, H * 0.52), b = (W * 0.33, H * 0.96), c = (W * 0.98, H * 0.04)
            var pts: [CGPoint] = []
            for i in 0...30 {
                let t = Double(i) / 30
                pts.append(CGPoint(x: a.0 + (b.0 - a.0) * t + sin(t * 3) * 0.3 + m, y: a.1 + (b.1 - a.1) * (t * (2 - t)) + m))
            }
            for i in 1...70 {
                let t = Double(i) / 70, bend = sin(t * .pi) * H * 0.08
                pts.append(CGPoint(x: b.0 + (c.0 - b.0) * t - bend * 0.3 + m,
                                   y: b.1 + (c.1 - b.1) * pow(t, 0.92) + bend * (0.4 + r.next() * 0.02) + m))
            }
            return PencilStroke(size: CGSize(width: w + CGFloat(2 * m), height: h + CGFloat(2 * m)), points: pts, width: 2.0,
                                seed: seed, ring: false, alpha: dark ? 1.5 : 1.35)
        }
    }

    /// 字（选项名）算出的种子：每次启动都一样，不用 hashValue。
    static func seed(_ text: String) -> UInt32 {
        var h: UInt32 = 5381
        for unit in text.unicodeScalars { h = (h &* 33) ^ unit.value }
        return h % 100_000 + 1
    }
}

struct PencilRandom {
    private var state: UInt32
    init(_ seed: UInt32) { state = seed }
    mutating func next() -> Double {
        state = state &* 1_664_525 &+ 1_013_904_223
        return Double(state) / 4_294_967_296
    }
}

/// 纸纹：两种大小的噪点叠起来，横向拉长一点。
enum PencilGrain {
    static func at(_ x: Double, _ y: Double) -> Double {
        0.55 * hash(Int((x / 2.2).rounded(.down)), Int((y / 1.3).rounded(.down)))
            + 0.45 * hash(Int(x.rounded(.down)), Int(y.rounded(.down)))
    }

    private static func hash(_ x: Int, _ y: Int) -> Double {
        var h = UInt32(truncatingIfNeeded: x &* 374_761_393 &+ y &* 668_265_263)
        h = (h ^ (h >> 13)) &* 1_274_126_177
        return Double(h ^ (h >> 16)) / 4_294_967_296
    }
}

/// 画一笔，progress 可以动画（从 0 画到 1）。
struct PencilMark: View, Animatable {
    let stroke: PencilStroke
    var progress: Double
    let color: Color

    var animatableData: Double {
        get { progress }
        set { progress = newValue }
    }

    var body: some View {
        Canvas { context, _ in
            stroke.draw(in: &context, progress: progress, color: color)
        }
        .frame(width: stroke.size.width, height: stroke.size.height)
        .allowsHitTesting(false)
        .accessibilityHidden(true)
    }
}

/// 选中的选项外面那一圈：扁的，高度固定、宽度至少是高度的 1.9 倍（短词也扁）。
/// 选上时一笔画出来；取消时淡掉。放在文字的 background 里，比字大、不占地方。
struct PencilCircle: View {
    let on: Bool
    let seed: UInt32
    var height: CGFloat = 33
    @Environment(\.colorScheme) private var scheme
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var progress: Double = 0
    @State private var shown: Double = 0

    var body: some View {
        GeometryReader { geo in
            let w = max(geo.size.width + 26, height * 1.9)
            PencilMark(stroke: PencilStroke.loop(width: w, height: height, seed: seed, dark: scheme == .dark),
                       progress: progress, color: scheme.book.gold)
                .opacity(shown)
                .position(x: geo.size.width / 2, y: geo.size.height / 2 + 1)
        }
        .onAppear {
            progress = on ? 1 : 0
            shown = on ? 1 : 0
        }
        .onChange(of: on) { _, now in
            if now {
                shown = 1
                if reduceMotion { progress = 1; return }
                progress = 0
                DispatchQueue.main.async {
                    withAnimation(.timingCurve(0.2, 0.6, 0.35, 1, duration: 0.33)) { progress = 1 }
                }
            } else {
                withAnimation(.easeOut(duration: 0.12)) { shown = 0 } completion: {
                    if !on { progress = 0 }
                }
            }
        }
    }
}

/// 要写字的地方：一个笔尖刚画出一小段线。
struct BookPenIcon: View {
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        let gold = scheme.book.gold
        Canvas { context, _ in
            var line = Path()
            line.move(to: CGPoint(x: 1, y: 20.5))
            line.addCurve(to: CGPoint(x: 10, y: 20), control1: CGPoint(x: 4, y: 19.4), control2: CGPoint(x: 7, y: 21.2))
            line.addCurve(to: CGPoint(x: 15.6, y: 19.4), control1: CGPoint(x: 13, y: 18.8), control2: CGPoint(x: 14.5, y: 19.3))
            context.stroke(line, with: .color(gold), style: StrokeStyle(lineWidth: 1.3, lineCap: .round))
            var nib = context
            nib.translateBy(x: 15.6, y: 19.4)
            nib.rotate(by: .degrees(40))
            nib.scaleBy(x: 0.6, y: 0.6)
            nib.translateBy(x: -9, y: -29)
            nib.fill(BookNib().path(in: CGRect(x: 0, y: 0, width: 18, height: 30)), with: .color(gold),
                     style: FillStyle(eoFill: true))
        }
        .frame(width: 32, height: 24)
        .accessibilityHidden(true)
    }
}
