import SwiftUI
import UIKit

// 睡前故事那几页设置的样子，跟书是一套：书页纸、墨色字、IM Fell 标题、金色小型大写的标签、
// 淡金的钢笔横线、钢笔勾。日 / 夜跟着书（阅读设置里的日夜按钮），不跟 app。
// 横线、勾、页眉、花饰都是生图画的（tools/imagegen.py），在 Assets 里各有日、夜两张。

/// 书上的几种颜色，跟 BookStyle 同一套值。
struct BookColors {
    let dark: Bool
    var ink: Color { Color(hex: dark ? 0xEADFCE : 0x4A3B33) }
    var dim: Color { Color(hex: dark ? 0xBBA994 : 0x8A7868) }
    var meta: Color { Color(hex: dark ? 0xA8957F : 0x9A8670) }
    var gold: Color { Color(hex: dark ? 0xC9A45A : 0xB08A3E) }
    /// 描金框的外圈、点隔开的小圆点：淡一半的金。
    var faint: Color { gold.opacity(dark ? 0.5 : 0.55) }
    var warn: Color { Color(hex: dark ? 0xE59A84 : 0xA4412F) }
    var paper: Color { Color(hex: dark ? 0x2C2521 : 0xF3E8D7) }
}

extension ColorScheme {
    var book: BookColors { BookColors(dark: self == .dark) }
}

/// 书用的字：标题 IM Fell，标签 IM Fell 小型大写，正文 EB Garamond；中文（聊天名、指令名、故事名）落到宋体。
enum BookFont {
    static func title(_ size: CGFloat) -> Font { make("IM_FELL_English_Roman", size) }
    static func caps(_ size: CGFloat) -> Font { make("IM_FELL_English_SC", size) }
    static func body(_ size: CGFloat) -> Font { make("EBGaramond-Regular", size) }
    static func italic(_ size: CGFloat) -> Font { make("EBGaramond-Italic", size) }

    private static func make(_ name: String, _ size: CGFloat) -> Font {
        let song = UIFontDescriptor(name: "STSongti-SC-Regular", size: size)
        let descriptor = UIFontDescriptor(name: name, size: size).addingAttributes([.cascadeList: [song]])
        return Font(UIFont(descriptor: descriptor, size: size))
    }
}

/// 书的日夜：阅读设置里选了白天 / 夜里就照那个，没选跟着系统。
struct BookScheme: ViewModifier {
    @AppStorage(ReadingSettingsSheet.appearanceKey) private var appearance = "system"
    @Environment(\.colorScheme) private var system

    func body(content: Content) -> some View {
        content.environment(\.colorScheme, appearance == "dark" ? .dark : appearance == "light" ? .light : system)
    }
}

extension View {
    func bookScheme() -> some View { modifier(BookScheme()) }
}

/// 页面自己的 body 里（还在 BookPage 外面）要书的颜色时用：`var book = BookTone()`（别写 private，不然页面的初始化也跟着变成私有），`book.colors.dim`。
struct BookTone: DynamicProperty {
    @AppStorage(ReadingSettingsSheet.appearanceKey) private var appearance = "system"
    @Environment(\.colorScheme) private var system

    var colors: BookColors {
        BookColors(dark: appearance == "dark" || (appearance != "light" && system == .dark))
    }
}

/// 铺满的书页纸。
struct BookPaper: View {
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        Image(scheme == .dark ? "PaperNight" : "PaperDay")
            .resizable(resizingMode: .tile)
            .background(scheme.book.paper)
    }
}

// MARK: - 页

/// 一页设置：左上返回箭头，下面居中的标题（可以带页眉、副标题、分隔花饰），再往下是内容；
/// 外面套了 saveBar 的话，改了内容最下面出现描金框的 Save。顶上一条纸色的底，往下滚时内容在那里淡出，
/// 不会跟返回箭头、状态栏叠在一起。
struct BookPage<Content: View>: View {
    enum Ornament { case headband, divider, none }

