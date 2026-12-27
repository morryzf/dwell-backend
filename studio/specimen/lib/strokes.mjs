// 笔触。一切从明暗 tone 来：0 = 最亮（留白），1 = 最暗。暗处线粗，亮处线细，低于门槛就断开，高光是空出来的。
// 每一种都有昼夜两套（名字带 2）：昼是深色线刻在暗处，夜是浅色线刻在受光处。返回的东西交给 Scene 的 lines2 / dots2 / rings2。

import {
  add, bounds, clamp, clipPolyline, deg, dist, edgeDist, ellipsePts, inside, mul, noise1, noise2, norm, perp, resample, rng, smoothstep,
} from "./geom.mjs";
import { alpha } from "./palette.mjs";

const { min } = Math;

/** 明暗 → 线宽：低于 th 留白，之上从 w0 涨到 w1；gamma 大于 1 时中间调更细 */
export function toneWidth(t, { w0 = 0.14, w1 = 1, th = 0.15, gamma = 1 } = {}) {
  const x = clamp((t - th) / (1 - th));
  return x <= 0 ? 0 : w0 + (w1 - w0) * Math.pow(x, gamma);
}

/**
 * 给一组中线定粗细，变成刻线。中线可以是点列（明暗从 tone(p) 取），也可以是 { pts, t, gaps }（每点自带明暗和线距，relief 切出来的就是）。
 *  floor   最亮处也留这么粗（布的经纬、木纹这种不能断的）
 *  taper   两头收尖的长度
 *  minLen  短于这个的碎线不要
 *  jit     沿线粗细的微小起伏
 *  pack    线再密，粗细也不超过线距的这么多：最暗的地方也留着缝，不糊成一块死黑
 */
export function engrave(lines, { tone = () => 0.6, w0 = 0.14, w1 = 1, th = 0.15, gamma = 1, floor = 0, taper = 3, minLen = 2, jit = 0.12, pack = 0.76, seed = 5 } = {}) {
  const out = [];
  lines.forEach((ln, k) => {
    const pts = ln.pts ?? ln;
    const ws = pts.map((p, i) => {
      const w = Math.max(floor, toneWidth(ln.t ? ln.t[i] : tone(p), { w0, w1, th, gamma }));
      return min(w * (1 + jit * noise2(p[0] * 0.09, p[1] * 0.09, seed + k)), ln.gaps ? pack * ln.gaps[i] : Infinity);
    });
    let a = -1;
    for (let i = 0; i <= pts.length; i++) {
      const on = i < pts.length && ws[i] > 0.05;
      if (on && a < 0) a = i;
      if (on || a < 0) continue;
      const seg = pts.slice(a, i), acc = [0];
      for (let j = 1; j < seg.length; j++) acc.push(acc[j - 1] + dist(seg[j - 1], seg[j]));
      const L = acc[acc.length - 1];
      if (seg.length > 1 && L >= minLen)
        out.push({ pts: seg, ws: seg.map((_, j) => ws[a + j] * (0.14 + 0.86 * smoothstep(0, taper, acc[j]) * smoothstep(0, taper, L - acc[j]))) });
      a = -1;
    }
  });
  return out;
}

/**
 * 昼夜两套。夜的明暗是 1 − 昼；门槛 th 从 0.3 起，w1 是昼的 0.72，其余（w0、floor、taper……）照昼的。
 * 要改夜的，写在第二个参数里：engrave2(线, { w1: 1, th: 0.24 }, { th: 0.28 })。给 false 就只刻昼。
 */
export function engrave2(lines, o = {}, night = {}) {
  const day = engrave(lines, o);
  if (night === false) return { day, night: [] };
  const flip = lines.map((l) => (l.t ? { ...l, t: l.t.map((v) => 1 - v) } : l));
  const t = o.tone ?? (() => 0.6);
  return { day, night: engrave(flip, { ...o, th: 0.3, w1: (o.w1 ?? 1) * 0.72, tone: (p) => 1 - t(p), ...night }) };
}

