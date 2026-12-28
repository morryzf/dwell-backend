import SwiftUI
import UIKit

// MARK: - 首字

/// 故事第一个字母怎么画：底框、字体、大小、要不要一根藤往下垂。每篇各记各的（本篇设置里选），只存在这台手机上。
/// 中文故事不用这些，照旧是粉底方框。
struct CapitalStyle: Codable, Equatable {
    /// pink 粉底方框 · blue 蓝底涡卷 · acanthus 卷草大框 · panel 淡绿衬底 · none 只有字
    var frame = "pink"
    /// fell（IM Fell）· gothic（哥特字）
    var letter = "fell"
    /// 占几行高：2…4
    var lines = 2
    var vine = false

    static let frames: [(String, String)] = [
        ("pink", "粉底"), ("blue", "蓝底"), ("acanthus", "卷草"), ("panel", "衬底"), ("none", "无框"),
    ]
    static let letters: [(String, String)] = [("fell", "Fell"), ("gothic", "哥特")]
    static let sizes: [(Int, String)] = [(2, "两行"), (3, "三行"), (4, "四行")]
}

/// 每篇故事选的首字样式，存在 UserDefaults 里。书和本篇设置都看这一份，改了书马上重排。
final class CapitalStyles: ObservableObject {
    static let shared = CapitalStyles()
    private static let key = "storyBookCapitals"
    @Published private(set) var styles: [String: CapitalStyle] = [:]

    private init() {
        if let data = UserDefaults.standard.data(forKey: Self.key),
           let saved = try? JSONDecoder().decode([String: CapitalStyle].self, from: data) {
            styles = saved
        }
    }

    func style(_ storyID: String) -> CapitalStyle { styles[storyID] ?? CapitalStyle() }

    func set(_ storyID: String, _ style: CapitalStyle) {
        styles[storyID] = style == CapitalStyle() ? nil : style
        if let data = try? JSONEncoder().encode(styles) { UserDefaults.standard.set(data, forKey: Self.key) }
    }
}

/// 画好的首字：一张图（放在这页 text container 的左上角，往下 3 点），字要躲开的几块。
struct CapitalArt {
    let image: UIImage
    let size: CGSize
    let exclusion: [UIBezierPath]
    /// 方框（或字）那一块有多高，从 container 顶上算；藤不算在里面。
    let boxHeight: CGFloat
    /// 连藤在内一共要多高。
    var height: CGFloat { size.height + 3 }

    static let top: CGFloat = 3
}

/// 用代码画的首字：金字、底纹、涡卷、叶子、小花，都是几何，白天夜里各一套颜色。
enum IlluminatedCapital {
    /// lineHeight 是正文一行的高度（字号、行距跟着阅读设置），方框按它算几行高；maxHeight 是这一页最多能给它多高（藤会截短）。
    static func make(_ letter: String, style: CapitalStyle, zh: Bool, dark: Bool, lineHeight: CGFloat,
                     maxHeight: CGFloat = .greatestFiniteMagnitude) -> CapitalArt {
        let chosen = zh ? CapitalStyle() : style
        let side = min(max((lineHeight * CGFloat(chosen.lines) - 4).rounded(), 40), 150)
        let stemX = min(side * 0.26, 24)
        var vine: CGFloat = 0
        if chosen.vine {
            vine = min(lineHeight * 5.5, maxHeight - side - CapitalArt.top - 6)
            if vine < lineHeight * 2 { vine = 0 }
        }
        let size = CGSize(width: side, height: side + vine)
        let format = UIGraphicsImageRendererFormat.preferred()
        format.opaque = false
        let image = UIGraphicsImageRenderer(size: size, format: format).image { _ in
            let box = CGRect(x: 0, y: 0, width: side, height: side)
            if vine > 0 { drawVine(x: stemX, from: side, length: vine, dark: dark) }
            drawFrame(chosen.frame, box: box, dark: dark)
            drawLetter(letter, style: chosen, zh: zh, box: box, dark: dark)
        }
        var exclusion = [UIBezierPath(rect: CGRect(x: 0, y: 0, width: side + 9, height: side + CapitalArt.top))]
        if vine > 0 {
            exclusion.append(UIBezierPath(rect: CGRect(x: 0, y: side + CapitalArt.top, width: stemX + 26, height: vine)))
        }
        return CapitalArt(image: image, size: size, exclusion: exclusion, boxHeight: side + CapitalArt.top)
    }

    // MARK: 颜色