    let title: String
    var subtitle = ""
    var ornament = Ornament.divider
    /// 改了在最下面放 Save；页面自己摆 BookSaveButton 时关掉。
    var autoSave = true
    @ViewBuilder var content: Content

    var body: some View {
        BookPageBody(title: title, subtitle: subtitle, ornament: ornament, autoSave: autoSave, content: content)
            .bookScheme()
    }
}

/// 外面套了 saveBar、改过了才出现的 Save。
struct BookSaveButton: View {
    var kind = BookButton.Kind.primary
    @Environment(\.pageSave) private var pageSave

    var body: some View {
        if let pageSave, pageSave.dirty {
            BookButton(title: pageSave.title, kind: kind, busy: pageSave.saving) { pageSave.save() }
                .transition(.opacity)
        }
    }
}

enum BookKeyboard {
    static func dismiss() {
        UIApplication.shared.sendAction(#selector(UIResponder.resignFirstResponder), to: nil, from: nil, for: nil)
    }
}

private struct BookPageBody<Content: View>: View {
    let title: String
    let subtitle: String
    let ornament: BookPage<Content>.Ornament
    let autoSave: Bool
    let content: Content

    @Environment(\.dismiss) private var dismiss
    @Environment(\.pageSave) private var pageSave
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        let c = scheme.book
        ScrollView {
            VStack(alignment: .leading, spacing: 0) {
                header
                content
                if autoSave, let pageSave, pageSave.dirty {
                    BookSaveButton()
                        .frame(width: 210)
                        .frame(maxWidth: .infinity)
                        .padding(.top, 34)
                }
            }
            .animation(.easeOut(duration: 0.18), value: pageSave?.dirty ?? false)
            .padding(.horizontal, 30)
            .padding(.bottom, 48)
            // 点页面上空白的地方收键盘（按钮、输入框照旧自己接）。
            .background { Color.clear.contentShape(Rectangle()).onTapGesture { BookKeyboard.dismiss() } }
        }
        .scrollDismissesKeyboard(.interactively)
        .foregroundStyle(c.ink)
        .tint(c.gold)
        .background(BookPaper().ignoresSafeArea().onTapGesture { BookKeyboard.dismiss() })
        .safeAreaInset(edge: .top, spacing: 0) {
            HStack {
                Button { if let pageSave { pageSave.leave() } else { dismiss() } } label: {
                    Image(systemName: "chevron.left")
                        .font(.system(size: 18, weight: .medium))
                        .foregroundStyle(c.ink)
                        .frame(width: 40, height: 40)
                }
                .accessibilityLabel("Back")
                Spacer()
            }
            .padding(.horizontal, 12)
            .padding(.bottom, 6)
            .background {
                BookPaper()
                    .mask(LinearGradient(stops: [.init(color: .black, location: 0), .init(color: .black, location: 0.72),
                                                 .init(color: .clear, location: 1)],
                                         startPoint: .top, endPoint: .bottom))
                    .ignoresSafeArea(edges: .top)
            }
        }
    }

    @ViewBuilder private var header: some View {
        let c = scheme.book
        VStack(spacing: 0) {
            if ornament == .headband {
                Image(scheme == .dark ? "BookHeadbandNight" : "BookHeadbandDay")
                    .resizable()
                    .scaledToFit()
                    .padding(.top, 4)
                    .padding(.bottom, 10)
                    .accessibilityHidden(true)
            }
            Text(title)
                .font(BookFont.title(ornament == .headband ? 34 : 30))
                .multilineTextAlignment(.center)
                .lineLimit(3)
            if !subtitle.isEmpty {
                Text(subtitle)
                    .font(BookFont.italic(14.5))
                    .foregroundStyle(c.dim)
                    .padding(.top, 5)
            }
            if ornament == .divider {
                BookDivider().padding(.top, 20)
            }
        }
        .frame(maxWidth: .infinity)
        .padding(.top, 6)
        .padding(.bottom, ornament == .headband ? 14 : 22)
    }
}

