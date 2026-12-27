// 顺着形走的刻线。果子、铃铛、贝壳这种弯来弯去的东西，手编曲线总差一口气；这里先用几个体块把它塑出来（只用来定形，不拿去渲染），
// 从看的人那边望过去，量出每一点的位置、朝向、明暗，再一层一层切下去：切口就是刻线，绕过鼓面、翻过棱，跟钞票上的雕版一个走法。
//
// 体块是有向距离函数 (x, y, z) => 离表面多远（里面为负），单位就是画稿单位。世界坐标：x 往右，y 往上，z 朝着看的人。
// 几种基本体块和糅合、挖空的公式出自 Inigo Quilez 的文章（iquilezles.org，代码片段 MIT）。

import { clamp, resample, rng, smoothstep } from "./geom.mjs";
import { unit } from "./strokes.mjs";
import { LIGHT, projector } from "./solids.mjs";

const { hypot, max, min, abs, sqrt, cos, sin } = Math;

// ── 体块 ──────────────────────────────────────────────────────────────────

export const ball = (r) => (x, y, z) => hypot(x, y, z) - r;
export const egg = (a, b, c) => (x, y, z) => {
  const k0 = hypot(x / a, y / b, z / c), k1 = hypot(x / (a * a), y / (b * b), z / (c * c));
  return k1 < 1e-9 ? -min(a, b, c) : (k0 * (k0 - 1)) / k1;
};
export const slab = (w, h, d, r = 0) => (x, y, z) => {
  const a = abs(x) - w / 2 + r, b = abs(y) - h / 2 + r, c = abs(z) - d / 2 + r;
  return hypot(max(a, 0), max(b, 0), max(c, 0)) + min(max(a, b, c), 0) - r;
};
/** 平放的圈：R 圈的半径，r 圈的粗（半径） */
export const hoop = (R, r) => (x, y, z) => hypot(hypot(x, z) - R, y) - r;
/** 两头圆的一根，可以一头粗一头细 */
export const rod = (a, b, ra, rb = ra) => {
  const d = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], L2 = d[0] * d[0] + d[1] * d[1] + d[2] * d[2];
  return (x, y, z) => {
    const p = [x - a[0], y - a[1], z - a[2]], t = clamp((p[0] * d[0] + p[1] * d[1] + p[2] * d[2]) / L2);
    return hypot(p[0] - d[0] * t, p[1] - d[1] * t, p[2] - d[2] * t) - (ra + (rb - ra) * t);
  };
};
/** 一根弯的管子：沿着三维的点列走（把手、铁丝、藤、绳子）。r 是粗细（半径），或一头到另一头的 [r0, r1] */
export const tube = (pts, r) => {
  const [r0, r1] = [r].flat().length > 1 ? r : [r, r], n = pts.length - 1;
  return join(...pts.slice(1).map((p, i) => rod(pts[i], p, r0 + ((r1 - r0) * i) / n, r0 + ((r1 - r0) * (i + 1)) / n)));
};
/**
 * 车出来的：profile 是半边截面 [[半径, 高], ...]，绕 y 轴转一圈；首尾两点自动连到轴上。
 * 实心的：从上到下写外轮廓。空心的（杯、碗、罐）：从杯底里面的中心写起，沿内壁上去，翻过口沿，再顺外壁下来到底。
 */