    private static func gold(_ dark: Bool) -> UIColor { dark ? UIColor(hex6: 0xD9B565) : UIColor(hex6: 0xC39A45) }
    private static func edge(_ dark: Bool) -> UIColor { dark ? UIColor(hex6: 0x140F0D) : UIColor(hex6: 0x3B2A1C) }

    // MARK: 底框

    private static func drawFrame(_ frame: String, box: CGRect, dark: Bool) {
        let s = box.width
        let gold = gold(dark)
        func rect(_ inset: CGFloat, stroke: UIColor, width: CGFloat, fill: UIColor? = nil) {
            let path = UIBezierPath(rect: box.insetBy(dx: inset, dy: inset))
            if let fill { fill.setFill(); path.fill() }
            path.lineWidth = width
            stroke.setStroke()
            path.stroke()
        }
        switch frame {
        case "blue":
            rect(0.5, stroke: gold, width: 1, fill: dark ? UIColor(hex6: 0x2B4B53) : UIColor(hex6: 0x47757F))
            rect(3.5, stroke: gold.withAlphaComponent(0.7), width: 0.8)
            let swirl = dark ? UIColor(red: 0.86, green: 0.92, blue: 0.9, alpha: 0.38) : UIColor(red: 1, green: 0.98, blue: 0.93, alpha: 0.55)
            let k = s / 74
            let spots: [(CGFloat, CGFloat, CGFloat, CGFloat, CGFloat)] = [
                (16, 16, 9, 1, 0), (s / k - 16, 16, 9, -1, .pi), (16, s / k - 16, 9, -1, 0), (s / k - 16, s / k - 16, 9, 1, .pi),
                (s / k / 2, 10, 6, 1, .pi / 2), (s / k / 2, s / k - 10, 6, -1, -.pi / 2),
                (10, s / k / 2, 6, 1, 0), (s / k - 10, s / k / 2, 6, -1, .pi),
            ]
            for (x, y, r, dir, a) in spots {
                stroke(spiral(CGPoint(x: x * k, y: y * k), r * k, turns: 1.6, dir: dir, start: a), swirl, 1)
            }
        case "acanthus":
            rect(0.6, stroke: gold, width: 1.2, fill: dark ? UIColor(hex6: 0x3B302C) : UIColor(hex6: 0xF2E1D6))
            rect(4, stroke: gold, width: 0.7)
            let teal = dark ? UIColor(hex6: 0x6F9A95) : UIColor(hex6: 0x5F918C)
            let k = s / 100
            for (x, y, sx, sy) in [(0, 0, 1, 1), (s, 0, -1, 1), (0, s, 1, -1), (s, s, -1, -1)] as [(CGFloat, CGFloat, CGFloat, CGFloat)] {
                stroke(spiral(CGPoint(x: x + sx * 15 * k, y: y + sy * 15 * k), 9 * k, turns: 1.2, dir: sx * sy,
                              start: atan2(-sy, -sx)), teal, 1.6 * k)
                teal.withAlphaComponent(0.8).setFill()
                leaf(CGPoint(x: x + sx * 8 * k, y: y + sy * 26 * k), angle: atan2(sy * 0.9, sx * 0.4), length: 14 * k, width: 4 * k).fill()
                leaf(CGPoint(x: x + sx * 26 * k, y: y + sy * 8 * k), angle: atan2(sy * 0.4, sx * 0.9), length: 14 * k, width: 4 * k).fill()
                gold.setFill()
                UIBezierPath(ovalIn: CGRect(x: x + sx * 7 * k - 1.6, y: y + sy * 7 * k - 1.6, width: 3.2, height: 3.2)).fill()
            }
        case "panel":
            let panel = dark ? UIColor(red: 0.47, green: 0.59, blue: 0.47, alpha: 0.18) : UIColor(red: 0.43, green: 0.55, blue: 0.41, alpha: 0.16)
            rect(4, stroke: gold.withAlphaComponent(0.55), width: 0.8, fill: panel)
            let k = s / 86
            stroke(spiral(CGPoint(x: s - 12 * k, y: 14 * k), 8 * k, turns: 1.3, dir: -1, start: 0), gold, 1)
            stroke(spiral(CGPoint(x: s - 10 * k, y: s - 14 * k), 7 * k, turns: 1.3, dir: 1, start: .pi), gold, 1)
        case "none":
            break
        default:
            // 粉底方框：一圈纸色、一道淡金线。
            rect(0.5, stroke: gold, width: 1, fill: BookStyle.capFill(dark))
            rect(2.5, stroke: BookStyle.capRing(dark), width: 3)
            rect(4.5, stroke: gold.withAlphaComponent(0.6), width: 1)
        }
    }