/// 两段之间的小花饰。
struct BookDivider: View {
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        Image(scheme == .dark ? "BookDividerNight" : "BookDividerDay")
            .resizable()
            .scaledToFit()
            .frame(maxWidth: 220)
            .frame(maxWidth: .infinity)
            .accessibilityHidden(true)
    }
}

// MARK: - 字

/// 一项的名字：金色小型大写。
struct BookLabel: View {
    let text: String
    var bottom: CGFloat = 6
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        Text(text)
            .font(BookFont.caps(14.5))
            .tracking(1.1)
            .foregroundStyle(scheme.book.gold)
            .lineLimit(1)
            .fixedSize()
            .padding(.bottom, bottom)
            .accessibilityAddTraits(.isHeader)
    }
}

/// 一章里分的段（Headpiece、Specimens）：比标签大一号的 Fell；右边可以跟一句小斜体（Studio ready、合计多少 tokens）。
struct BookHeading: View {
    let text: String
    var top: CGFloat = 26
    var trailing = ""
    var warn = false
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 12) {
            Text(text)
                .font(BookFont.title(23))
                .accessibilityAddTraits(.isHeader)
            Spacer(minLength: 0)
            if !trailing.isEmpty {
                Text(trailing)
                    .font(BookFont.italic(14.5).monospacedDigit())
                    .foregroundStyle(warn ? scheme.book.warn : scheme.book.meta)
                    .multilineTextAlignment(.trailing)
                    .lineLimit(warn ? 3 : 1)
                    .minimumScaleFactor(0.8)
            }
        }
        .padding(.top, top)
        .padding(.bottom, 6)
    }
}

/// 一行状态、数：小斜体。
struct BookMeta: View {
    let text: String
    var warn = false
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        Text(text)
            .font(BookFont.italic(14.5))
            .foregroundStyle(warn ? scheme.book.warn : scheme.book.meta)
            .fixedSize(horizontal: false, vertical: true)
            .padding(.top, 5)
    }
}

/// 一项，像书的目录页：左边金色小型大写的名字，中间一行虚点，右边现在的值（点开再选）。
/// 一行放不下（选项多、值长）就名字在上、内容另起一行，不画虚点；stacked 是一直这样（滑杆、一长段字）。
/// note 是值下面靠右的一行小斜体（模型、换算成多少字）；noteInset 让它对齐到值而不是小箭头。
struct BookField<Content: View>: View {
    let label: String
    var note = ""
    var warn = false
    var noteInset: CGFloat = 19
    var stacked = false
    @ViewBuilder var content: Content
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        Group {
            if stacked {
                BookNoteBelow(trailing: false) { stackedRow; noteText(trailing: false) }
            } else {
                ViewThatFits(in: .horizontal) {
                    BookNoteBelow(trailing: true) {
                        HStack(alignment: .firstTextBaseline, spacing: 0) {
                            BookLabel(text: label, bottom: 0)
                            BookLeader().padding(.horizontal, 9)
                            content.fixedSize(horizontal: true, vertical: false)
                        }
                        noteText(trailing: true).padding(.trailing, noteInset)
                    }
                    BookNoteBelow(trailing: false) { stackedRow; noteText(trailing: false) }
                }
            }
        }
        .padding(.vertical, 8)
    }

    private var stackedRow: some View {
        VStack(alignment: .leading, spacing: 0) {
            BookLabel(text: label)
            content
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    @ViewBuilder private func noteText(trailing: Bool) -> some View {
        if !note.isEmpty {
            Text(note)
                .font(BookFont.italic(13.5))
                .foregroundStyle(warn ? scheme.book.warn : scheme.book.meta)
                .multilineTextAlignment(trailing ? .trailing : .leading)
                .fixedSize(horizontal: false, vertical: true)
                .padding(.top, 1)
        }
    }
}

/// 一行，下面一行小字：放不放得下只看上面那行，小字照这个宽度折行，靠右（目录式）或靠左（另起一行时）。
struct BookNoteBelow: Layout {
    var trailing: Bool

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        guard let first = subviews.first else { return .zero }
        let top = first.sizeThatFits(proposal)
        let width = proposal.width.flatMap { $0.isFinite ? $0 : nil } ?? top.width
        let below = subviews.count > 1 ? subviews[1].sizeThatFits(ProposedViewSize(width: width, height: nil)).height : 0
        return CGSize(width: width, height: top.height + below)
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        guard let first = subviews.first else { return }
        let wide = ProposedViewSize(width: bounds.width, height: nil)
        let top = first.sizeThatFits(wide)
        first.place(at: bounds.origin, proposal: ProposedViewSize(width: bounds.width, height: top.height))
        guard subviews.count > 1 else { return }
        let size = subviews[1].sizeThatFits(wide)
        let x = trailing ? bounds.maxX - size.width : bounds.minX
        subviews[1].place(at: CGPoint(x: x, y: bounds.minY + top.height), proposal: ProposedViewSize(size))
    }
}