export function lathe(profile, { step = 0.25, pad = 6 } = {}) {
  const R = max(...profile.map((p) => p[0])) + pad, y0 = min(...profile.map((p) => p[1])) - pad, y1 = max(...profile.map((p) => p[1])) + pad;
  const ring = [[0, profile[0][1]], ...profile, [0, profile[profile.length - 1][1]]];
  const W = Math.ceil(R / step) + 2, H = Math.ceil((y1 - y0) / step) + 2, G = new Float32Array(W * H);
  for (let j = 0; j < H; j++)
    for (let i = 0; i < W; i++) {
      const x = i * step, y = y0 + j * step;
      let d = Infinity, inn = false;
      for (let a = 0, b = ring.length - 1; a < ring.length; b = a++) {
        const [ax, ay] = ring[a], [bx, by] = ring[b];
        if ((ay > y) !== (by > y) && x < ((bx - ax) * (y - ay)) / (by - ay) + ax) inn = !inn;
        if (ax === 0 && bx === 0) continue; // 轴上那条不是表面
        const ex = bx - ax, ey = by - ay, t = clamp(((x - ax) * ex + (y - ay) * ey) / (ex * ex + ey * ey || 1));
        d = min(d, hypot(x - ax - ex * t, y - ay - ey * t));
      }
      G[j * W + i] = inn ? -d : d;
    }
  return (x, y, z) => {
    const u = hypot(x, z) / step, v = (y - y0) / step;
    const i = clamp(u, 0, W - 1.001), j = clamp(v, 0, H - 1.001), a = i | 0, b = j | 0, fu = i - a, fv = j - b, k = b * W + a;
    const d = (G[k] * (1 - fu) + G[k + 1] * fu) * (1 - fv) + (G[k + W] * (1 - fu) + G[k + W + 1] * fu) * fv;
    const out = hypot(u - i, v - j) * step; // 格子外面只能往少里估：估多了光线一步跨过薄的地方，碗口会缺一块
    return out > 0 ? max(out, d - out) : d;
  };
}

/** 压扁、拉长：三个方向各乘几倍。猫耳朵是一根收尖的 rod 压扁，叶片、羽毛是一只蛋压扁 */
export const squash = (f, kx = 1, ky = 1, kz = 1) => {
  const k = min(kx, ky, kz);
  return (x, y, z) => f(x / kx, y / ky, z / kz) * k;
};
export const move = (f, a, b, c) => (x, y, z) => f(x - a, y - b, z - c);
/** 绕 axis 转 deg 度 */
export const turn = (f, axis, deg) => {
  const s = sin((deg * Math.PI) / 180), c = cos((deg * Math.PI) / 180);
  if (axis === "x") return (x, y, z) => f(x, y * c + z * s, -y * s + z * c);
  if (axis === "y") return (x, y, z) => f(x * c - z * s, y, x * s + z * c);
  return (x, y, z) => f(x * c + y * s, -x * s + y * c, z);
};
export const join = (...fs) => (x, y, z) => {
  let d = Infinity;
  for (const f of fs) d = min(d, f(x, y, z));
  return d;
};
/** 糅在一起：k 是接缝处过渡多宽 */
export const melt = (k, ...fs) => (x, y, z) => {
  let d = fs[0](x, y, z);
  for (let i = 1; i < fs.length; i++) {
    const e = fs[i](x, y, z), q = clamp(0.5 + (0.5 * (d - e)) / k);
    d = d + (e - d) * q - k * q * (1 - q);
  }
  return d;
};
/** 从 a 里挖掉 b */
export const carve = (a, b, k = 0.01) => (x, y, z) => {
  const d = a(x, y, z), e = -b(x, y, z), q = clamp(0.5 - (0.5 * (d - e)) / k);
  return d + (e - d) * q + k * q * (1 - q);
};
/** 表面推出去、压进去一点：g 正的是鼓起 */
export const bump = (f, g) => (x, y, z) => f(x, y, z) - g(x, y, z);

// ── 材质：一点的朝向 → 明暗 ─────────────────────────────────────────────────

/** 哑光的：泥、果皮、石头、纸 */
export const matte = ({ ambient = 0.06, amp = 0.98, rim = 0.12, crevice = 0.35 } = {}) => (s) =>
  ambient + amp * (1 - s.lam) + crevice * s.cav - rim * (1 - smoothstep(0, 0.35, s.face));