    // MARK: 字

    private static func drawLetter(_ letter: String, style: CapitalStyle, zh: Bool, box: CGRect, dark: Bool) {
        let s = box.width
        let font: UIFont
        if zh {
            font = ReadingFont.zh.font(s * 0.65)
        } else if style.letter == "gothic", let gothic = UIFont(name: "UnifrakturMaguntia", size: s * 0.74) {
            font = gothic
        } else {
            font = UIFont(name: "IM_FELL_English_Roman", size: s * 0.8) ?? .systemFont(ofSize: s * 0.8)
        }
        let width = (letter as NSString).size(withAttributes: [.font: font]).width
        let y = zh ? box.midY - font.lineHeight / 2 : box.midY + font.capHeight / 2 - font.ascender
        let origin = CGPoint(x: box.midX - width / 2, y: y)

        var attributes: [NSAttributedString.Key: Any] = [.font: font]
        switch style.frame {
        case "pink":
            attributes[.foregroundColor] = BookStyle.capLetter(dark)
        case "acanthus":
            // 蓝字，右下垫一道金影。
            let offset = max(1.2, s * 0.016)
            (letter as NSString).draw(at: CGPoint(x: origin.x + offset, y: origin.y + offset),
                                      withAttributes: [.font: font, .foregroundColor: gold(dark)])
            attributes[.foregroundColor] = dark ? UIColor(hex6: 0x8FB6C8) : UIColor(hex6: 0x3E6F8A)
        default:
            attributes[.foregroundColor] = gold(dark)
            attributes[.strokeColor] = edge(dark)
            attributes[.strokeWidth] = -2.2
        }
        if zh { attributes = [.font: font, .foregroundColor: BookStyle.capLetter(dark)] }
        (letter as NSString).draw(at: origin, withAttributes: attributes)
    }

    // MARK: 藤

    /// 一根藤从方框底下沿左边往下垂：轻轻左右摆，两边交替长叶子，两朵小蓝花，末端卷一个圈。
    private static func drawVine(x: CGFloat, from top: CGFloat, length: CGFloat, dark: Bool) {
        let stem = dark ? UIColor(hex6: 0x9BB08E) : UIColor(hex6: 0x6F8A63)
        let leafColor = dark ? UIColor(hex6: 0x7F9B78) : UIColor(hex6: 0x7D9A72)
        let petal = dark ? UIColor(hex6: 0x8AA3C9) : UIColor(hex6: 0x7F9CC8)
        func sway(_ y: CGFloat) -> CGFloat { x + 6 * sin((y - top) / 22) }
        let end = top + length - 18
        let path = UIBezierPath()
        path.move(to: CGPoint(x: x, y: top - 4))
        var y = top
        while y <= end - 8 {
            path.addLine(to: CGPoint(x: sway(y), y: y))
            y += 2
        }
        let curl = spiral(CGPoint(x: sway(end - 8), y: end), 8, turns: 1.4, dir: 1, start: -.pi / 2)
        path.append(curl)
        path.lineWidth = 1.6
        path.lineCapStyle = .round
        stem.setStroke()
        path.stroke()

        leafColor.setFill()
        var k = 0
        var ly = top + 12
        while ly < end - 18 {
            let right = k % 2 == 0
            leaf(CGPoint(x: sway(ly), y: ly), angle: right ? -0.5 : .pi + 0.5, length: 13, width: 4).fill()
            ly += 17
            k += 1
        }
        for fy in [top + 58, top + 112] where fy < end - 16 {
            flower(at: CGPoint(x: sway(fy) + (fy == top + 58 ? 7 : -7), y: fy), radius: 3.2, petal: petal, core: gold(dark))
        }
    }

    // MARK: 几何

    /// 从外往里卷的涡卷。
    private static func spiral(_ center: CGPoint, _ radius: CGFloat, turns: CGFloat, dir: CGFloat, start: CGFloat) -> UIBezierPath {
        let path = UIBezierPath()
        let steps = 40
        for i in 0...steps {
            let t = CGFloat(i) / CGFloat(steps)
            let a = start + dir * t * turns * 2 * .pi
            let r = radius * (1 - t * 0.85)
            let point = CGPoint(x: center.x + r * cos(a), y: center.y + r * sin(a))
            if i == 0 { path.move(to: point) } else { path.addLine(to: point) }
        }
        return path
    }

