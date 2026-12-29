import SwiftUI

/// 记忆页里的一张记忆卡（原话那种）：上面一行「这段在讲什么」和定位，下面一个时间，
/// 再下面是原话，像聊天页一样她的靠右、他的靠左，同一个人连着说只写一次名字。
struct BookmarkCardView: View {
    let card: MemoryCard
    let assistantName: String
    var onEdit: () -> Void = {}
    var onSource: () -> Void = {}
    var onDelete: () -> Void = {}
    @Environment(\.memoryLocate) private var locate
    @State private var actionsOpen = false

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            VStack(alignment: .leading, spacing: 3) {
                HStack(alignment: .firstTextBaseline, spacing: 8) {
                    Text(BookmarkCardView.title(card))
                        .font(.system(size: 14.5, weight: card.labelState == "pending" || card.label.isEmpty ? .regular : .medium))
                        .foregroundStyle(card.label.isEmpty ? Theme.dim : Theme.text)
                        .frame(maxWidth: .infinity, alignment: .leading)
                    MemoryLocateButton { locate(card, false) }
                }
                if let first = card.lines.first {
                    Text(first.made.formatted(date: .abbreviated, time: .shortened))
                        .font(.system(size: 11))
                        .foregroundStyle(Theme.dim)
                }
            }
            // 只露前几句、每句最多三行；全部的在「看原文」里。
            MemoryChatLines(lines: Array(card.lines.prefix(Self.previewLines)))
            if !card.why.isEmpty {
                Text("为什么记：" + card.why)
                    .font(.system(size: 13))
                    .foregroundStyle(Theme.dim)
            }
            HStack {
                Button(action: onSource) {
                    HStack(spacing: 3) {
                        Text("看原文")
                        Image(systemName: "chevron.right").font(.system(size: 10, weight: .semibold))
                    }
                    .font(.system(size: 12.5))
                    .foregroundStyle(Theme.dim)
                }
                .buttonStyle(.plain)
                Spacer()
                Button {
                    withAnimation(.easeOut(duration: 0.2)) { actionsOpen.toggle() }
                } label: {
                    Image(systemName: actionsOpen ? "chevron.up" : "ellipsis")
                        .font(.system(size: 14))
                        .foregroundStyle(Theme.dim)
                        .frame(width: 28, height: 22)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityLabel(actionsOpen ? "收起操作" : "更多操作")
            }
            if actionsOpen {
                HStack(spacing: 8) {
                    Button("编辑", action: onEdit)
                        .buttonStyle(MemoryButtonStyle(kind: .normal))
                    Button("删除", action: onDelete)
                        .buttonStyle(MemoryButtonStyle(kind: .danger))
                }
                .transition(.opacity)
            }
        }
        .padding(16)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: 22, style: .continuous).fill(MemoryStyle.card))
        .overlay(RoundedRectangle(cornerRadius: 22, style: .continuous).stroke(MemoryStyle.border, lineWidth: 1))
    }

    static let previewLines = 3

    /// 概括还在写、没写出来时说什么。
    static func title(_ card: MemoryCard) -> String {
        if !card.label.isEmpty { return card.label }
        return card.labelState == "pending" ? "正在概括…" : "没概括出来，点这里自己写一句"
    }
}

/// 改书签：概括、为什么记；每句原话旁边一个 ×，去掉就是从书签里拿掉这一句。
struct BookmarkEditor: View {
    let card: MemoryCard
    let assistantName: String
    let onSave: (_ label: String, _ why: String) async -> Void
    let onRemoveLine: (BookmarkLine) async -> Void
    let onCancel: () -> Void
    @State private var label: String
    @State private var why: String
    @State private var saving = false
    @State private var askDiscard = false

    private var dirty: Bool { label != card.label || why != card.why }

    private func saveNow() async -> Bool {
        saving = true
        await onSave(label, why)
        saving = false
        return true
    }

