// 笔的 canvas 渲染: 在单开的无头 Chrome 里跑一段 draw(ctx, W, H, rng), 取回 PNG。
//
// 为什么是 Chrome 不是 node:vm: 要真的沙盒。这里每画一张就起一个全新的 Chrome (临时 profile, 随机调试口),
// 画完整个进程杀掉、profile 删掉 —— 不碰机器上任何别的、常驻的浏览器实例，也不留任何状态。
// 页面是 about:blank, 整页断网 (Fetch 拦掉全部请求 + 离线仿真), 用户程序里联网相关的全局也先遮掉。
// 超时 45 秒: 死循环会卡住渲染进程, 所以超时就杀整个 Chrome, 而不是等 evaluate 回来。
//
// 不装新依赖: CDP 直接用 Node 自带的 WebSocket。

import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

export const CANVAS_TIMEOUT_MS = 45_000;
const CHROME_CANDIDATES = [
  process.env.CHROME_BIN,
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  "/Applications/Chromium.app/Contents/MacOS/Chromium",
  "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
  "/usr/bin/google-chrome", "/usr/bin/google-chrome-stable", "/usr/bin/chromium", "/usr/bin/chromium-browser", "/snap/bin/chromium", "/usr/bin/microsoft-edge",
  "C:/Program Files/Google/Chrome/Application/chrome.exe", "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe", "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
].filter(Boolean);

export class PenRenderError extends Error {
  constructor(kind, message) {
    super(message);
    this.kind = kind; // "timeout" | "program" | "chrome"
  }
}

/** 带种子的 [0,1) 随机数 (mulberry32)。页面里那份与这份写法一样, 方便以后在别处重画。 */
export const RNG_SOURCE = `function mulberry32(a){return function(){a|=0;a=a+0x6D2B79F5|0;var t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}}`;

/** 页面里跑的那一段 (字符串)。用户程序放在遮掉联网全局的函数里, draw 可以是 async。 */
export function buildPageScript(code, W, H, seed) {
  return `(async () => {
  ${RNG_SOURCE}
  const canvas = document.createElement("canvas");
  canvas.width = ${W}; canvas.height = ${H};
  const ctx = canvas.getContext("2d");
  const rng = mulberry32(${seed >>> 0});
  const run = new Function("ctx", "W", "H", "rng",
    "fetch", "XMLHttpRequest", "WebSocket", "EventSource", "Worker", "SharedWorker", "importScripts", "open", "Image", "navigator", "document", "window", "globalThis", "self", "parent", "top", "localStorage", "indexedDB",
    ${JSON.stringify(code)} + "\\n;return typeof draw === 'function' ? draw : null;");
  const draw = run(ctx, ${W}, ${H}, rng);
  if (!draw) throw new Error("程序里没有定义 function draw(ctx, W, H, rng)");
  await draw(ctx, ${W}, ${H}, rng);
  return canvas.toDataURL("image/png");
})()`;
}

function findChrome() {
  for (const p of CHROME_CANDIDATES) if (existsSync(p)) return p;
  throw new PenRenderError("chrome", "找不到 Chrome (可以用 CHROME_BIN 指一个)");
}

/** 读 profile 目录里 Chrome 写的 DevToolsActivePort (第一行端口, 第二行 browser ws 路径)。 */
async function waitActivePort(dir, proc, deadline) {
  const f = join(dir, "DevToolsActivePort");
  while (Date.now() < deadline) {
    if (proc.exitCode !== null) throw new PenRenderError("chrome", `Chrome 起不来 (exit ${proc.exitCode})`);
    if (existsSync(f)) {
      const [port, path] = readFileSync(f, "utf8").trim().split("\n");
      if (port && path) return { port, path };
    }
    await new Promise((r) => setTimeout(r, 50));
  }
  throw new PenRenderError("chrome", "Chrome 没在时限内开出调试口");
}

/**
 * 渲染一段 canvas 程序, 返回 PNG Buffer。
 * 失败抛 PenRenderError: kind=timeout (超时) / program (程序自己报错) / chrome (浏览器起不来)。
 */