    /// 一片叶子：两条弧围起来。
    private static func leaf(_ base: CGPoint, angle: CGFloat, length: CGFloat, width: CGFloat) -> UIBezierPath {
        let c = cos(angle), s = sin(angle)
        let tip = CGPoint(x: base.x + c * length, y: base.y + s * length)
        let mid = CGPoint(x: base.x + c * length / 2, y: base.y + s * length / 2)
        let n = CGPoint(x: -s * width, y: c * width)
        let path = UIBezierPath()
        path.move(to: base)
        path.addQuadCurve(to: tip, controlPoint: CGPoint(x: mid.x + n.x, y: mid.y + n.y))
        path.addQuadCurve(to: base, controlPoint: CGPoint(x: mid.x - n.x, y: mid.y - n.y))
        path.close()
        return path
    }

    private static func flower(at center: CGPoint, radius: CGFloat, petal: UIColor, core: UIColor) {
        petal.setFill()
        for i in 0..<5 {
            let a = CGFloat(i) * 2 * .pi / 5 - .pi / 2
            let r = radius * 0.75
            UIBezierPath(ovalIn: CGRect(x: center.x + cos(a) * radius - r, y: center.y + sin(a) * radius - r,
                                        width: r * 2, height: r * 2)).fill()
        }
        core.setFill()
        let r = radius * 0.55
        UIBezierPath(ovalIn: CGRect(x: center.x - r, y: center.y - r, width: r * 2, height: r * 2)).fill()
    }

    private static func stroke(_ path: UIBezierPath, _ color: UIColor, _ width: CGFloat) {
        path.lineWidth = width
        path.lineCapStyle = .round
        color.setStroke()
        path.stroke()
    }
}

// MARK: - 本篇设置里选首字

/// 本篇设置里的「首字」：上面一个小样，下面底框、字、大小、藤。
struct CapitalPicker: View {
    let storyID: String
    let letter: String
    @ObservedObject private var styles = CapitalStyles.shared
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        let style = styles.style(storyID)
        VStack(alignment: .leading, spacing: 0) {
            let art = IlluminatedCapital.make(letter, style: style, zh: false, dark: scheme == .dark,
                                              lineHeight: BookStyle.body(false).lineHeight + BookStyle.lineSpacing(false))
            Image(uiImage: art.image)
                .frame(maxWidth: .infinity, minHeight: 120)
                .padding(.vertical, 6)
                .accessibilityHidden(true)
            row("底框") {
                BedtimeChips(options: CapitalStyle.frames, selected: style.frame) { value in update { $0.frame = value } }
            }
            row("字") {
                BedtimeChips(options: CapitalStyle.letters, selected: style.letter) { value in update { $0.letter = value } }
            }
            row("大小") {
                BedtimeChips(options: CapitalStyle.sizes, selected: style.lines) { value in update { $0.lines = value } }
            }
            Toggle("藤蔓", isOn: Binding(get: { style.vine }, set: { on in update { $0.vine = on } }))
                .font(.system(size: 15))
                .foregroundStyle(Theme.text)
                .tint(Theme.send)
                .padding(.horizontal, 4)
                .padding(.top, 14)
        }
    }

    private func update(_ change: (inout CapitalStyle) -> Void) {
        var style = styles.style(storyID)
        change(&style)
        styles.set(storyID, style)
    }

    private func row<Content: View>(_ title: String, @ViewBuilder content: () -> Content) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(title).font(.system(size: 13)).foregroundStyle(Theme.dim).padding(.horizontal, 4)
            content()
        }
        .padding(.top, 12)
    }
}

// MARK: - 书上的按钮：半透明玻璃

/// 书上浮着的按钮、菜单、悬浮球垫的那层玻璃：透得见底下的纸，深浅照阅读设置里的「按钮」。
struct BookGlass<S: InsettableShape>: View {
    let shape: S
    @AppStorage(BookGlassLevel.key) private var level = BookGlassLevel.standard

    var body: some View {
        BackdropBlur(radius: (BlurLevel(rawValue: level) ?? .light).px)
            .clipShape(shape)
            .glassRim(shape)
    }
}

enum BookGlassLevel {
    static let key = "storyBookGlass"
    static let standard = BlurLevel.light.rawValue
    /// 「关」也留着一圈边，看得出按钮在哪。
    static let options: [(Int, String)] = BlurLevel.allCases.map { ($0.rawValue, $0.label) }
}
