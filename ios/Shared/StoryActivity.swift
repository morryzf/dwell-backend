import ActivityKit
import AppIntents
import Foundation

/// 睡前故事朗读的实时活动（灵动岛、锁屏）：app 和小组件扩展共用这一份。
struct StoryActivityAttributes: ActivityAttributes {
    struct ContentState: Codable, Hashable {
        var playing: Bool
        var loading: Bool
        /// 读到第几段（从 1 数）；还不知道是 0。
        var paragraph: Int
        var paragraphs: Int
        /// 整篇放到几分之几。
        var progress: Double
    }

    var storyID: String
    var title: String
}

/// 灵动岛、锁屏上的播放 / 暂停。LiveActivityIntent 在 app 自己的进程里跑（app 正在后台放声音），
/// 所以真正干活的是 app 启动时接上的 StoryActivityControl.onToggle；小组件那边它是空的。
struct StoryPlayPauseIntent: LiveActivityIntent {
    static var title: LocalizedStringResource = "Play or pause the story"
    static var isDiscoverable = false

    init() {}

    func perform() async throws -> some IntentResult {
        await StoryActivityControl.toggle()
        return .result()
    }
}

enum StoryActivityControl {
    @MainActor static var onToggle: (@MainActor () -> Void)?

    @MainActor static func toggle() {
        onToggle?()
    }
}

extension StoryActivityAttributes {
    /// 点灵动岛、锁屏回到 app 里这本书。
    var url: URL? {
        var parts = URLComponents()
        parts.scheme = "dwell"
        parts.host = "story"
        parts.queryItems = [URLQueryItem(name: "id", value: storyID)]
        return parts.url
    }
}