    init(card: MemoryCard, assistantName: String,
         onSave: @escaping (_ label: String, _ why: String) async -> Void,
         onRemoveLine: @escaping (BookmarkLine) async -> Void,
         onCancel: @escaping () -> Void) {
        self.card = card
        self.assistantName = assistantName
        self.onSave = onSave
        self.onRemoveLine = onRemoveLine
        self.onCancel = onCancel
        _label = State(initialValue: card.label)
        _why = State(initialValue: card.why)
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("编辑记忆卡")
                .font(.system(size: 15, weight: .semibold))
                .foregroundStyle(Theme.text)
            field("这段在讲什么") {
                TextField("一句话就好", text: $label, axis: .vertical)
                    .lineLimit(1...3)
            }
            field("为什么记（可以不写）") {
                TextField("", text: $why, axis: .vertical)
                    .lineLimit(2...6)
            }
            VStack(alignment: .leading, spacing: 8) {
                Text("原话")
                    .font(.system(size: 12))
                    .foregroundStyle(Theme.dim)
                ForEach(card.lines) { line in
                    HStack(alignment: .top, spacing: 8) {
                        VStack(alignment: .leading, spacing: 2) {
                            Text(line.role == "user" ? "Morry" : assistantName)
                                .font(.system(size: 11))
                                .foregroundStyle(Theme.dim)
                            Text(line.content)
                                .font(.system(size: 13.5))
                                .foregroundStyle(Theme.text)
                                .lineLimit(3)
                        }
                        Spacer(minLength: 0)
                        if card.lines.count > 1 {
                            Button {
                                Task { await onRemoveLine(line) }
                            } label: {
                                Image(systemName: "xmark")
                                    .font(.system(size: 11, weight: .semibold))
                                    .foregroundStyle(Theme.dim)
                                    .frame(width: 26, height: 26)
                                    .contentShape(Rectangle())
                            }
                            .buttonStyle(.plain)
                            .accessibilityLabel("从记忆卡里去掉这一句")
                        }
                    }
                }
            }
            HStack(spacing: 10) {
                if dirty {
                    Button(saving ? "正在保存…" : "保存") { Task { _ = await saveNow() } }
                        .buttonStyle(MemoryButtonStyle(kind: .primary))
                        .disabled(saving)
                }
                Button("取消") { if dirty { askDiscard = true } else { onCancel() } }
                    .buttonStyle(MemoryButtonStyle(kind: .quiet))
            }
            .discardDialog($askDiscard, save: { Task { _ = await saveNow() } }, discard: onCancel)
        }
        .inlineEdit("bookmark-" + card.id, dirty: dirty, save: saveNow)
        .padding(16)
        .background(RoundedRectangle(cornerRadius: 22, style: .continuous).fill(MemoryStyle.card))
        .overlay(RoundedRectangle(cornerRadius: 22, style: .continuous).stroke(MemoryStyle.border, lineWidth: 1))
    }

    private func field<Content: View>(_ title: String, @ViewBuilder _ content: () -> Content) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(title)
                .font(.system(size: 12))
                .foregroundStyle(Theme.dim)
            content()
                .font(.system(size: 14.5))
                .foregroundStyle(Theme.text)
                .padding(.horizontal, 12)
                .padding(.vertical, 9)
                .background(RoundedRectangle(cornerRadius: 12, style: .continuous).fill(MemoryStyle.field))
        }
    }
}