/** 一组平行线，裁在 region 里。warp(p, k) 把线掰弯，顺着形走 */
export function rules({ region, angle = 0, gap = 1.5, warp = null, wobble = 0.25, jitter = 0.15, step = 0.7, seed = 7, phase = 0.5, test = null }) {
  const b = bounds(region), c = [b.cx, b.cy], R = Math.hypot(b.w, b.h) / 2 + gap * 2 + (warp ? 24 : 0);
  const d = [Math.cos(deg(angle)), Math.sin(deg(angle))], n = perp(d), out = [];
  let k = 0;
  for (let off = -R + gap * phase; off <= R; off += gap, k++) {
    const at = off + gap * jitter * noise1(k * 0.61, seed), pts = [];
    for (let s = -R; s <= R; s += step) {
      const p = add(add(c, mul(n, at + (wobble ? wobble * noise2(s * 0.06, k * 0.9, seed + 3) : 0))), mul(d, s));
      pts.push(warp ? warp(p, k) : p);
    }
    out.push(...clipPolyline(pts, region, test));
  }
  return out;
}

/** 平行排线：rules 加 engrave，最常用的一笔 */
export const hatch = (o) => engrave(rules(o), o);
export const hatch2 = (o, night = {}) => engrave2(rules(o), o, night);

/** 一笔：两头收尖的线 */
export function line(pts, { w = 0.8, taper = 3, seed = 3, jit = 0.15, wEnd = 0.1 } = {}) {
  pts = pts.poly ?? pts; // smoothOpen 的结果也能直接给
  const acc = [0];
  for (let i = 1; i < pts.length; i++) acc.push(acc[i - 1] + dist(pts[i - 1], pts[i]));
  const L = acc[acc.length - 1];
  return { pts, ws: pts.map((_, i) => Math.max(wEnd, w * Math.min(smoothstep(0, taper, acc[i]), smoothstep(0, taper, L - acc[i]))) * (1 + jit * noise1(acc[i] * 0.14, seed))) };
}

/** 点刻：抖动的网格上按明暗取舍、按明暗定大小。返回 [x, y, r, ...] */
export function stipple({ region, tone = () => 0.5, gap = 1.6, rMin = 0.14, rMax = 0.42, th = 0.1, gamma = 1, seed = 13, jitter = 0.9, test = null }) {
  const b = bounds(region), r = rng(seed), isIn = test ?? ((p) => inside(p, region)), out = [];
  for (let y = b.y0; y <= b.y1; y += gap)
    for (let x = b.x0; x <= b.x1; x += gap) {
      const p = [x + (r() - 0.5) * gap * jitter, y + (r() - 0.5) * gap * jitter];
      if (!isIn(p)) continue;
      const q = clamp((tone(p) - th) / (1 - th));
      if (q <= 0 || r() > Math.pow(q, gamma)) continue;
      out.push(p[0], p[1], rMin + (rMax - rMin) * q * (0.7 + 0.3 * r()));
    }
  return out;
}

export function stipple2(o, night = {}) {
  const day = stipple(o);
  if (night === false) return { day, night: [] };
  const t = o.tone ?? (() => 0.5);
  return { day, night: stipple({ ...o, th: 0.45, rMax: (o.rMax ?? 0.42) * 0.7, tone: (p) => 1 - t(p), ...night }) };
}

/** 轮廓：背光一侧粗、受光一侧细。返回一圈带子（外环 + 反向的内环）。hole 说明这一环是个洞，受光的那边反过来 */
export function contour(poly, { w = 0.5, wDark = 1.35, light = [-0.6, -0.8], seed = 11, jit = 0.18, flip = false, hole = false } = {}) {
  const n = poly.length, L = norm(flip ? mul(light, -1) : light), outer = [], inner = [];
  let area = 0, run = 0;
  for (let i = 0, j = n - 1; i < n; j = i++) area += poly[j][0] * poly[i][1] - poly[i][0] * poly[j][1];
  const sgn = area > 0 !== hole ? -1 : 1;
  for (let i = 0; i < n; i++) {
    const a = poly[(i - 1 + n) % n], b = poly[(i + 1) % n];
    const nr = mul(perp(norm([b[0] - a[0], b[1] - a[1]])), sgn);
    const away = clamp(0.5 - 0.5 * (nr[0] * L[0] + nr[1] * L[1]));
    run += dist(poly[i], a);
    const ww = (w + (wDark - w) * smoothstep(0.35, 0.95, away)) * (1 + jit * noise1(run * 0.12, seed));
    outer.push(add(poly[i], mul(nr, ww / 2)));
    inner.push(add(poly[i], mul(nr, -ww / 2)));
  }
  return [outer, inner.reverse()];
}

