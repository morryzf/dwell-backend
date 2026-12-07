import PhotosUI
import SwiftUI
import UIKit

// MARK: - 头像

/// 气泡上方的头像：她一个，每位助手各一个。存在服务器上（app 和网页同一张），
/// 这台手机上再记一份，打开 app 不用等网络就有。
@MainActor
final class AvatarStore: ObservableObject {
    static let shared = AvatarStore()

    /// who（me / cloudy / chatgpt）→ data URL；空串就是没设。
    @Published private(set) var urls: [String: String]
    private let cacheKey = "avatars.cache"

    private init() {
        urls = UserDefaults.standard.dictionary(forKey: cacheKey) as? [String: String] ?? [:]
    }

    func image(_ who: String) -> UIImage? {
        guard let url = urls[who], !url.isEmpty else { return nil }
        return DataURLImage.image(url)
    }

    func load() async {
        guard let json = try? await API.shared.request("GET", "api/avatars") else { return }
        apply(json)
    }

    /// 换成这张（nil 是移除）。成了返回 true。
    func set(_ who: String, image: UIImage?) async -> Bool {
        var url = ""
        if let image, let jpeg = image.jpegData(compressionQuality: 0.85) {
            url = "data:image/jpeg;base64," + jpeg.base64EncodedString()
        }
        do {
            let json = try await API.shared.request("PUT", "api/avatars/\(who)", body: ["image": url])
            apply(json)
            return true
        } catch {
            return false
        }
    }

    private func apply(_ json: [String: Any]) {
        guard let avatars = json["avatars"] as? [String: String] else { return }
        urls = avatars
        UserDefaults.standard.set(avatars, forKey: cacheKey)
    }
}

/// 一个圆头像。没设图时是名字的第一个字。
struct ChatAvatar: View {
    @ObservedObject private var avatars = AvatarStore.shared
    let who: String
    let name: String
    /// 比一行字的气泡高一点。
    var size: CGFloat = 44
    var onTap: () -> Void = {}

    var body: some View {
        ZStack {
            if let image = avatars.image(who) {
                Image(uiImage: image)
                    .resizable()
                    .scaledToFill()
            } else {
                Circle().fill(Theme.accent.opacity(0.28))
                Text(String(name.prefix(1)).uppercased())
                    .font(.system(size: size * 0.4, weight: .medium))
                    .foregroundStyle(Theme.text.opacity(0.75))
            }
        }
        .frame(width: size, height: size)
        .clipShape(Circle())
        .overlay(Circle().strokeBorder(Theme.text.opacity(0.12), lineWidth: 0.5))
        .contentShape(Circle())
        .onTapGesture(perform: onTap)
        .accessibilityElement()
        .accessibilityLabel("\(name)的头像，点一下换")
        .accessibilityAddTraits(.isButton)
    }
}

// MARK: - 换头像的整套流程

private struct CropTarget: Identifiable {
    let id = UUID()
    let who: String
    let image: UIImage
}

/// 点了头像：有图先问换还是移除，没图直接开相册；挑好了进裁剪，裁好了传上去。
struct AvatarEditor: ViewModifier {
    @EnvironmentObject private var store: ChatStore
    @ObservedObject private var avatars = AvatarStore.shared
    @Binding var who: String?

    @State private var target = ""
    @State private var asking = false
    @State private var picking = false
    @State private var item: PhotosPickerItem?
    @State private var cropping: CropTarget?

    func body(content: Content) -> some View {
        content
            .onChange(of: who) { _, value in
                guard let value else { return }
                who = nil
                target = value
                if avatars.image(value) != nil { asking = true } else { picking = true }
            }
            .confirmationDialog("换头像", isPresented: $asking, titleVisibility: .hidden) {
                Button("从相册选一张") {
                    // 等这个菜单收起来再开相册，不然会被吞掉。
                    Task {
                        try? await Task.sleep(for: .milliseconds(350))
                        picking = true
                    }
                }
                Button("移除头像", role: .destructive) {
                    let who = target
                    Task {
                        let ok = await avatars.set(who, image: nil)
                        store.flash(ok ? "头像移除了" : "没移除成，再试一次")
                    }
                }
                Button("取消", role: .cancel) {}
            }
            .photosPicker(isPresented: $picking, selection: $item, matching: .images)
            .onChange(of: item) { _, value in
                guard let value else { return }
                item = nil
                let who = target
                Task {
                    guard let data = try? await value.loadTransferable(type: Data.self),
                          let image = UIImage(data: data) else {
                        store.flash("这张图打不开")
                        return
                    }
                    // 大图先缩一下，拖着缩放才跟手。
                    let small = PendingImage.resize(image, maxSide: 2048)
                    // 等相册收起来再弹裁剪。
                    try? await Task.sleep(for: .milliseconds(300))
                    cropping = CropTarget(who: who, image: small)
                }
            }
            .fullScreenCover(item: $cropping) { crop in
                AvatarCropView(image: crop.image) { result in
                    Task {
                        let ok = await avatars.set(crop.who, image: result)
                        store.flash(ok ? "头像换好了" : "头像没换成，再试一次")
                    }
                }
            }
    }
}