/// 名字和值之间的一行细虚点，在小写字母腰部的高度。
struct BookLeader: View {
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        LeaderLine()
            .stroke(scheme.book.faint, style: StrokeStyle(lineWidth: 1.2, dash: [1.2, 1.9]))
            .frame(minWidth: 12, maxWidth: .infinity, minHeight: 1.2, maxHeight: 1.2)
            .alignmentGuide(.firstTextBaseline) { $0[.bottom] + 4.5 }
            .accessibilityHidden(true)
    }

    private struct LeaderLine: Shape {
        func path(in rect: CGRect) -> Path {
            Path { p in
                p.move(to: CGPoint(x: rect.minX, y: rect.midY))
                p.addLine(to: CGPoint(x: rect.maxX, y: rect.midY))
            }
        }
    }
}

// MARK: - 钢笔

/// 钢笔划的一道横线：两头尖、中间略粗，淡金色。宽度跟着外面。
struct PenLine: View {
    var height: CGFloat = 1.9
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        Image(scheme == .dark ? "PenLineNight" : "PenLineDay")
            .resizable()
            .frame(maxWidth: .infinity, minHeight: height, maxHeight: height)
            .accessibilityHidden(true)
    }
}

extension View {
    /// 字下面划一道钢笔线。
    func penUnderline(_ on: Bool = true, gap: CGFloat = 4) -> some View {
        overlay(alignment: .bottom) {
            PenLine(height: 1.8).offset(y: gap).opacity(on ? 1 : 0)
        }
    }
}

/// 钢笔打的勾。勾上时从左往右很快地写出来；去掉时直接没了。
struct PenTick: View {
    let on: Bool
    var width: CGFloat = 22
    @Environment(\.colorScheme) private var scheme
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var reveal: Double = 0

    var body: some View {
        let dark = scheme == .dark, gold = scheme.book.gold
        ZStack {
            PencilMark(stroke: PencilStroke.ring(diameter: width * 0.5, seed: 5, dark: dark), progress: 1, color: gold)
                .opacity(on ? 0 : 1)
            PencilMark(stroke: PencilStroke.tick(width: width * 0.9, height: width * 0.68, seed: 3, dark: dark),
                       progress: reveal, color: gold)
                .opacity(reveal > 0 ? 1 : 0)
        }
        .frame(width: width, height: width * 0.77)
        .animation(.easeOut(duration: 0.15), value: on)
        .onAppear { reveal = on ? 1 : 0 }
        .onChange(of: on) { _, now in
            if now && !reduceMotion {
                withAnimation(.easeOut(duration: 0.22)) { reveal = 1 }
            } else {
                var plain = Transaction()
                plain.disablesAnimations = true
                withTransaction(plain) { reveal = now ? 1 : 0 }
            }
        }
        .accessibilityHidden(true)
    }
}