/** 昼夜两套轮廓：夜里反过来，受光一侧粗。poly 可以是一个环或几个环，套在别的环里的算洞 */
export function contour2(poly, { w = 0.5, wDark = 1.35, ...o } = {}) {
  const rings = (Array.isArray(poly[0][0]) ? poly : [poly]).map((r, i, all) => [r, all.filter((q, j) => j !== i && inside(r[0], q)).length % 2 === 1]);
  return { day: rings.map(([r, hole]) => contour(r, { w, wDark, hole, ...o })), night: rings.map(([r, hole]) => contour(r, { w: w * 0.5, wDark: wDark * 0.68, hole, ...o, flip: true })) };
}

/** 落在纸上的影子：一团很淡的影，加一排横线。整套图都用这一种，东西才像摆在同一张纸上 */
export function castShadow(s, { cx, y, rx, ry = rx * 0.16, seed = 5, dir = 1, a = 1 }) {
  s.rgrad(null, [cx + dir * rx * 0.12, y], rx, [
    [0, [alpha("#4A382A", 0.26 * a), alpha("#000000", 0.55 * a)]],
    [0.7, [alpha("#4A382A", 0.08 * a), alpha("#000000", 0.18 * a)]],
    [1, [alpha("#4A382A", 0), alpha("#000000", 0)]],
  ], { scale: [1, ry / rx] });
  const c = cx + dir * rx * 0.1, X = rx * 0.86, Y = ry * 0.8;
  const tone = (p) => clamp(0.85 - Math.hypot((p[0] - c) / X, (p[1] - y) / Y) * 0.75);
  s.lines(hatch({ region: ellipsePts(c, y, X, Y, 40), gap: 1.5, tone, w0: 0.12, w1: 0.5, th: 0.18, taper: 4, seed, wobble: 0.15 }), "line3", { v: "d", o: 0.75 * a });
}

/**
 * 放射的脉：从一点散开，走远了、线距大了就分一次叉，疏密一直差不多（银杏叶、扇贝、菊瓣、扇骨）。
 *  from   散开的那一点；a0、a1 从几度到几度（0 朝右，-90 朝上）；reach 走多远
 *  gap    线距；bend(角度, 半径) 往旁边偏几度；map 最后把点再变一次（压扁、转、贴到面上）
 */
export function veins({ from = [0, 0], a0, a1, reach, start = 4, gap = 1.6, bend = () => 0, map = (p) => p, region = null, seed = 7 }) {
  const r = rng(seed), out = [], span = a1 - a0, first = Math.max(2, Math.round((deg(span) * start) / gap)), K = Math.ceil(Math.log2(Math.max(1, reach / start)));
  const n = first * 2 ** K, d = span / n;
  for (let i = 0; i <= n; i++) {
    let lv = K;
    while (lv > 0 && i % 2 ** (K - lv + 1) === 0) lv--;
    const own = a0 + d * i, half = 2 ** (K - lv), mum = lv ? own + (r() < 0.5 && i + half <= n ? half : -half) * d : own;
    const r0 = lv ? start * 2 ** lv * (0.78 + 0.5 * r()) : start * (0.7 + 0.5 * r()), pts = [];
    for (let q = r0; q <= reach; q += 0.9) {
      const a = own + (mum - own) * (1 - smoothstep(r0, r0 * 1.32 + 3, q)), t = deg(a + bend(a, q));
      const [x, y] = map([from[0] + q * Math.cos(t), from[1] + q * Math.sin(t)]);
      pts.push([x, y, deg(d * 2 ** Math.max(0, K - Math.floor(Math.log2(Math.max(1, q / start))))) * q]);
    }
    out.push(...spaced(pts, region));
  }
  return out;
}

/** 点的第三个数是线距：裁好以后拆成 { pts, gaps }，engrave 照线距收细 */
function spaced(pts, region) {
  return (region ? clipPolyline(pts, region) : [pts]).filter((r) => r.length > 2).map((r) => ({ pts: r.map(([x, y]) => [x, y]), gaps: r.map((p, i) => p[2] ?? (r[i + 1] ?? r[i - 1])[2] ?? 9) }));
}

/**
 * 主脉两边的侧脉（寻常的叶子、羽毛）：每隔 gap 一根，斜着出去，越走越往尖上弯。
 *  spine  主脉，从柄到尖的点列；angle 出去时跟主脉的夹角；curl 一路往前弯多少度；reach 最长走多远
 */