/// 在聊天里勾好几句以后点「收进记忆」：看一眼选了哪几句，想写就写一句为什么记。
struct BookmarkComposeSheet: View {
    @EnvironmentObject private var store: ChatStore
    @Environment(\.dismiss) private var dismiss
    let messages: [Message]
    let onDone: () -> Void
    @State private var why = ""
    @State private var saving = false

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    VStack(alignment: .leading, spacing: 10) {
                        ForEach(messages) { message in
                            VStack(alignment: .leading, spacing: 2) {
                                Text(message.kind == .me ? "Morry" : (store.assistant?.name ?? "Cloudy"))
                                    .font(.system(size: 11.5))
                                    .foregroundStyle(Theme.dim)
                                Text(message.text)
                                    .font(.system(size: 14))
                                    .foregroundStyle(Theme.text)
                                    .lineLimit(4)
                            }
                        }
                    }
                    .padding(.leading, 10)
                    .overlay(alignment: .leading) {
                        Capsule().fill(Theme.accent.opacity(0.45)).frame(width: 2.5)
                    }
                    TextField("为什么记（可以不写）", text: $why, axis: .vertical)
                        .lineLimit(2...6)
                        .font(.system(size: 15))
                        .padding(12)
                        .background(RoundedRectangle(cornerRadius: 14, style: .continuous).fill(MemoryStyle.field))
                    Text("收好以后，会自动写一句「这段在讲什么」，之后可以在记忆页改。")
                        .font(.system(size: 12.5))
                        .foregroundStyle(Theme.dim)
                }
                .padding(20)
            }
            .background(PaperBackground())
            .navigationTitle("收进记忆")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button { dismiss() } label: { Image(systemName: "xmark") }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button(saving ? "正在收…" : "收进记忆") {
                        Task {
                            saving = true
                            let ok = await store.bookmark(messages.map(\.id), why: why)
                            saving = false
                            if ok {
                                dismiss()
                                onDone()
                            }
                        }
                    }
                    .fontWeight(.semibold)
                    .disabled(saving || messages.isEmpty)
                }
            }
            .tint(Theme.text)
        }
    }
}

/// 待确认里一条推荐的书签：整理模型圈中的几句原话，连同前后几句。
/// 点任意一句把它圈进来或去掉（圈到边上，前后文会跟着往外多带两句）；概括可以改；收下或忽略。
struct BookmarkSuggestionView: View {
    let card: MemoryCard
    let assistantName: String
    let onLines: ([Int]) async -> Void
    let onLabel: (String) async -> Bool
    let onKeep: ([Int], String) -> Void
    let onIgnore: () -> Void
    @State private var picked: Set<Int>
    /// 正在调整圈哪几句：这时才露出圆圈和前后文，平时碰到也不会误选。
    @State private var adjusting = false
    @Environment(\.memoryLocate) private var locate
    @State private var editingLabel = false
    @State private var label: String
    @State private var askDiscard = false

    private var labelDirty: Bool {
        editingLabel && label != card.content && !label.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
    }

    private func saveLabel() async -> Bool {
        guard await onLabel(label) else { return false }
        editingLabel = false
        return true
    }

