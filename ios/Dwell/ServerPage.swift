import SwiftUI

/// 设置 → 服务器：现在跑的版本、GitHub 上还没部署的提交，点「部署」让服务器自己跑 deploy.sh。
/// 部署中 Dwell 会重启，请求断十几秒是正常的；等部署单元的开始时间变了、又停下来，才算这次跑完。
struct ServerPage: View {
    struct Commit: Identifiable {
        let sha: String
        let subject: String
        let time: Date
        var id: String { sha }

        init?(_ json: Any?) {
            guard let json = json as? [String: Any], let sha = json["sha"] as? String else { return nil }
            self.sha = sha
            subject = json["subject"] as? String ?? ""
            time = Date(timeIntervalSince1970: TimeInterval(json["time"] as? Int ?? 0))
        }
    }

    @State private var commit: Commit?
    @State private var branch = ""
    @State private var pending: [Commit] = []
    @State private var pendingCount = 0
    @State private var fetchError = ""
    @State private var installed = true
    @State private var running = false
    @State private var started = 0
    @State private var finished = 0
    @State private var succeeded = true
    @State private var log = ""
    @State private var message = ""
    @State private var loaded = false
    /// 点部署之前那一次的开始时间；还没变就当新的一次还没跑起来。
    @State private var waitingFrom: Int?

    var body: some View {
        List {
            Section("现在") {
                if let commit {
                    commitRow(commit)
                    Text([branch, commit.time.formatted(date: .abbreviated, time: .shortened)]
                        .filter { !$0.isEmpty }.joined(separator: " · "))
                        .font(.system(size: 12)).foregroundStyle(Theme.dim)
                } else if loaded {
                    Text(message.isEmpty ? "没读到" : message).foregroundStyle(Theme.dim)
                }
            }
            Section("没部署") {
                if !fetchError.isEmpty {
                    Text(fetchError).font(.system(size: 13)).foregroundStyle(MemoryStyle.danger)
                } else if pendingCount == 0 {
                    Text(loaded ? "没有" : "…").foregroundStyle(Theme.dim)
                } else {
                    Text("\(pendingCount) 个提交").foregroundStyle(Theme.text)
                    ForEach(pending) { commitRow($0) }
                }
            }
            if !installed {
                Section {
                    Text("部署按钮还没装").foregroundStyle(MemoryStyle.danger)
                    Text("sudo deploy/install-deploy-button.sh")
                        .font(.system(size: 12, design: .monospaced))
                        .textSelection(.enabled)
                }
            }
            Section {
                Button {
                    Task { await deploy() }
                } label: {
                    HStack {
                        Text(isDeploying ? "正在部署…" : "部署")
                        if isDeploying { Spacer(); ProgressView() }
                    }
                }
                .disabled(isDeploying || !installed || !loaded)
                if !message.isEmpty && commit != nil {
                    Text(message).font(.system(size: 13)).foregroundStyle(MemoryStyle.danger)
                }
            }
            if finished > 0 || !log.isEmpty {
                Section("上一次") {
                    if finished > 0 && !isDeploying {
                        Text(Date(timeIntervalSince1970: TimeInterval(finished)).formatted(date: .abbreviated, time: .shortened)
                             + (succeeded ? " · 成功" : " · 没成功"))
                            .foregroundStyle(succeeded ? Theme.text : MemoryStyle.danger)
                    }
                    if !log.isEmpty {
                        Text(log)
                            .font(.system(size: 11.5, design: .monospaced))
                            .foregroundStyle(Theme.text)
                            .textSelection(.enabled)
                    }
                }
            }
        }
        .modifier(SheetListStyle())
        .navigationTitle("服务器")
        .navigationBarTitleDisplayMode(.inline)
        .refreshable { _ = await load(fetch: true) }
        .task {
            await load(fetch: true)
            if running { await watch() }
        }
    }

    private var isDeploying: Bool { running || waitingFrom != nil }

    private func commitRow(_ commit: Commit) -> some View {
        (Text(commit.sha + "  ").font(.system(size: 12, design: .monospaced)).foregroundColor(Theme.dim)
         + Text(commit.subject).font(.system(size: 14)).foregroundColor(Theme.text))
    }

    /// 读一次；读不到返回 false（部署中 Dwell 在重启，这很正常）。
    @discardableResult
    private func load(fetch: Bool = false) async -> Bool {
        do {
            let json = try await API.shared.request("GET", "api/server", query: fetch ? ["fetch": "1"] : [:], timeout: 40)
            commit = Commit(json["commit"])
            branch = json["branch"] as? String ?? ""
            pending = (json["pending"] as? [Any] ?? []).compactMap { Commit($0) }
            pendingCount = json["pending_count"] as? Int ?? pending.count
            fetchError = json["fetch_error"] as? String ?? ""
            log = json["log"] as? String ?? ""
            let deploy = json["deploy"] as? [String: Any] ?? [:]
            installed = deploy["installed"] as? Bool ?? false
            running = deploy["running"] as? Bool ?? false
            started = deploy["started"] as? Int ?? 0
            finished = deploy["finished"] as? Int ?? 0
            succeeded = (deploy["result"] as? String ?? "") == "success" && (deploy["exit"] as? Int ?? 0) == 0
            if let from = waitingFrom, started != from { waitingFrom = nil }
            if waitingFrom == nil { message = "" }
            loaded = true
            return true
        } catch {
            if waitingFrom == nil && !running { message = error.localizedDescription }
            loaded = true
            return false
        }
    }

    private func deploy() async {
        message = ""
        waitingFrom = started
        do {
            _ = try await API.shared.request("POST", "api/server/deploy")
        } catch {
            waitingFrom = nil
            message = (error as? APIError)?.message ?? error.localizedDescription
            return
        }
        await watch()
    }

    /// 每 2.5 秒看一眼，直到这次部署跑完（最多 20 分钟），再去 GitHub 看一眼还有没有没部署的。
    private func watch() async {
        let begun = Date()
        while !Task.isCancelled && Date().timeIntervalSince(begun) < 1200 {
            try? await Task.sleep(nanoseconds: 2_500_000_000)
            await load()
            if !isDeploying { break }
        }
        waitingFrom = nil
        await load(fetch: true)
    }
}
