import SwiftUI
import WebKit

/// 外面的天气（后端 /api/weather 给的，固定城市）。
struct WeatherNow: Equatable {
    enum Kind: String { case clear, cloudy, fog, rain, snow, storm, unknown }

    var kind: Kind = .unknown
    /// "light" / "moderate" / "heavy"，晴天多云是空的。
    var intensity = ""
    var isDay = true

    init() {}

    init(json: [String: Any]) {
        kind = Kind(rawValue: json["condition"] as? String ?? "") ?? .unknown
        intensity = json["intensity"] as? String ?? ""
        isDay = json["is_day"] as? Bool ?? true
    }

    /// 0 小、1 中、2 大。
    var level: Int { intensity == "heavy" ? 2 : intensity == "moderate" ? 1 : 0 }

    /// 设置里的「预览」选项（"rain:heavy" 这样的字符串）：想先看看效果，不用等真的下雨。
    static func preview(_ raw: String) -> WeatherNow? {
        guard !raw.isEmpty else { return nil }
        let parts = raw.split(separator: ":")
        var now = WeatherNow()
        now.kind = Kind(rawValue: String(parts.first ?? "")) ?? .unknown
        now.intensity = parts.count > 1 ? String(parts[1]) : ""
        return now.kind == .unknown ? nil : now
    }
}

/// 外面是什么天气，就叠哪一种特效、什么参数（跟 Corvus Weather FX 自己那张表一样）。
/// 只要四种：雨（雷雨也算雨）、雪、雾、晴（白天才有光）。多云、夜里的晴天什么都不画。
struct WeatherFXPlan: Equatable {
    enum Page: String { case fx, sky }
    let page: Page
    /// fx：rain-streak / soft-snow / slant-snow / soft-fog；sky：clear。
    let effect: String
    /// fx 是粒子数量，sky 是浓度。
    let count: Int
    let speed: Double
    /// 0～100。
    let opacity: Int

    static func of(_ weather: WeatherNow) -> WeatherFXPlan? {
        let level = min(max(weather.level, 0), 2)
        switch weather.kind {
        case .clear:
            return weather.isDay ? WeatherFXPlan(page: .sky, effect: "clear", count: 100, speed: 1, opacity: 100) : nil
        case .fog:
            return WeatherFXPlan(page: .fx, effect: "soft-fog", count: 60, speed: 1, opacity: 70)
        case .rain, .storm:
            return WeatherFXPlan(page: .fx, effect: "rain-streak", count: [40, 65, 100][level], speed: 0.9, opacity: 100)
        case .snow:
            if level == 2 {
                return WeatherFXPlan(page: .fx, effect: "slant-snow", count: 70, speed: 0.55, opacity: 100)
            }
            return WeatherFXPlan(page: .fx, effect: "soft-snow", count: [50, 70][level], speed: 1, opacity: 90)
        case .cloudy, .unknown:
            return nil
        }
    }
}

/// 天气特效：铺在聊天背景上、气泡下面。画法是 Corvus Weather FX 的网页（app 里带着一份，不联网），
/// 用一张透明、不接手指的网页视图跑。天气换了先淡出、换好再淡进，不硬切。
/// 上面盖着整页、切到后台时让它停下，不白耗电。
struct WeatherFXView: UIViewRepresentable {
    let plan: WeatherFXPlan
    var paused = false

    func makeCoordinator() -> Coordinator { Coordinator() }

    func makeUIView(context: Context) -> WKWebView {
        let configuration = WKWebViewConfiguration()
        configuration.suppressesIncrementalRendering = true
        let web = WKWebView(frame: .zero, configuration: configuration)
        web.isOpaque = false
        web.backgroundColor = .clear
        web.scrollView.backgroundColor = .clear
        web.scrollView.isScrollEnabled = false
        web.scrollView.contentInsetAdjustmentBehavior = .never
        web.isUserInteractionEnabled = false
        web.alpha = 0
        web.navigationDelegate = context.coordinator
        context.coordinator.web = web
        return web
    }

    func updateUIView(_ web: WKWebView, context: Context) {
        context.coordinator.show(plan, paused: paused)
    }

    static func dismantleUIView(_ web: WKWebView, coordinator: Coordinator) {
        web.stopLoading()
        web.navigationDelegate = nil
    }

    @MainActor
    final class Coordinator: NSObject, WKNavigationDelegate {
        weak var web: WKWebView?
        private var plan: WeatherFXPlan?
        private var paused = false
        private var loadedPage: WeatherFXPlan.Page?
        private var ready = false
        private var pushed: String?

        func show(_ next: WeatherFXPlan, paused nextPaused: Bool) {
            plan = next
            paused = nextPaused
            guard let web else { return }
            if loadedPage != next.page {
                loadedPage = next.page
                ready = false
                pushed = nil
                // 换一页：先淡出，载好再淡进。
                UIView.animate(withDuration: 0.4) { web.alpha = 0 } completion: { [weak self] _ in
                    self?.load(next.page)
                }
                return
            }
            push()
        }

