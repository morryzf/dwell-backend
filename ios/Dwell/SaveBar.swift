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
    var closeAfterSave = false
    var saveTitle = "保存"
    let save: () async -> Bool
    var discard: () -> Void = {}

    @State private var saving = false
    @State private var asking = false
    @Environment(\.dismiss) private var dismiss

    func body(content: Content) -> some View {
        content
            // 自己画顶栏的页（PageScaffold）从这里拿：返回走 leave，改了右上角放「保存」。
            .environment(\.pageSave, PageSave(dirty: dirty, saving: saving, title: saveTitle, leave: leave,
                                              save: { Task { await saveNow(thenClose: closeAfterSave) } }))
            .navigationBarBackButtonHidden(dirty || closeTitle != nil)
            .interactiveDismissDisabled(dirty)
            .toolbar {
                if let closeTitle {
                    ToolbarItem(placement: .cancellationAction) {
                        Button(closeTitle) { leave() }
                    }
                } else if dirty {
                    ToolbarItem(placement: .cancellationAction) {
                        Button { leave() } label: {
                            HStack(spacing: 3) {
                                Image(systemName: "chevron.backward").font(.system(size: 17, weight: .semibold))
                                Text("返回")
                            }
                        }
                    }
                }
                if dirty {
                    ToolbarItem(placement: .confirmationAction) {
                        Button(saveTitle) { Task { await saveNow(thenClose: closeAfterSave) } }
                            .fontWeight(.semibold)
                            .disabled(saving)
                    }
                }
            }
            .confirmationDialog("还没保存", isPresented: $asking, titleVisibility: .visible) {
                Button(saveTitle) { Task { await saveNow(thenClose: true) } }
                Button("不保存", role: .destructive) { discard(); dismiss() }
                Button("取消", role: .cancel) {}
            }
    }

    private func leave() {
        if dirty { asking = true } else { dismiss() }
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
    func saveBar(dirty: Bool, closeTitle: String? = nil, closeAfterSave: Bool = false, saveTitle: String = "保存",
                 save: @escaping () async -> Bool, discard: @escaping () -> Void = {}) -> some View {
        modifier(SaveBar(dirty: dirty, closeTitle: closeTitle, closeAfterSave: closeAfterSave, saveTitle: saveTitle,
                         save: save, discard: discard))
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