/// 可以勾的一行：名字，右边小字（tokens 之类），最右钢笔勾。没勾的名字淡一点。
struct BookTickRow: View {
    let title: String
    var detail = ""
    let on: Bool
    /// 缩进一级的子项（指令一条一条）：小一号。
    var child = false
    let toggle: () -> Void
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        let c = scheme.book
        Button(action: toggle) {
            HStack(alignment: .firstTextBaseline, spacing: 10) {
                Text(title)
                    .font(BookFont.body(child ? 16 : 17.5))
                    .foregroundStyle(on ? c.ink : c.dim)
                    .multilineTextAlignment(.leading)
                Spacer(minLength: 8)
                if !detail.isEmpty {
                    Text(detail)
                        .font(BookFont.italic(14.5).monospacedDigit())
                        .foregroundStyle(c.meta)
                        .lineLimit(1)
                }
                PenTick(on: on, width: child ? 18 : 22)
                    .alignmentGuide(.firstTextBaseline) { $0[.bottom] - 2 }
            }
            .padding(.leading, child ? 18 : 0)
            .padding(.vertical, child ? 5 : 8)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(on ? .isSelected : [])
    }
}

// MARK: - 选

/// 收起来的选择：现在的值（后面可以跟一段淡字）和一个金色小箭头；点开是系统菜单。放在 BookField 的右边。
struct BookMenu<Items: View>: View {
    let value: String
    var note = ""
    @ViewBuilder var items: Items
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        let c = scheme.book
        Menu { items } label: {
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                (Text(value).foregroundColor(c.ink)
                    + Text(note.isEmpty ? "" : " " + note).foregroundColor(c.dim))
                    .font(BookFont.body(17.5))
                    .lineLimit(1)
                    .truncationMode(.middle)
                Image(systemName: "chevron.down")
                    .font(.system(size: 10.5, weight: .regular))
                    .foregroundStyle(c.gold)
                    .frame(width: 11)
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
    }
}

/// 从几个里选一个，收起来。
struct BookPicker<ID: Hashable>: View {
    let options: [(ID, String)]
    let selected: ID
    var note = ""
    let pick: (ID) -> Void

    var body: some View {
        BookMenu(value: options.first { $0.0 == selected }?.1 ?? "", note: note) {
            Picker(selection: Binding(get: { selected }, set: { pick($0) })) {
                ForEach(options.indices, id: \.self) { i in Text(options[i].1).tag(options[i].0) }
            } label: { EmptyView() }
            .pickerStyle(.inline)
        }
    }
}

/// 只有两三个、又短的选项：摆在一行，点隔开；选中的是墨色、下面一道钢笔线，其余淡色。
struct BookChoices<ID: Hashable>: View {
    let options: [(ID, String)]
    let selected: ID
    /// 选项之间留得开：选中的外面要画一个扁圈。
    var spacing: CGFloat = 26
    let pick: (ID) -> Void
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        let c = scheme.book
        HStack(alignment: .firstTextBaseline, spacing: spacing) {
            ForEach(options.indices, id: \.self) { i in
                let on = options[i].0 == selected
                Button { pick(options[i].0) } label: {
                    Text(options[i].1)
                        .foregroundStyle(on ? c.ink : c.dim)
                        .padding(.vertical, 4)
                        .background(PencilCircle(on: on, seed: PencilStroke.seed(options[i].1)))
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityAddTraits(on ? .isSelected : [])
            }
        }
        .padding(.leading, 8)
        .font(BookFont.body(17.5))
        .animation(.easeOut(duration: 0.15), value: selected)
    }
}

