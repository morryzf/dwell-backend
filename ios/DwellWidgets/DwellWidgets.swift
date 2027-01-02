import ActivityKit
import AppIntents
import SwiftUI
import WidgetKit

/// Dwell 的小组件扩展：现在只有睡前故事朗读的实时活动（灵动岛、锁屏）。
@main
struct DwellWidgets: WidgetBundle {
    var body: some Widget {
        StoryReadingActivity()
    }
}

/// 跟 app 里的 Theme.accent 一样的粉。
private let accent = Color(red: 0xD9 / 255, green: 0xA7 / 255, blue: 0xB7 / 255)

struct StoryReadingActivity: Widget {
    var body: some WidgetConfiguration {
        ActivityConfiguration(for: StoryActivityAttributes.self) { context in
            LockScreenStory(title: context.attributes.title, state: context.state)
                .widgetURL(context.attributes.url)
                .activitySystemActionForegroundColor(accent)
        } dynamicIsland: { context in
            let state = context.state
            return DynamicIsland {
                DynamicIslandExpandedRegion(.leading) {
                    StoryBars(on: state.playing || state.loading, height: 26)
                        .frame(width: 44, height: 44)
                }
                DynamicIslandExpandedRegion(.trailing) {
                    PlayPauseButton(state: state, size: 44)
                }
                DynamicIslandExpandedRegion(.center) {
                    Text(context.attributes.title)
                        .font(.system(size: 15, weight: .semibold))
                        .lineLimit(1)
                }
                DynamicIslandExpandedRegion(.bottom) {
                    VStack(alignment: .leading, spacing: 7) {
                        Text(lineText(state))
                            .font(.system(size: 12.5).monospacedDigit())
                            .foregroundStyle(.secondary)
                        ProgressLine(progress: state.progress)
                    }
                    .padding(.horizontal, 6)
                    .padding(.bottom, 4)
                }
            } compactLeading: {
                StoryBars(on: state.playing || state.loading, height: 14)
            } compactTrailing: {
                Text(state.paragraph > 0 ? "\(state.paragraph)/\(state.paragraphs)" : "")
                    .font(.system(size: 12, weight: .medium).monospacedDigit())
                    .foregroundStyle(accent)
            } minimal: {
                StoryBars(on: state.playing || state.loading, height: 14)
            }
            .widgetURL(context.attributes.url)
            .keylineTint(accent)
        }
    }
}

private func lineText(_ state: StoryActivityAttributes.ContentState) -> String {
    if state.loading && state.paragraph == 0 { return "Reading…" }
    if state.paragraph > 0 && state.paragraphs > 0 { return "Paragraph \(state.paragraph) / \(state.paragraphs)" }
    return state.playing ? "Reading aloud" : "Paused"
}

private struct LockScreenStory: View {
    let title: String
    let state: StoryActivityAttributes.ContentState

    var body: some View {
        HStack(spacing: 14) {
            StoryBars(on: state.playing || state.loading, height: 24)
                .frame(width: 46, height: 46)
                .background(Circle().fill(accent.opacity(0.16)))
            VStack(alignment: .leading, spacing: 6) {
                Text(title)
                    .font(.system(size: 15, weight: .semibold))
                    .lineLimit(1)
                Text(lineText(state))
                    .font(.system(size: 12.5).monospacedDigit())
                    .foregroundStyle(.secondary)
                ProgressLine(progress: state.progress)
            }
            PlayPauseButton(state: state, size: 40)
        }
        .padding(16)
    }
}

/// 四根竖条，跟 app 里悬浮球的一样（这里不会跳：实时活动画不了一直动的东西）。
private struct StoryBars: View {
    let on: Bool
    let height: CGFloat

    private static let rest: [CGFloat] = [0.32, 0.55, 0.42, 0.26]
    private static let playing: [CGFloat] = [0.55, 1, 0.75, 0.45]

    var body: some View {
        HStack(alignment: .center, spacing: height * 0.16) {
            ForEach(0..<4, id: \.self) { i in
                Capsule()
                    .fill(on ? accent : Color.secondary)
                    .frame(width: height * 0.16, height: height * (on ? Self.playing[i] : Self.rest[i]))
            }
        }
        .frame(height: height)
        .accessibilityHidden(true)
    }
}

private struct ProgressLine: View {
    let progress: Double

    var body: some View {
        GeometryReader { geo in
            ZStack(alignment: .leading) {
                Capsule().fill(Color.secondary.opacity(0.3))
                Capsule().fill(accent).frame(width: geo.size.width * min(1, max(0, progress)))
            }
        }
        .frame(height: 3)
    }
}

private struct PlayPauseButton: View {
    let state: StoryActivityAttributes.ContentState
    let size: CGFloat

    var body: some View {
        Button(intent: StoryPlayPauseIntent()) {
            Image(systemName: state.playing ? "pause.fill" : "play.fill")
                .font(.system(size: size * 0.38))
                .foregroundStyle(.black)
                .frame(width: size, height: size)
                .background(Circle().fill(accent))
        }
        .buttonStyle(.plain)
        .accessibilityLabel(state.playing ? "Pause" : "Play")
    }
}