    init(card: MemoryCard, assistantName: String,
         onLines: @escaping ([Int]) async -> Void,
         onLabel: @escaping (String) async -> Bool,
         onKeep: @escaping ([Int], String) -> Void,
         onIgnore: @escaping () -> Void) {
        self.card = card
        self.assistantName = assistantName
        self.onLines = onLines
        self.onLabel = onLabel
        self.onKeep = onKeep
        self.onIgnore = onIgnore
        _picked = State(initialValue: Set(card.sourceRowids))
        _label = State(initialValue: card.content)
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(alignment: .firstTextBaseline) {
                Text(card.isOwnPick ? "你圈的 · 待确认" : "待确认")
                    .font(.system(size: 11))
                    .foregroundStyle(Theme.dim)
                Spacer()
                MemoryLocateButton { locate(card, true) }
            }

            if editingLabel {
                VStack(alignment: .leading, spacing: 8) {
                    TextField("这段在讲什么", text: $label, axis: .vertical)
                        .lineLimit(1...3)
                        .font(.system(size: 14.5))
                        .foregroundStyle(Theme.text)
                        .padding(.horizontal, 12)
                        .padding(.vertical, 9)
                        .background(RoundedRectangle(cornerRadius: 12, style: .continuous).fill(MemoryStyle.field))
                    HStack(spacing: 8) {
                        if labelDirty {
                            Button("保存") { Task { _ = await saveLabel() } }
                                .buttonStyle(MemoryButtonStyle(kind: .primary))
                        }
                        Button("取消") {
                            if labelDirty { askDiscard = true } else { label = card.content; editingLabel = false }
                        }
                        .buttonStyle(MemoryButtonStyle(kind: .quiet))
                    }
                    .discardDialog($askDiscard, save: { Task { _ = await saveLabel() } },
                                   discard: { label = card.content; editingLabel = false })
                    .inlineEdit("label-" + card.id, dirty: labelDirty, save: saveLabel)
                }
            } else {
                Button {
                    editingLabel = true
                } label: {
                    HStack(alignment: .firstTextBaseline, spacing: 6) {
                        Text(BookmarkCardView.title(MemoryCard(json: ["label": card.content, "label_state": card.labelState])))
                            .font(.system(size: 14.5, weight: card.content.isEmpty ? .regular : .medium))
                            .foregroundStyle(card.content.isEmpty ? Theme.dim : Theme.text)
                            .multilineTextAlignment(.leading)
                        Image(systemName: "pencil")
                            .font(.system(size: 11))
                            .foregroundStyle(Theme.dim)
                    }
                }
                .buttonStyle(.plain)
                .accessibilityHint("改这一句概括")
            }

            if let first = chosen.first {
                Text(first.made.formatted(date: .abbreviated, time: .shortened))
                    .font(.system(size: 11))
                    .foregroundStyle(Theme.dim)
                    .padding(.top, -6)
            }

            if adjusting {
                VStack(alignment: .leading, spacing: 2) {
                    ForEach(card.lines) { line in
                        lineRow(line)
                    }
                }
            } else {
                // 平时只列圈中的几句，最多 5 句。
                MemoryChatLines(lines: Array(chosen.prefix(5)))
                if chosen.count > 5 {
                    Text("还有 \(chosen.count - 5) 句")
                        .font(.system(size: 11.5))
                        .foregroundStyle(Theme.dim)
                }
            }

            if !card.why.isEmpty {
                Text("为什么记：" + card.why)
                    .font(.system(size: 13))
                    .foregroundStyle(Theme.dim)
            }

            if adjusting {
                Text("点一句把它圈进来或去掉")
                    .font(.system(size: 11.5))
                    .foregroundStyle(Theme.dim)
            }

            // 调整在左，收下 / 忽略靠右，收下在最右边、拇指最顺手的地方。
            HStack(spacing: 8) {
                Button(adjusting ? "完成" : "调整句子") {
                    withAnimation(.easeOut(duration: 0.2)) { adjusting.toggle() }
                }
                .buttonStyle(MemoryButtonStyle(kind: adjusting ? .normal : .quiet))
                Spacer()
                Button("忽略", action: onIgnore)
                    .buttonStyle(MemoryButtonStyle(kind: .quiet))
                Button("收下") { onKeep(picked.sorted(), card.content) }
                    .buttonStyle(MemoryButtonStyle(kind: .primary))
            }
        }
        .padding(16)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: 22, style: .continuous).fill(MemoryStyle.card))
        .overlay(RoundedRectangle(cornerRadius: 22, style: .continuous).stroke(MemoryStyle.border, lineWidth: 1))
        // 后端换上了新的一条（前后文跟着圈的位置变了）：按它的为准。
        .onChange(of: card.sourceRowids) { _, rowids in picked = Set(rowids) }
        .onChange(of: card.content) { _, text in if !editingLabel { label = text } }
    }

    /// 圈中的那几句，按原来的先后。
    private var chosen: [BookmarkLine] { card.lines.filter { picked.contains($0.rowid) } }

    private func lineRow(_ line: BookmarkLine) -> some View {
        let on = picked.contains(line.rowid)
        return Button {
            toggle(line)
        } label: {
            HStack(alignment: .center, spacing: 9) {
                Image(systemName: on ? "checkmark.circle.fill" : "circle")
                    .font(.system(size: 15))
                    .foregroundStyle(on ? Theme.accent : Theme.dim.opacity(0.6))
                MemoryLineView(line: line, lineLimit: on ? 8 : 2)
            }
            .opacity(on ? 1 : 0.5)
            .padding(.vertical, 4)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(on ? .isSelected : [])
    }

    private func toggle(_ line: BookmarkLine) {
        var next = picked
        if next.contains(line.rowid) {
            // 最后一句不能去掉；不要这条就点忽略。
            guard next.count > 1 else { return }
            next.remove(line.rowid)
        } else {
            next.insert(line.rowid)
        }
        withAnimation(.easeOut(duration: 0.18)) { picked = next }
        Task { await onLines(next.sorted()) }
    }
}