/// 可以多选的一串（纸条上想听哪种）：放不下就折行，选中的外面画一个扁圈。
struct BookTagPicker: View {
    let options: [(key: String, name: String)]
    let selected: [String]
    let toggle: (String) -> Void
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        let c = scheme.book
        FlowLayout(spacing: 28, lineSpacing: 12) {
            ForEach(options, id: \.key) { option in
                let on = selected.contains(option.key)
                Button { toggle(option.key) } label: {
                    Text(option.name)
                        .foregroundStyle(on ? c.ink : c.dim)
                        .padding(.vertical, 4)
                        .background(PencilCircle(on: on, seed: PencilStroke.seed(option.name)))
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityAddTraits(on ? .isSelected : [])
            }
        }
        .font(BookFont.body(17.5))
        .animation(.easeOut(duration: 0.15), value: selected)
    }
}

/// 一格一格的拖条（阅读里的字号）：轨道是那道钢笔线，下面淡淡的刻度，拖的是一个笔尖，按住时笔尖稍微大一点。
struct BookStepSlider: View {
    let range: ClosedRange<Int>
    let value: Int
    let set: (Int) -> Void
    var label = "Size"
    @GestureState private var held = false
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        let c = scheme.book
        GeometryReader { geo in
            let width = max(geo.size.width, 1)
            let last = max(range.count - 1, 1)
            let x = width * CGFloat(value - range.lowerBound) / CGFloat(last)
            let lineY = geo.size.height * 0.62
            ZStack(alignment: .topLeading) {
                PenLine(height: 1.9)
                    .frame(width: width)
                    .position(x: width / 2, y: lineY)
                ForEach(0...last, id: \.self) { i in
                    Rectangle()
                        .fill(c.faint)
                        .frame(width: 1, height: 4)
                        .position(x: width * CGFloat(i) / CGFloat(last), y: lineY + 6)
                }
                BookNib()
                    .fill(c.gold, style: FillStyle(eoFill: true))
                    .frame(width: 16, height: 27)
                    .scaleEffect(held ? 1.15 : 1, anchor: .bottom)
                    .position(x: x, y: lineY - 13)
                    .animation(.spring(response: 0.22, dampingFraction: 1), value: value)
            }
            .contentShape(Rectangle())
            .gesture(
                DragGesture(minimumDistance: 0)
                    .updating($held) { _, state, _ in state = true }
                    .onChanged { drag in
                        let f = min(max(drag.location.x / width, 0), 1)
                        let step = range.lowerBound + Int((f * CGFloat(last)).rounded())
                        guard step != value else { return }
                        UISelectionFeedbackGenerator().selectionChanged()
                        set(step)
                    }
            )
        }
        .frame(height: 44)
        .animation(.easeOut(duration: 0.15), value: held)
        .accessibilityElement()
        .accessibilityLabel(label)
        .accessibilityValue(String(value))
        .accessibilityAdjustableAction { direction in
            switch direction {
            case .increment: if value < range.upperBound { set(value + 1) }
            case .decrement: if value > range.lowerBound { set(value - 1) }
            @unknown default: break
            }
        }
    }
}

/// 钢笔尖：尖朝下，中间一道缝、一个小孔（镂空，露出纸）。按 18×30 画，随框缩放。
struct BookNib: Shape {
    func path(in rect: CGRect) -> Path {
        let sx = rect.width / 18, sy = rect.height / 30
        func p(_ x: CGFloat, _ y: CGFloat) -> CGPoint { CGPoint(x: rect.minX + x * sx, y: rect.minY + y * sy) }
        var path = Path()
        path.move(to: p(9, 29))
        path.addLine(to: p(2.5, 14))
        path.addQuadCurve(to: p(5, 4), control: p(2, 8))
        path.addLine(to: p(5, 1))
        path.addLine(to: p(13, 1))
        path.addLine(to: p(13, 4))
        path.addQuadCurve(to: p(15.5, 14), control: p(16, 8))
        path.closeSubpath()
        path.addEllipse(in: CGRect(origin: p(7.3, 10.3), size: CGSize(width: 3.4 * sx, height: 3.4 * sy)))
        path.addRect(CGRect(origin: p(8.45, 13.7), size: CGSize(width: 1.1 * sx, height: 13.8 * sy)))
        return path
    }
}