/** 金属：左上一扇窗、右边一道窄光，中间压一条暗带。亮和暗挨在一起，才像金属。车出来的、长条的给 tall: true，窗光拉成一长条顺着身子走 */
export const metal = ({ window: w = [-0.6, 0.72, 0.36], strip = [0.78, 0.46, 0.42], band = 0.32, crevice = 0.35, tall = false } = {}) => {
  const W = unit(w), S = unit(strip);
  return (s) => {
    const a = s.r[0] * W[0] + s.r[1] * W[1] + s.r[2] * W[2], b = s.r[0] * S[0] + s.r[1] * S[1] + s.r[2] * S[2];
    s.win = tall ? tallWindow(w, s.r, 0.962, 0.988) : smoothstep(0.8, 0.955, a);
    const horizon = Math.exp(-(((s.r[1] - 0.1) / 0.26) ** 2));
    return 1 - (0.2 + 0.46 * s.lam + 0.62 * s.win + 0.34 * smoothstep(0.9, 0.985, b) - band * horizon + 0.2 * smoothstep(0.02, -0.55, s.r[1])) + crevice * s.cav;
  };
};

/** 竖着的长窗：反光只看左右，不看高低，顺着身子拉成一长条 */
const tallWindow = (w, r, lo, hi) => smoothstep(lo, hi, (r[0] * w[0] + r[2] * w[2]) / (hypot(w[0], w[2]) * hypot(r[0], r[2]) || 1)) * smoothstep(0.86, 0.6, abs(r[1]));

/** 有釉的、上漆的、打过蜡的：跟哑光一样走，只在一小块地方收出一片硬边的反光。size 越接近 1 反光越小；tall 拉成一长条（杯、瓶、罐） */
export const glaze = ({ window: w = [-0.52, 0.72, 0.46], size = 0.95, tall = false, ...o } = {}) => {
  const W = unit(w), m = matte(o);
  return (s) => {
    s.win = tall ? tallWindow(w, s.r, size + 0.02, size + 0.04) : smoothstep(size, size + 0.035, s.r[0] * W[0] + s.r[1] * W[1] + s.r[2] * W[2]);
    return m(s) - s.win;
  };
};

// ── 望过去 ────────────────────────────────────────────────────────────────

function blur(src, W, H, r, passes = 2) {
  let a = Float32Array.from(src), b = new Float32Array(a.length);
  const n = max(1, Math.round(r));
  for (let p = 0; p < passes * 2; p++) {
    const [len, cnt, st, ln] = p % 2 ? [H, W, W, 1] : [W, H, 1, W];
    for (let k = 0; k < cnt; k++) {
      let sum = 0;
      const o = k * ln, g = (i) => a[o + clamp(i, 0, len - 1) * st];
      for (let i = -n; i <= n; i++) sum += g(i);
      for (let i = 0; i < len; i++) {
        b[o + i * st] = sum / (2 * n + 1);
        sum += g(i + n + 1) - g(i - n);
      }
    }
    [a, b] = [b, a];
  }
  return a;
}

