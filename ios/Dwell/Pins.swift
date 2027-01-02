import SwiftUI

/// 顶栏图钉点开的列表：钉住的聊天记录。滑出上下文以后原话还带给他，直到这里取消。
struct PinsSheet: View {
    @EnvironmentObject private var store: ChatStore
    @Environment(\.dismiss) private var dismiss
    @State private var confirmClear = false
    @State private var removing: Set<String> = []

    var body: some View {
        NavigationStack {
            Group {
                if store.pins.isEmpty {
                    Text("没有钉住的")
                        .font(.system(size: 15))
                        .foregroundStyle(Theme.dim)
                        .frame(maxWidth: .infinity, maxHeight: .infinity)
                } else {
                    ScrollView {
                        VStack(spacing: 10) {
                            Text("\(store.pinChars) / \(store.pinMaxChars) 字")
                                .font(.system(size: 12.5).monospacedDigit())
                                .foregroundStyle(Theme.dim)
                            ForEach(store.pins) { pin in
                                row(pin)
                            }
                        }
                        .padding(.horizontal, 18)
                        .padding(.vertical, 12)
                    }
                }
            }
            .background(PaperBackground())
            .navigationTitle("钉住的")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button { dismiss() } label: { Image(systemName: "xmark") }
                        .accessibilityLabel("关闭")
                }
                if !store.pins.isEmpty {
                    ToolbarItem(placement: .confirmationAction) {
                        Button("全部取消") { confirmClear = true }
                            .foregroundStyle(MemoryStyle.danger)
                    }
                }
            }
            .confirmationDialog("全部取消钉住？", isPresented: $confirmClear, titleVisibility: .visible) {
                Button("全部取消", role: .destructive) {
                    Task { await store.clearPins() }
                }
            }
            .tint(Theme.text)
            .task { await store.refreshPins() }
        }
    }

    private func row(_ pin: PinnedMessage) -> some View {
        HStack(alignment: .top, spacing: 8) {
            VStack(alignment: .leading, spacing: 3) {
                HStack {
                    Text(pin.isMe ? "我" : (pin.who.isEmpty ? (store.assistant?.name ?? "Cloudy") : pin.who))
                    Spacer()
                    Text(pin.at.formatted(.dateTime.month().day().hour().minute()))
                        .monospacedDigit()
                }
                .font(.system(size: 11.5))
                .foregroundStyle(Theme.dim)
                Text(pin.text)
                    .font(.system(size: 14))
                    .foregroundStyle(Theme.text)
                    .lineLimit(5)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
            Button {
                removing.insert(pin.id)
                Task {
                    await store.setPins([pin.id], pinned: false)
                    removing.remove(pin.id)
                }
            } label: {
                Image(systemName: "xmark")
                    .font(.system(size: 12, weight: .medium))
                    .foregroundStyle(Theme.dim)
                    .frame(width: 30, height: 30)
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .disabled(removing.contains(pin.id))
            .accessibilityLabel("取消钉住")
        }
        .padding(.leading, 12)
        .padding(.vertical, 9)
        .padding(.trailing, 4)
        .background(RoundedRectangle(cornerRadius: 13, style: .continuous).fill(MemoryStyle.field))
    }
}