// MARK: - 裁剪

/// 圆框不动，图在下面拖、捏着缩放；框里那块存成 256×256。
struct AvatarCropView: View {
    let image: UIImage
    let onDone: (UIImage) -> Void
    @Environment(\.dismiss) private var dismiss

    @State private var zoom: CGFloat = 1
    @State private var offset: CGSize = .zero
    @GestureState private var pinch: CGFloat = 1
    @GestureState private var drag: CGSize = .zero

    private let output: CGFloat = 256

    var body: some View {
        GeometryReader { geo in
            let side = min(geo.size.width - 48, geo.size.height - 220, 340)
            let base = max(side / max(image.size.width, 1), side / max(image.size.height, 1))
            let scale = base * clampZoom(zoom * pinch)
            let shown = clampOffset(CGSize(width: offset.width + drag.width, height: offset.height + drag.height),
                                    scale: scale, side: side)
            ZStack {
                Color.black.ignoresSafeArea()
                Image(uiImage: image)
                    .resizable()
                    .frame(width: image.size.width * scale, height: image.size.height * scale)
                    .offset(shown)
                    .frame(width: geo.size.width, height: geo.size.height)
                // 圆框外面压暗，框里是会存下来的那块。
                Rectangle()
                    .fill(Color.black.opacity(0.55))
                    .mask {
                        ZStack {
                            Rectangle()
                            Circle().frame(width: side, height: side).blendMode(.destinationOut)
                        }
                        .compositingGroup()
                    }
                    .allowsHitTesting(false)
                    .ignoresSafeArea()
                Circle()
                    .strokeBorder(Color.white.opacity(0.7), lineWidth: 1)
                    .frame(width: side, height: side)
                    .allowsHitTesting(false)
            }
            .contentShape(Rectangle())
            .gesture(
                DragGesture()
                    .updating($drag) { value, state, _ in state = value.translation }
                    .onEnded { value in
                        offset = clampOffset(CGSize(width: offset.width + value.translation.width,
                                                    height: offset.height + value.translation.height),
                                             scale: scale, side: side)
                    }
                    .simultaneously(with:
                        MagnificationGesture()
                            .updating($pinch) { value, state, _ in state = value }
                            .onEnded { value in
                                zoom = clampZoom(zoom * value)
                                offset = clampOffset(offset, scale: base * zoom, side: side)
                            }
                    )
            )
            .overlay(alignment: .top) {
                HStack {
                    Button("取消") { dismiss() }
                    Spacer()
                    Text("移动和缩放").font(.system(size: 16, weight: .semibold))
                    Spacer()
                    Button("用这张") {
                        onDone(render(scale: base * clampZoom(zoom),
                                      offset: clampOffset(offset, scale: base * clampZoom(zoom), side: side),
                                      side: side))
                        dismiss()
                    }
                    .fontWeight(.semibold)
                }
                .foregroundStyle(.white)
                .padding(.horizontal, 20)
                .padding(.top, 12)
            }
        }
        .statusBarHidden()
    }

    private func clampZoom(_ value: CGFloat) -> CGFloat { min(max(value, 1), 6) }

    /// 图始终盖满圆框外的那个正方形，拖不出空白。
    private func clampOffset(_ value: CGSize, scale: CGFloat, side: CGFloat) -> CGSize {
        let maxX = max(0, (image.size.width * scale - side) / 2)
        let maxY = max(0, (image.size.height * scale - side) / 2)
        return CGSize(width: min(max(value.width, -maxX), maxX), height: min(max(value.height, -maxY), maxY))
    }

    private func render(scale: CGFloat, offset: CGSize, side: CGFloat) -> UIImage {
        // 框在图上（按图自己的点）的左上角和边长。
        let cropSide = side / scale
        let cropX = (image.size.width * scale / 2 - side / 2 - offset.width) / scale
        let cropY = (image.size.height * scale / 2 - side / 2 - offset.height) / scale
        let k = output / cropSide
        let format = UIGraphicsImageRendererFormat.default()
        format.scale = 1
        format.opaque = true
        return UIGraphicsImageRenderer(size: CGSize(width: output, height: output), format: format).image { _ in
            image.draw(in: CGRect(x: -cropX * k, y: -cropY * k,
                                  width: image.size.width * k, height: image.size.height * k))
        }
    }
}