/** 等值线：G 里取整数值的地方。返回 [{ q: [[x, y], ...], closed }]，单位是格子 */
function isolines(G, W, H, ok, only = null) {
  const levels = new Map();
  for (let y = 0; y < H - 1; y++)
    for (let x = 0; x < W - 1; x++) {
      const i = y * W + x;
      if (ok && !(ok[i] && ok[i + 1] && ok[i + W] && ok[i + W + 1])) continue;
      const a = G[i], b = G[i + 1], c = G[i + W + 1], d = G[i + W];
      const lo = min(a, b, c, d), hi = max(a, b, c, d);
      for (let L = Math.ceil(lo); L <= hi; L++) {
        if (only !== null && L !== only) continue;
        const e = [];
        if (a >= L !== b >= L) e.push([i * 2, x + (L - a) / (b - a), y]);
        if (b >= L !== c >= L) e.push([(i + 1) * 2 + 1, x + 1, y + (L - b) / (c - b)]);
        if (d >= L !== c >= L) e.push([(i + W) * 2, x + (L - d) / (c - d), y + 1]);
        if (a >= L !== d >= L) e.push([i * 2 + 1, x, y + (L - a) / (d - a)]);
        if (e.length < 2) continue;
        if (!levels.has(L)) levels.set(L, new Map());
        const m = levels.get(L);
        for (let k = 0; k + 1 < e.length; k += 2) {
          const [p, q] = [e[k], e[k + 1]];
          for (const [u, v] of [[p, q], [q, p]]) {
            const n = m.get(u[0]) ?? { at: [u[1], u[2]], to: [] };
            n.to.push(v[0]);
            m.set(u[0], n);
          }
        }
      }
    }
  const out = [];
  for (const m of levels.values()) {
    const seen = new Set();
    const walk = (k) => {
      const q = [];
      let closed = false, prev = null;
      while (k !== undefined && !seen.has(k)) {
        seen.add(k);
        const n = m.get(k);
        q.push(n.at);
        const nx = n.to.find((t) => t !== prev && !seen.has(t));
        if (nx === undefined) closed = q.length > 3 && n.to.some((t) => t !== prev && m.get(t).at === q[0]);
        prev = k;
        k = nx;
      }
      if (q.length > 2) out.push({ q, closed });
    };
    for (const [k, n] of m) if (n.to.length === 1 && !seen.has(k)) walk(k);
    for (const k of m.keys()) if (!seen.has(k)) walk(k);
  }
  return out;
}

/**
 * 望过去。
 *  parts  { 名字: 体块 }，或一个体块。分了名字的，后面可以只取其中一件
 *  box    [x0, y0, z0, x1, y1, z1]，包住整个东西，宁大勿小：露在外面的会被切掉
 *  cx cy  世界原点落在画面哪一点；elev 俯角（0 平视，90 正上方往下看），杯碗要看见里面取 30 以上
 *  skin   材质：一个函数，或 { 名字: 函数 }；缺省哑光
 *  shadow 自己投在自己身上的影子多重（0 不算）
 *  px     一个画稿单位取几个样；嫌轮廓不够顺就加到 4
 *
 * 返回的东西：cut 刻线 · fur 一撮撮的短线（毛、羽、草）· rim 毛边 · outline 轮廓 · region 一块区域的形 · see 把三维的线变成看得见的几段 ·
 * on 把一点按到表面上 · toneAt 画面上一点的明暗 · bottom 画面上的底边
 */