        private func load(_ page: WeatherFXPlan.Page) {
            guard let web, loadedPage == page,
                  let file = Bundle.main.url(forResource: page.rawValue, withExtension: "html", subdirectory: "weather-fx")
            else { return }
            var parts = URLComponents(url: file, resolvingAgainstBaseURL: false)
            // fx：transparent=1 是透明底、不加边缘冰晶；sky：先什么都不画，等这边说画哪种。
            parts?.query = page == .fx ? "transparent=1" : "kind=none&strength=0"
            web.loadFileURL(parts?.url ?? file, allowingReadAccessTo: file.deletingLastPathComponent())
        }

        private func push() {
            guard ready, let web, let plan else { return }
            let script: String
            switch plan.page {
            case .fx:
                script = """
                weatherFx.setFrost(false);
                weatherFx.setEffect('\(plan.effect)');
                weatherFx.setCount(\(plan.count));
                weatherFx.setSpeed(\(plan.speed));
                weatherFx.setOpacity(\(plan.opacity));
                weatherFx.setPaused(\(paused));
                """
            case .sky:
                script = """
                weatherSky.setState('\(plan.effect)');
                weatherSky.setStrength(\(plan.count));
                weatherSky.setPaused(\(paused));
                """
            }
            guard script != pushed else { return }
            let first = pushed == nil
            pushed = script
            HangWatch.shared.note("weather fx \(plan.effect) paused=\(paused)")
            web.evaluateJavaScript(script) { _, _ in
                guard first else { return }
                // 刚载好那一下网页还在画它自己的默认效果：设好了再淡进来。
                DispatchQueue.main.asyncAfter(deadline: .now() + 0.15) {
                    UIView.animate(withDuration: 0.8) { web.alpha = 1 }
                }
            }
        }

        nonisolated func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
            MainActor.assumeIsolated {
                ready = true
                pushed = nil
                push()
            }
        }

        nonisolated func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
            // 系统把网页那边的进程收掉了（切后台久了常见）：重新载一遍。
            MainActor.assumeIsolated {
                ready = false
                pushed = nil
                webView.alpha = 0
                if let page = loadedPage { load(page) }
            }
        }
    }
}

// MARK: - 选城市

/// 天气跟着哪个城市：搜一下，点一个就换。换了马上按新城市拉一次天气，背景跟着变。
struct WeatherCityPage: View {
    @EnvironmentObject private var store: ChatStore
    @Environment(\.dismiss) private var dismiss
    @State private var query = ""
    @State private var places: [Place] = []
    @State private var current = ""
    @State private var searching = false
    @State private var note = ""
    @State private var searchTask: Task<Void, Never>?

    struct Place: Identifiable {
        let name: String
        let detail: String
        let lat: Double
        let lon: Double
        var id: String { "\(lat),\(lon)" }

        init?(json: [String: Any]) {
            guard let lat = json["lat"] as? Double, let lon = json["lon"] as? Double else { return nil }
            name = json["name"] as? String ?? ""
            detail = json["detail"] as? String ?? ""
            self.lat = lat
            self.lon = lon
        }
    }

    var body: some View {
        List {
            Section {
                TextField("搜城市，中文英文都行", text: $query)
                    .textInputAutocapitalization(.never)
                    .autocorrectionDisabled()
            } footer: {
                Text(current.isEmpty ? "" : "现在是：\(current)")
            }
            Section {
                if searching { ProgressView() }
                if !note.isEmpty { Text(note).foregroundStyle(Theme.dim) }
                ForEach(places) { place in
                    Button { Task { await choose(place) } } label: {
                        VStack(alignment: .leading, spacing: 2) {
                            Text(place.name).foregroundStyle(Theme.text)
                            if !place.detail.isEmpty {
                                Text(place.detail).font(.system(size: 12.5)).foregroundStyle(Theme.dim)
                            }
                        }
                    }
                }
            }
        }
        .navigationTitle("天气的城市")
        .navigationBarTitleDisplayMode(.inline)
        .task {
            if let json = try? await API.shared.request("GET", "api/weather/location") {
                current = json["name"] as? String ?? ""
            }
        }
        .onChange(of: query) { _, text in
            searchTask?.cancel()
            searchTask = Task {
                try? await Task.sleep(for: .milliseconds(350))
                guard !Task.isCancelled else { return }
                await search(text)
            }
        }
    }

    private func search(_ text: String) async {
        let text = text.trimmingCharacters(in: .whitespaces)
        guard !text.isEmpty else { places = []; note = ""; return }
        searching = true
        defer { searching = false }
        do {
            let json = try await API.shared.request("GET", "api/weather/places", query: ["q": text])
            places = (json["items"] as? [[String: Any]] ?? []).compactMap(Place.init(json:))
            note = places.isEmpty ? "没找到这个地方" : ""
        } catch {
            note = error.localizedDescription
        }
    }

    private func choose(_ place: Place) async {
        do {
            let json = try await API.shared.request("PUT", "api/weather/location",
                                                    body: ["lat": place.lat, "lon": place.lon, "name": place.name])
            if let now = json["weather"] as? [String: Any] { store.weather = WeatherNow(json: now) }
            dismiss()
        } catch {
            note = "没换成：" + error.localizedDescription
        }
    }
}
