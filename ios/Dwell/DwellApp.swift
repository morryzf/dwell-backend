import SwiftUI

@main
struct DwellApp: App {
    @StateObject private var store = ChatStore()
    @ObservedObject private var appearance = Appearance.shared
    @Environment(\.scenePhase) private var scenePhase
    /// 开屏兔子：只在 app 进程新起来时是 true，切后台再回来不会再播。
    @State private var showSplash = true

    var body: some Scene {
        WindowGroup {
            RootView()
                .environmentObject(store)
                .overlay {
                    if showSplash {
                        BunnySplash { showSplash = false }
                    }
                }
                // 日夜：跟随系统 / 常亮 / 常暗，侧边栏底部和设置里都能切。
                .preferredColorScheme(appearance.colorScheme)
                .task { await store.start() }
                .onAppear {
                    FloatingReading.shared.start()
                    StoryActivityFeed.shared.setUp()
                }
                // 点 Bark 通知进来：dwell://open?chat=…；点灵动岛、锁屏上的朗读：dwell://story?id=…
                .onOpenURL { url in
                    if FloatingReading.shared.handle(url) { return }
                    Task { await store.openLink(url) }
                }
                .onChange(of: scenePhase) { _, phase in
                    // 切到后台时 iOS 会掐掉网络；回来时重新问一次现在在哪间、补上漏掉的消息。
                    switch phase {
                    case .active where store.phase == .ready:
                        Task { await store.refresh() }
                    case .background:
                        store.stopPolling()
                    default:
                        break
                    }
                }
        }
    }
}

struct RootView: View {
    @EnvironmentObject private var store: ChatStore

    var body: some View {
        switch store.phase {
        case .checking:
            ProgressView()
                .frame(maxWidth: .infinity, maxHeight: .infinity)
                .background(Theme.background)
        case .needsLogin:
            LoginView()
        case .ready:
            NavigationStack { ChatView() }
        }
    }
}
