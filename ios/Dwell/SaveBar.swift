import SwiftUI

/// 改了才出现「保存」：没改时右上角空着，左上角就是返回；改了右上角出现「保存」，改回原样又消失。
/// 改了没存就走，问「保存 / 不保存 / 取消」。
///
/// - `closeTitle`：页面是弹出来的（sheet）时给左上角的字（「取消」「关闭」），左上角一直由这里管；
///   是推进来的页面就留空，没改时用系统的返回，改了才换成这里的返回。
/// - `closeAfterSave`：编辑页存好就关；设置页存好留在原地（save 里把「存着的」更新成现在的）。
/// - save 返回存没存上；save 自己不要关页面，由这里关。
struct SaveBar: ViewModifier {
    let dirty: Bool
    var closeTitle: String? = nil
    /// 左上角用图标（比如 xmark）而不是字；给了就跟 closeTitle 一样一直由这里管。
    var closeIcon: String? = nil
    var closeAfterSave = false
    var saveTitle = "保存"
    /// 睡前故事那几页用英文：离开时问的那句和按钮也换成英文。
    var english = false
    let save: () async -> Bool
    var discard: () -> Void = {}

    @State private var saving = false
    @State private var asking = false
    /// 页面里摊开改了没存的行内卡片（记忆卡、原文……）：它们的「保存」在卡上，走的时候也要问。
    @State private var inline = InlineEdits()
    @Environment(\.dismiss) private var dismiss

    private var anyDirty: Bool { dirty || !inline.saves.isEmpty }

    // 拆成几段：写在一条链里，编译器算不过来类型。
    func body(content: Content) -> some View {
        let page = PageSave(dirty: dirty, saving: saving, title: saveTitle, leave: leave, save: saveTapped)
        let hideBack = anyDirty || closeTitle != nil || closeIcon != nil
        return content
            // 自己画顶栏的页（PageScaffold）从这里拿：返回走 leave，改了右上角放「保存」。
            .environment(\.pageSave, page)
            .onPreferenceChange(InlineEditsKey.self) { inline = $0 }
            .transformPreference(InlineEditsKey.self) { $0 = InlineEdits() }
            .navigationBarBackButtonHidden(hideBack)
            .interactiveDismissDisabled(anyDirty)
            .toolbar { bar }
            .confirmationDialog(english ? "Unsaved changes" : "还没保存", isPresented: $asking, titleVisibility: .visible) {
                askButtons
            }
    }

    private func saveTapped() {
        Task { await saveNow(thenClose: closeAfterSave) }
    }

    @ViewBuilder private var askButtons: some View {
        Button(saveTitle) { Task { await saveAllThenClose() } }
        Button(english ? "Discard" : "不保存", role: .destructive) { discard(); dismiss() }
        Button(english ? "Cancel" : "取消", role: .cancel) {}
    }

    @ToolbarContentBuilder private var bar: some ToolbarContent {
        ToolbarItem(placement: .cancellationAction) { closeButton }
        ToolbarItem(placement: .confirmationAction) { saveButton }
    }

    @ViewBuilder private var closeButton: some View {
        if let closeIcon {
            Button { leave() } label: { Image(systemName: closeIcon) }
                .accessibilityLabel("关闭")
        } else if let closeTitle {
            Button(closeTitle) { leave() }
        } else if anyDirty {
            Button { leave() } label: { backLabel }
        }
    }

    private var backLabel: some View {
        HStack(spacing: 3) {
            Image(systemName: "chevron.backward").font(.system(size: 17, weight: .semibold))
            Text("返回")
        }
    }

    @ViewBuilder private var saveButton: some View {
        if dirty {
            Button(saveTitle) { saveTapped() }
                .fontWeight(.semibold)
                .disabled(saving)
        }
    }

    private func leave() {
        if anyDirty { asking = true } else { dismiss() }
    }

    private func saveAllThenClose() async {
        guard !saving else { return }
        saving = true
        var ok = true
        if dirty { ok = await save() }
        for card in inline.saves.values where ok { ok = await card() }
        saving = false
        if ok { dismiss() }
    }

    private func saveNow(thenClose: Bool) async {
        guard !saving else { return }
        saving = true
        let ok = await save()
        saving = false
        if ok && thenClose { dismiss() }
    }
}

extension View {
    /// 页面自己没有要存的草稿、只有行内卡片时用：卡片改了没存，走之前问。
    func inlineEditGuard(closeTitle: String? = nil, closeIcon: String? = nil) -> some View {
        modifier(SaveBar(dirty: false, closeTitle: closeTitle, closeIcon: closeIcon, save: { true }))
    }

    /// 行内编辑卡：改了没存时登记到外面的 SaveBar（离开整页时问）。id 在这一页里不重复就行。
    func inlineEdit(_ id: String, dirty: Bool, save: @escaping () async -> Bool) -> some View {
        preference(key: InlineEditsKey.self, value: dirty ? InlineEdits(saves: [id: save]) : InlineEdits())
    }

    /// 行内卡片的「取消」：改过就先问「保存 / 不保存 / 取消」。
    func discardDialog(_ isPresented: Binding<Bool>, save: @escaping () -> Void, discard: @escaping () -> Void) -> some View {
        confirmationDialog("还没保存", isPresented: isPresented, titleVisibility: .visible) {
            Button("保存", action: save)
            Button("不保存", role: .destructive, action: discard)
            Button("取消", role: .cancel) {}
        }
    }

    func saveBar(dirty: Bool, closeTitle: String? = nil, closeAfterSave: Bool = false, saveTitle: String = "保存",
                 english: Bool = false,
                 save: @escaping () async -> Bool, discard: @escaping () -> Void = {}) -> some View {
        modifier(SaveBar(dirty: dirty, closeTitle: closeTitle, closeAfterSave: closeAfterSave,
                         saveTitle: saveTitle, english: english, save: save, discard: discard))
    }
}

/// SaveBar 交给自己画顶栏的页面的东西。
struct PageSave {
    var dirty: Bool
    var saving: Bool
    var title: String
    var leave: () -> Void
    var save: () -> Void
}

private struct PageSaveKey: EnvironmentKey {
    static let defaultValue: PageSave? = nil
}

extension EnvironmentValues {
    var pageSave: PageSave? {
        get { self[PageSaveKey.self] }
        set { self[PageSaveKey.self] = newValue }
    }
}

struct InlineEdits: Equatable {
    var saves: [String: () async -> Bool] = [:]

    static func == (a: InlineEdits, b: InlineEdits) -> Bool { Set(a.saves.keys) == Set(b.saves.keys) }
}

struct InlineEditsKey: PreferenceKey {
    static let defaultValue = InlineEdits()
    static func reduce(value: inout InlineEdits, nextValue: () -> InlineEdits) {
        value.saves.merge(nextValue().saves) { first, _ in first }
    }
}