// MARK: - 目录、按钮

/// 目录里的一章：罗马数字、章名、下面一行斜体写现在选的是什么，右边小箭头；下面一道钢笔线。
struct BookChapterRow: View {
    let numeral: String
    let title: String
    let summary: String
    var last = false
    let open: () -> Void
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        let c = scheme.book
        Button(action: open) {
            VStack(spacing: 0) {
                HStack(alignment: .firstTextBaseline, spacing: 0) {
                    Text(numeral)
                        .font(BookFont.caps(15))
                        .foregroundStyle(c.gold)
                        .frame(width: 36, alignment: .leading)
                    VStack(alignment: .leading, spacing: 3) {
                        Text(title).font(BookFont.title(23)).foregroundStyle(c.ink)
                        if !summary.isEmpty {
                            Text(summary)
                                .font(BookFont.italic(15))
                                .foregroundStyle(c.dim)
                                .multilineTextAlignment(.leading)
                                .lineLimit(2)
                        }
                    }
                    Spacer(minLength: 8)
                    Image(systemName: "chevron.right")
                        .font(.system(size: 12, weight: .medium))
                        .foregroundStyle(c.gold)
                }
                .padding(.vertical, 16)
                if !last { PenLine() }
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(BedtimePressStyle())
    }
}

/// 书上的按钮。primary 是描金双线框（Save、Tell this one）；plain 是一道淡金细框；danger 只有一行红褐色斜体字。
struct BookButton: View {
    enum Kind { case primary, plain, danger }
    let title: String
    var kind = Kind.plain
    var busy = false
    let action: () -> Void
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        let c = scheme.book
        Button(action: action) {
            Group {
                if kind == .danger {
                    Text(title).font(BookFont.italic(16)).foregroundStyle(c.warn)
                } else {
                    Text(title).font(BookFont.caps(16.5)).tracking(kind == .primary ? 2 : 1).foregroundStyle(c.ink)
                }
            }
            .frame(maxWidth: .infinity)
            .padding(.vertical, 12)
            .background {
                if kind != .danger {
                    Rectangle().strokeBorder(kind == .primary ? c.gold : c.faint, lineWidth: 1)
                }
            }
            .padding(kind == .primary ? 4 : 0)
            .overlay {
                if kind == .primary { Rectangle().strokeBorder(c.faint, lineWidth: 1) }
            }
            .contentShape(Rectangle())
            .opacity(busy ? 0.4 : 1)
        }
        .buttonStyle(BedtimePressStyle())
        .disabled(busy)
    }
}

/// 写字的地方：Garamond，下面一道钢笔线。
/// 要写字的地方：「What to tell:」一直留着，后面空着时放一个笔尖图标，写了字就换成字。
struct BookTextField: View {
    let label: String
    @Binding var text: String
    var lines: ClosedRange<Int> = 1...1
    var focus: FocusState<Bool>.Binding? = nil
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 8) {
            Text(label + ":")
                .font(BookFont.body(17.5))
                .foregroundStyle(scheme.book.dim)
                .fixedSize()
            field
                .overlay(alignment: .topLeading) {
                    if text.isEmpty {
                        BookPenIcon().offset(y: -1).allowsHitTesting(false)
                    }
                }
        }
    }

    @ViewBuilder private var field: some View {
        let base = TextField("", text: $text, axis: .vertical)
            .lineLimit(lines)
            .font(BookFont.body(17.5))
            .foregroundStyle(scheme.book.ink)
            .accessibilityLabel(label)
        if let focus { base.focused(focus) } else { base }
    }
}