/// 卡上的几句原话：像聊天页一样，Morry 的靠右、他的靠左；同一个人连着说只在第一句上写名字。
struct MemoryChatLines: View {
    let lines: [BookmarkLine]
    var lineLimit: Int = 3

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            ForEach(Array(lines.enumerated()), id: \.element.id) { index, line in
                MemoryLineView(line: line, lineLimit: lineLimit)
                    // 换人说话时多空一点。
                    .padding(.top, index > 0 && lines[index - 1].role != line.role ? 4 : 0)
            }
        }
    }
}

/// 记忆卡里的一句：她的是靠右的纯色气泡（用她聊天页气泡的颜色），他的靠左、不加气泡。
/// *…* 跟聊天页一样画成淡一点的斜体，不露星号。
struct MemoryLineView: View {
    let line: BookmarkLine
    var lineLimit: Int = 3

    var body: some View {
        let me = line.role == "user"
        MemoryRichText(text: line.content, color: me ? Theme.bubbleText : Theme.text, size: 14, lineLimit: lineLimit)
            .padding(.horizontal, me ? 12 : 0)
            .padding(.vertical, me ? 7 : 0)
            .background {
                // 跟「看原文」里的气泡一套颜色。
                if me {
                    RoundedRectangle(cornerRadius: 16, style: .continuous).fill(Theme.bubble)
                        .overlay(RoundedRectangle(cornerRadius: 16, style: .continuous)
                            .stroke(Theme.bubbleBorder, lineWidth: 1))
                }
            }
            .fixedSize(horizontal: false, vertical: true)
            .padding(me ? Edge.Set.leading : Edge.Set.trailing, me ? 40 : 16)
            .frame(maxWidth: .infinity, alignment: me ? .trailing : .leading)
            .accessibilityLabel((me ? "Morry：" : "") + line.content)
    }
}

/// 一段话：*…* 画成聊天页那种淡一点的斜体，不露星号。lineLimit 0 是不限。
struct MemoryRichText: View {
    let text: String
    let color: Color
    var size: CGFloat = 14
    var lineLimit: Int = 0

    var body: some View {
        let rendered = Bubble.render(text)
        if Bubble.hasEmphasis(rendered) {
            SlantedText(text: rendered, color: UIColor(color), lines: lineLimit, size: size)
        } else {
            Text(rendered)
                .font(.system(size: size))
                .lineSpacing(size >= 14.5 ? Theme.bubbleLineSpacing : 3)
                .foregroundStyle(color)
                .lineLimit(lineLimit > 0 ? lineLimit : nil)
        }
    }
}

/// 卡右上角的定位：点了回到聊天里这段话那儿。
struct MemoryLocateButton: View {
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            Image(systemName: "mappin.and.ellipse")
                .font(.system(size: 14))
                .foregroundStyle(Theme.dim)
                .frame(width: 36, height: 30)
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .padding(.vertical, -6)
        .padding(.trailing, -8)
        .accessibilityLabel("在聊天里找到这段")
    }
}

private struct MemoryLocateKey: EnvironmentKey {
    static let defaultValue: (MemoryCard, Bool) -> Void = { _, _ in }
}

extension EnvironmentValues {
    /// 卡上点定位做什么：(这张卡, 是不是待确认)。记忆页设成「关掉记忆页、跳回聊天里那一句」。
    var memoryLocate: (MemoryCard, Bool) -> Void {
        get { self[MemoryLocateKey.self] }
        set { self[MemoryLocateKey.self] = newValue }
    }
}
