import ActivityKit
import UIKit

/// 把朗读的状态推到灵动岛和锁屏上（画的是小组件扩展 DwellWidgets）。
/// 开始读时起一个，暂停 / 接着读、换段、进度走了一截时更新，停掉或读完就收掉。
@MainActor
final class StoryActivityFeed {
    static let shared = StoryActivityFeed()

    private var activity: Activity<StoryActivityAttributes>?
    private var sent: StoryActivityAttributes.ContentState?

    func setUp() {
        StoryActivityControl.onToggle = {
            let player = StoryPlayer.shared
            player.playing ? player.pause() : player.resume()
        }
        // 上次 app 被关掉时留下的，收掉。
        for old in Activity<StoryActivityAttributes>.activities where old.id != activity?.id {
            Task { await old.end(nil, dismissalPolicy: .immediate) }
        }
    }

    /// StoryPlayer 每次更新锁屏信息时叫一次（放着的时候半秒一次），这里只在有变化时才推。
    func sync(_ player: StoryPlayer) {
        guard !player.storyID.isEmpty else {
            end()
            return
        }
        let state = StoryActivityAttributes.ContentState(
            playing: player.playing,
            loading: player.loading,
            paragraph: player.para >= 0 ? player.para + 1 : 0,
            paragraphs: player.paragraphCount,
            progress: player.progress
        )
        if let activity, activity.attributes.storyID == player.storyID {
            if let sent, sent.playing == state.playing, sent.loading == state.loading, sent.paragraph == state.paragraph,
               sent.paragraphs == state.paragraphs, abs(sent.progress - state.progress) < 0.02 {
                return
            }
            sent = state
            Task { await activity.update(ActivityContent(state: state, staleDate: nil)) }
            return
        }
        end()
        // 只能在 app 开着的时候起（故事都是在 app 里点开的）。
        guard UIApplication.shared.applicationState != .background,
              ActivityAuthorizationInfo().areActivitiesEnabled else { return }
        let attributes = StoryActivityAttributes(storyID: player.storyID, title: player.title)
        activity = try? Activity.request(attributes: attributes, content: ActivityContent(state: state, staleDate: nil), pushType: nil)
        if activity != nil { sent = state }
    }

    private func end() {
        guard let activity else { return }
        self.activity = nil
        sent = nil
        Task { await activity.end(nil, dismissalPolicy: .immediate) }
    }
}