export function ribs({ spine, region, gap = 1.6, angle = 52, curl = 26, reach = 80, map = (p) => p }) {
  const out = [], mid = resample(spine, gap);
  for (const side of [1, -1]) {
    const all = mid.slice(1, -1).map((m, i) => {
      const t = Math.atan2(mid[i + 2][1] - mid[i][1], mid[i + 2][0] - mid[i][0]), pts = [map(m)];
      for (let q = 0, p = m; q < reach; q += 0.9) {
        const a = t + side * deg(angle - curl * Math.min(1, q / (reach * 0.6)));
        pts.push(map((p = [p[0] + 0.9 * Math.cos(a), p[1] + 0.9 * Math.sin(a)])));
      }
      return pts;
    });
    // 跟隔壁那根离多远：往里弯的一侧线会挤
    const far = (p, d, q) => (q ? Math.abs(d[0] * (q[1] - p[1]) - d[1] * (q[0] - p[0])) : 9);
    all.forEach((pts, i) => out.push(...spaced(pts.map((p, j) => {
      const d = norm([(pts[j + 1] ?? p)[0] - (pts[j - 1] ?? p)[0], (pts[j + 1] ?? p)[1] - (pts[j - 1] ?? p)[1]]);
      return [p[0], p[1], min(far(p, d, all[i - 1]?.[j]), far(p, d, all[i + 1]?.[j]))];
    }), region)));
  }
  return out;
}

/** 平放在纸上的薄东西（叶子、纸片、布）的影子：照它自己的形往右下错开一点，露出来的窄边上一排横线 */
export function flatShadow(s, edge, { dx = 1.8, dy = 2.6, a = 1, seed = 5 } = {}) {
  const rings = Array.isArray(edge[0][0]) ? edge : [edge], shift = (k) => rings.map((r) => r.map(([x, y]) => [x + dx * k, y + dy * k]));
  for (const k of [1.35, 1, 0.6]) s.fill(shift(k), [alpha("#4A382A", 0.09 * a), alpha("#000000", 0.24 * a)], { m: ["multiply", "normal"] });
  s.lines(hatch({ region: shift(1.15), gap: 1.35, tone: () => 0.62, w0: 0.12, w1: 0.56, th: 0.1, taper: 1.4, seed, wobble: 0.12 }), "line3", { v: "d", o: 0.7 * a });
}

// ── 明暗：手上只有一个平面的形时，用这几样编出 tone(p) ──────────────────────────

export const unit = (v) => {
  const l = Math.hypot(v[0], v[1], v[2]) || 1;
  return [v[0] / l, v[1] / l, v[2] / l];
};
const LIGHT = unit([-0.55, -0.75, 0.62]); // 画面坐标：左上、朝着看的人

/** 鼓起来的一团（泥、蜡、石子、果子）：离边越远越高。depth 是从边到顶的水平距离 */
export function domeTone(poly, { depth = 30, height = 1, light = LIGHT, ambient = 0.08, amp = 0.95, rim = 0.12 } = {}) {
  const L = unit(light);
  const h = (x, y) => {
    const d = Math.min(1, edgeDist([x, y], poly) / depth);
    return Math.sqrt(1 - (1 - d) * (1 - d)) * depth * height;
  };
  return ([x, y]) => {
    const e = 1.2, n = unit([(h(x - e, y) - h(x + e, y)) / (2 * e), (h(x, y - e) - h(x, y + e)) / (2 * e), 1]);
    const lam = Math.max(0, n[0] * L[0] + n[1] * L[1] + n[2] * L[2]);
    return clamp(ambient + amp * (1 - lam) - rim * (1 - smoothstep(0, 3.5, edgeDist([x, y], poly))));
  };
}

/** 从 a 到 b 的线性明暗 */
export function rampTone(a, b, t0, t1) {
  const v = [b[0] - a[0], b[1] - a[1]], L2 = v[0] * v[0] + v[1] * v[1] || 1;
  return (p) => t0 + (t1 - t0) * clamp(((p[0] - a[0]) * v[0] + (p[1] - a[1]) * v[1]) / L2);
}

/** 圆斑：中心 c、半径 r 里加 k（负的是提亮），叠在别的 tone 上用 */
export const toneSpot = (c, r, k) => (p) => k * (1 - smoothstep(0, r, Math.hypot(p[0] - c[0], p[1] - c[1])));
export const toneAdd = (...fs) => (p) => clamp(fs.reduce((s, f) => s + f(p), 0));
export const toneNoise = (f, amt, sc = 0.05, seed = 1) => (p) => clamp(f(p) + amt * noise2(p[0] * sc, p[1] * sc, seed));