export function relief({ parts, box, cx, cy, elev = 30, light = LIGHT, skin = matte(), shadow = 0, px = 3 }) {
  if (typeof parts === "function") parts = { body: parts };
  const names = Object.keys(parts), fs = Object.values(parts), P = projector({ cx, cy, elev }), eye = P.eye, L = unit(light);
  const sdf = fs.length === 1 ? fs[0] : join(...fs);
  const [x0, y0, z0, x1, y1, z1] = box;
  const cor = [x0, x1].flatMap((x) => [y0, y1].flatMap((y) => [z0, z1].map((z) => [x, y, z])));
  const scr = cor.map((c) => P(...c)), M = 3;
  const X0 = min(...scr.map((p) => p[0])) - M, Y0 = min(...scr.map((p) => p[1])) - M;
  const W = Math.ceil((max(...scr.map((p) => p[0])) + M - X0) * px), H = Math.ceil((max(...scr.map((p) => p[1])) + M - Y0) * px);
  const dep = cor.map((c) => c[1] * eye[1] + c[2] * eye[2]), near = max(...dep) + 1, far = min(...dep) - 1;
  const n = W * H, D = new Float32Array(n).fill(1e3), hit = new Uint8Array(n), id = new Uint8Array(n), gap = new Float32Array(n).fill(9);
  const pos = new Float32Array(n * 3), nor = new Float32Array(n * 3);
  // 画面上一点 (sx, sy)、离眼睛的深度 s（沿 eye 量）→ 世界坐标
  const up = [0, eye[2], -eye[1]];
  const EPS = 0.02, h = 0.12;
  const nearest = (x, y, z) => {
    let b = Infinity, i = 0;
    fs.forEach((f, q) => {
      const d = f(x, y, z);
      if (d < b) [b, i] = [d, q];
    });
    return i;
  };
  for (let j = 0; j < H; j++)
    for (let i = 0; i < W; i++) {
      const X = X0 + i / px - cx, V = cy - (Y0 + j / px), k = j * W + i;
      let s = near, m = 9, at = 0;
      for (let it = 0; it < 120 && s > far; it++) {
        const y = up[1] * V + eye[1] * s, z = up[2] * V + eye[2] * s, d = sdf(X, y, z);
        if (d < m) (m = d), (at = s);
        if (d < EPS) {
          hit[k] = 1;
          D[k] = -s;
          pos.set([X, y, z], k * 3);
          break;
        }
        s -= max(d * 0.86, EPS);
      }
      gap[k] = hit[k] ? 0 : m;
      if (!hit[k]) {
        if (m < 0.6 && fs.length > 1) id[k] = nearest(X, up[1] * V + eye[1] * at, up[2] * V + eye[2] * at);
        continue;
      }
      const [x, y, z] = pos.subarray(k * 3, k * 3 + 3);
      const v = unit([sdf(x + h, y, z) - sdf(x - h, y, z), sdf(x, y + h, z) - sdf(x, y - h, z), sdf(x, y, z + h) - sdf(x, y, z - h)]);
      nor.set(v, k * 3);
      if (fs.length > 1) id[k] = nearest(x, y, z);
    }
  // 凹进去的地方：比周围深多少
  const w = Float32Array.from(hit), cav = new Float32Array(n);
  for (const [r, a] of [[1.6, 0.5], [4.5, 0.5]]) {
    const bw = blur(w, W, H, r * px), bd = blur(D.map((d, k) => (hit[k] ? d : 0)), W, H, r * px);
    for (let k = 0; k < n; k++) if (hit[k]) cav[k] += a * clamp((D[k] - bd[k] / max(bw[k], 1e-3)) / (0.9 * r));
  }
  const tone = new Float32Array(n), win = new Float32Array(n);
  for (let k = 0; k < n; k++) {
    if (!hit[k]) continue;
    const N = [nor[k * 3], nor[k * 3 + 1], nor[k * 3 + 2]], face = max(0, N[1] * eye[1] + N[2] * eye[2]);
    const p = [pos[k * 3], pos[k * 3 + 1], pos[k * 3 + 2]], part = names[id[k]];
    let lam = max(0, N[0] * L[0] + N[1] * L[1] + N[2] * L[2]);
    if (shadow && lam > 0) {
      let q = 1;
      for (let t = 1.2, it = 0; it < 26 && t < 70; it++) {
        const d = sdf(p[0] + N[0] * 0.3 + L[0] * t, p[1] + N[1] * 0.3 + L[1] * t, p[2] + N[2] * 0.3 + L[2] * t);
        q = min(q, (d * 7) / t);
        if (q < 0.02) break;
        t += clamp(d, 0.7, 6);
      }
      lam *= 1 - shadow * (1 - clamp(q));
    }
    const s = { n: N, p, part, face, lam, cav: cav[k], win: 0, r: [2 * face * N[0], 2 * face * N[1] - eye[1], 2 * face * N[2] - eye[2]] };
    tone[k] = clamp((typeof skin === "function" ? skin : skin[part] ?? matte())(s));
    win[k] = s.win;
  }
  const want = (part) => {
    if (part === undefined) return () => true;
    const set = new Set([part].flat().map((p) => names.indexOf(p)));
    return (k) => set.has(id[k]);
  };
  const out = ([x, y]) => [X0 + x / px, Y0 + y / px];
  const near4 = (F, x, y) => {
    const i = clamp(x | 0, 0, W - 2), j = clamp(y | 0, 0, H - 2), a = x - i, b = y - j, k = j * W + i;
    let s = 0, c = 0;
    for (const [q, v] of [[k, (1 - a) * (1 - b)], [k + 1, a * (1 - b)], [k + W, (1 - a) * b], [k + W + 1, a * b]]) if (hit[q]) (s += F[q] * v), (c += v);
    return c ? s / c : 0;
  };
  /** 描出来的环，点有疏有密，直接描轮廓会抖：先按半个单位重新排匀，再抹顺一遍 */
  const even = (r, times) => {
    let q = resample([...r, r[0]], 0.5).slice(0, -1);
    const n = q.length;
    for (let t = 0; t < times; t++) q = q.map((p, i) => [0, 1].map((k) => (q[(i + n - 1) % n][k] + 2 * p[k] + q[(i + 1) % n][k]) / 4));
    return q;
  };
  const rings = (F, lev, least, times = 2) =>
    isolines(F.map((v) => v / lev), W, H, null, 1).filter((r) => r.closed && r.q.length > least * px).map((r) => even(r.q.map(out), times)).sort((a, b) => b.length - a.length);
  /** 相邻两格深浅差太多，是前后两件东西的交界，刻线到这儿停 */
  const solidAt = (part) => {
    const w = want(part), ok = new Uint8Array(n);
    for (let j = 1; j < H - 1; j++)
      for (let i = 1; i < W - 1; i++) {
        const k = j * W + i;
        ok[k] = hit[k] && w(k) && abs(D[k] - D[k + 1]) < 7 / px && abs(D[k] - D[k - 1]) < 7 / px && abs(D[k] - D[k + W]) < 7 / px && abs(D[k] - D[k - W]) < 7 / px ? 1 : 0;
      }
    return ok;
  };

  return {
    P,
    /** 刻线：fn(x, y, z) 每隔 step 切一刀。返回 [{ pts, t, gaps }]，交给 engrave2 定粗细。where(x, y, z, 明暗) 可以再挑一次 */
    cut(fn, step = 1.5, { part, where } = {}) {
      const ok = solidAt(part), G = new Float32Array(n);
      for (let k = 0; k < n; k++)
        if (ok[k]) {
          const [x, y, z] = [pos[k * 3], pos[k * 3 + 1], pos[k * 3 + 2]];
          if (where && !where(x, y, z, tone[k])) ok[k] = 0;
          else G[k] = fn(x, y, z) / step + 0.0137;
        }
      return isolines(G, W, H, ok).map(({ q }) => {
        const pts = q.map((p, i) => {
          const a = q[max(0, i - 1)], b = q[min(q.length - 1, i + 1)];
          return [(a[0] + 2 * p[0] + b[0]) / 4, (a[1] + 2 * p[1] + b[1]) / 4];
        });
        // 这一点上下两刀在画面上隔多远：转到边上的地方线会挤，engrave 照这个收细
        const gaps = q.map(([x, y]) => {
          const i = min(x | 0, W - 2), j = min(y | 0, H - 2), k = j * W + i, a = G[k], b = G[k + 1], c = G[k + W + 1], d = G[k + W];
          return 1 / (hypot((b - a + c - d) / 2, (d - a + c - b) / 2) * px || 1e-6);
        });
        return { pts: pts.map(out), t: pts.map((p) => near4(tone, ...p)), gaps };
      });
    },
    /**
     * 毛：贴着表面的一撮撮短线，顺着 dir 倒。dir(x, y, z, 名字) 给这一点的毛往哪边长（三维方向，不用管长短，会自己贴到面上）。
     *  gap 两撮之间多远；len 多长，可以是 [短, 长]；curl 梢子往下垂多少；part 只取哪几件
     *  where(x, y, z) 只在这些地方长：斑纹就这么画，底毛一层，斑纹处再长一层深色的
     * 返回 [{ pts, t }]，交给 engrave2，taper 给长一点，梢子才尖
     */
    fur(dir, { gap = 2.4, len = [5, 9], curl = 0.25, part, where = () => true, seed = 3 } = {}) {
      const ok = solidAt(part), r = rng(seed), [l0, l1] = [len].flat().length > 1 ? len : [len, len], out2 = [];
      const at = ([x, y]) => {
        const i = Math.round((x - X0) * px), j = Math.round((y - Y0) * px);
        return i < 1 || j < 1 || i >= W - 1 || j >= H - 1 ? -1 : j * W + i;
      };
      for (let y = Y0; y < Y0 + H / px; y += gap)
        for (let x = X0; x < X0 + W / px; x += gap) {
          let p = [x + (r() - 0.5) * gap * 1.5, y + (r() - 0.5) * gap * 1.5];
          const L = l0 + (l1 - l0) * r(), pts = [], t = [], lean = (r() - 0.5) * 0.5, root = at(p);
          if (root < 0 || !ok[root] || !where(pos[root * 3], pos[root * 3 + 1], pos[root * 3 + 2])) continue;
          for (let s = 0; s <= L; s += 0.7) {
            const k = at(p);
            if (k < 0 || !ok[k]) break;
            pts.push(p);
            t.push(tone[k]);
            const [a, b, c] = [nor[k * 3], nor[k * 3 + 1], nor[k * 3 + 2]], q = [pos[k * 3], pos[k * 3 + 1], pos[k * 3 + 2]];
            let d = unit(dir(...q, names[id[k]]));
            d = [d[0], d[1] - (curl * s) / L, d[2]];
            const m = d[0] * a + d[1] * b + d[2] * c, v = [d[0] - m * a, d[1] - m * b, d[2] - m * c];
            const e = [v[0], -v[1] * eye[2] + v[2] * eye[1]], h2 = hypot(...e);
            if (h2 < 0.12) break; // 正冲着看的人，画出来只是一个点
            p = [p[0] + ((e[0] - lean * e[1]) / h2) * 0.7, p[1] + ((e[1] + lean * e[0]) / h2) * 0.7];
          }
          if (pts.length > 3) out2.push({ pts, t });
        }
      // 远处的、上面的先画，近处的压在上头
      return out2.sort((a, b) => a.pts[0][1] - b.pts[0][1]);
    },
    /**
     * 毛边：外沿上顺着毛往外出去的一圈短线，代替硬轮廓。dir 跟 fur 用同一个；len [短, 长]；挨着别的部分的地方不长
     * 返回 [{ pts, ws }]，直接交给 Scene 的 lines
     */
    rim(dir, { part, len = [1.4, 4], away = 0.36, w = 0.6, seed = 3 } = {}) {
      const r = rng(seed), out2 = [];
      for (const ring of this.outline(part))
        for (let i = 0, n = ring.length; i < n; i += 2 + ((r() * 3) | 0)) {
          const p = ring[i], a = ring[(i + n - 3) % n], b = ring[(i + 3) % n], L = hypot(b[0] - a[0], b[1] - a[1]) || 1;
          let m = [(b[1] - a[1]) / L, -(b[0] - a[0]) / L];
          const probe = (k) => this.on([p[0] + m[0] * k, p[1] + m[1] * k]);
          if (probe(2) && !probe(-2)) m = [-m[0], -m[1]];
          const inn = probe(-2) ?? probe(-3.5);
          if (probe(2) || !inn) continue;
          const d = unit(dir(...inn.p, inn.part)), v = d[0] * inn.n[0] + d[1] * inn.n[1] + d[2] * inn.n[2];
          let e = [d[0] - v * inn.n[0], -(d[1] - v * inn.n[1]) * eye[2] + (d[2] - v * inn.n[2]) * eye[1]];
          const h2 = hypot(...e);
          e = h2 < 0.15 ? m : [e[0] / h2, e[1] / h2];
          const q = len[0] + (len[1] - len[0]) * r() ** 1.7, o = away * (0.5 + r()), low = max(0, m[0] * 0.6 + m[1] * 0.8);
          const tip = [p[0] + (e[0] * 0.85 + m[0] * o) * q, p[1] + (e[1] * 0.85 + m[1] * o) * q], k = w * (0.7 + 0.5 * low);
          out2.push({ pts: [[p[0] - e[0] * q * 0.6 - m[0] * 0.4, p[1] - e[1] * q * 0.6 - m[1] * 0.4], p, tip], ws: [k * 0.4, k, 0.06] });
        }
      return out2;
    },
    /** 画面上一点按到表面上：{ p: 三维的点, n: 朝向, part }，落空给 null。五官、花纹、补的线从这里取 z */
    on([x, y]) {
      const k = Math.round((y - Y0) * px) * W + Math.round((x - X0) * px);
      return hit[k] ? { p: [...pos.subarray(k * 3, k * 3 + 3)], n: [...nor.subarray(k * 3, k * 3 + 3)], part: names[id[k]] } : null;
    },
    /** 外轮廓：整个东西，或其中一件露出来的那部分。返回几个闭合的环，大的在前 */
    outline(part) {
      if (part === undefined) return rings(gap.map((v) => 0.6 - min(v, 0.6)), 0.38, 4);
      // 挨着纸的边照「擦过去多近」描，准；挨着另一件的边只有是和不是，糊一下再描
      const w = want(part), m = new Float32Array(n), seam = new Float32Array(n);
      for (let k = 0; k < n; k++) m[k] = w(k) ? (hit[k] ? 1 : max(0, 1 - gap[k] / 0.44)) : 0;
      for (let k = W; k < n - W; k++) if (hit[k]) for (const q of [k + 1, k + W]) if (hit[q] && w(q) !== w(k)) seam[k] = seam[q] = 1;
      const near = blur(seam, W, H, 1.3 * px, 1), soft = blur(m, W, H, 0.6 * px);
      for (let k = 0; k < n; k++) m[k] += (soft[k] - m[k]) * smoothstep(0, 0.12, near[k]);
      return rings(m, 0.5, 3, 3);
    },
    /** 一块区域的边：fn({ x, y, z, tone, win, part }) 大于 0.5 的地方。反光、色带、斑都用它取形 */
    region(fn, { part, least = 3, soft = 0.55 } = {}) {
      const w = want(part), m = new Float32Array(n);
      for (let k = 0; k < n; k++) if (hit[k] && w(k)) m[k] = clamp(+fn({ x: pos[k * 3], y: pos[k * 3 + 1], z: pos[k * 3 + 2], tone: tone[k], win: win[k], part: names[id[k]] }));
      return rings(blur(m, W, H, soft * px), 0.5, least, 3);
    },
    /** 贴在表面的一条三维线 → 画面上看得见的几段 */
    see(pts, slack = 1.2) {
      const runs = [[]];
      for (const p of pts) {
        const q = P(...p), i = Math.round((q[0] - X0) * px), j = Math.round((q[1] - Y0) * px), k = j * W + i;
        const front = i < 0 || j < 0 || i >= W || j >= H || !hit[k] || p[1] * eye[1] + p[2] * eye[2] > -D[k] - slack;
        if (front) runs[runs.length - 1].push(q);
        else if (runs[runs.length - 1].length) runs.push([]);
      }
      return runs.filter((r) => r.length > 1);
    },
    /** 画面上最低的那一点 [x, y]：影子的 y 从这里往上 1–3 */
    get bottom() {
      for (let k = n - 1; k >= 0; k--) if (hit[k]) return out([k % W, (k / W) | 0]);
      return [cx, cy];
    },
    /** 画面上一点的明暗：点刻、补线时接着用同一套明暗 */
    toneAt: ([x, y]) => near4(tone, (x - X0) * px, (y - Y0) * px),
    size: [W, H],
  };
}