export async function renderCanvas({ code, width, height, seed = 1, timeoutMs = CANVAS_TIMEOUT_MS, onBlocked } = {}) {
  const t0 = Date.now();
  const deadline = t0 + timeoutMs;
  const dir = mkdtempSync(join(tmpdir(), "impasto-chrome-"));
  const proc = spawn(
    findChrome(),
    [
      "--headless=new",
      "--remote-debugging-port=0",
      `--user-data-dir=${dir}`,
      "--no-first-run",
      "--no-default-browser-check",
      "--disable-extensions",
      "--disable-gpu",
      "--disable-component-update",
      "--disable-background-networking",
      "--disable-sync",
      "--mute-audio",
      "--hide-scrollbars",
      // Dwell 改：Dwell 的画室把整套东西关在 bubblewrap 里跑，Chrome 自己的沙盒在里面起不来，
      // 由 IMPASTO_CHROME_ARGS 带上 --no-sandbox 这几个；外面那层沙盒还在（断网、只读、限时）。
      ...(process.env.IMPASTO_CHROME_ARGS || "").split(/\s+/).filter(Boolean),
      "about:blank",
    ],
    { stdio: "ignore", detached: false },
  );
  let ws;
  const kill = () => {
    try { ws?.close(); } catch { /* */ }
    try { proc.kill("SIGKILL"); } catch { /* */ }
  };
  let timer;
  try {
    const { port, path } = await waitActivePort(dir, proc, deadline);
    ws = new WebSocket(`ws://127.0.0.1:${port}${path}`);
    await new Promise((res, rej) => { ws.onopen = res; ws.onerror = () => rej(new PenRenderError("chrome", "CDP 连不上")); });

    let nextId = 1;
    const pending = new Map();
    const listeners = [];
    ws.onmessage = (m) => {
      const j = JSON.parse(m.data);
      if (j.id && pending.has(j.id)) {
        const { res, rej } = pending.get(j.id);
        pending.delete(j.id);
        j.error ? rej(new Error(j.error.message)) : res(j.result);
      } else if (j.method) for (const l of listeners) l(j);
    };
    const send = (method, params = {}, sessionId) =>
      new Promise((res, rej) => {
        const id = nextId++;
        pending.set(id, { res, rej });
        ws.send(JSON.stringify({ id, method, params, ...(sessionId ? { sessionId } : {}) }));
      });

    const overall = new Promise((_, rej) => {
      timer = setTimeout(() => rej(new PenRenderError("timeout", `超过 ${Math.round(timeoutMs / 1000)} 秒没画完 (死循环? 太重?)`)), Math.max(1, deadline - Date.now()));
    });
    // 浏览器/页面意外断开也算失败
    const dropped = new Promise((_, rej) => { ws.onclose = () => rej(new PenRenderError("chrome", "Chrome 中途断了")); });

    const work = (async () => {
      const { targetId } = await send("Target.createTarget", { url: "about:blank" });
      const { sessionId } = await send("Target.attachToTarget", { targetId, flatten: true });
      // 整页断网: 离线仿真 + 把所有请求拦下来拒掉 (含子框架导航)。onBlocked 只用来在测试里确认真的拦过。
      listeners.push((j) => {
        if (j.method === "Fetch.requestPaused" && j.sessionId === sessionId) {
          onBlocked?.(j.params.request.url);
          send("Fetch.failRequest", { requestId: j.params.requestId, errorReason: "BlockedByClient" }, sessionId).catch(() => {});
        }
        // 程序要是想开新窗口 / 新标签, 关掉
        if (j.method === "Target.targetCreated" && j.params.targetInfo.targetId !== targetId && j.params.targetInfo.type === "page") {
          send("Target.closeTarget", { targetId: j.params.targetInfo.targetId }).catch(() => {});
        }
      });
      await send("Target.setDiscoverTargets", { discover: true });
      await send("Network.enable", {}, sessionId);
      await send("Network.emulateNetworkConditions", { offline: true, latency: 0, downloadThroughput: 0, uploadThroughput: 0 }, sessionId);
      await send("Fetch.enable", { patterns: [{ urlPattern: "*" }] }, sessionId);
      await send("Page.enable", {}, sessionId);
      const r = await send(
        "Runtime.evaluate",
        { expression: buildPageScript(code, width, height, seed), awaitPromise: true, returnByValue: true, userGesture: false },
        sessionId,
      );
      if (r.exceptionDetails) {
        const d = r.exceptionDetails;
        const msg = d.exception?.description || d.exception?.value || d.text || "程序出错";
        throw new PenRenderError("program", String(msg).split("\n").slice(0, 3).join(" | ").slice(0, 400));
      }
      const url = r.result?.value;
      if (typeof url !== "string" || !url.startsWith("data:image/png;base64,")) throw new PenRenderError("program", "没取回画布");
      return Buffer.from(url.slice("data:image/png;base64,".length), "base64");
    })();
    work.catch(() => {}); // 超时后别让它变成未处理拒绝
    return await Promise.race([work, overall, dropped]);
  } finally {
    clearTimeout(timer);
    kill();
    // Chrome 刚被杀, profile 里文件可能还在写: 重试删
    for (let i = 0; i < 5; i++) {
      try { rmSync(dir, { recursive: true, force: true }); break; } catch { await new Promise((r) => setTimeout(r, 100)); }
    }
  }
}
