// 火柴盒。半开着，三根火柴掉在外面，一根划过了。
// 看这几笔：每个面一个方向；纸面上的画跟着面的透视走（label 把面上的坐标变成画面坐标）；划火的那条磨砂纸用点刻；小东西一根一根重复，每根都差一点。

import {
  Scene, alpha, block, castShadow, clamp, contour2, hatch, hatch2, hull, line, night, noise2, place, projector, rng,
  solid, stipple2,
} from "../lib/index.mjs";

export default function matchbox() {
  const s = new Scene({ w: 230, h: 170, ground: 140, name: "matchbox" });
  const P = projector({ cx: 104, cy: 96, elev: 40 }), rnd = rng(9);
  const YAW = -24, W = 92, H = 22, D = 56, OUT = 34; // 盒套的长、高、宽，抽屉拉出来多少
  const put = place({ ry: YAW }), Q = (x, y, z) => P(...put([x, y, z]));
  castShadow(s, { cx: 118, y: 132, rx: 92, ry: 16, seed: 6 });

  /** 一个面：填色、按明暗排线 */
  const face = (poly, col, tone, angle, seed, o = {}) => {
    s.fill(poly, col);
    s.lines2(hatch2({ region: poly, angle, gap: 1.5, tone: (p) => clamp(tone + 0.1 * noise2(p[0] * 0.05, p[1] * 0.07, seed)), w0: 0.1, w1: 0.8, th: 0.2, taper: 3, seed, ...o }, { th: 0.4, w1: 0.45 }), "line", "line", { oDay: 0.72, oNight: 0.4 });
  };
  const edge = (poly, w = 0.45, wDark = 1.1, seed = 1) => s.rings2(contour2(poly, { w, wDark, seed }), "line", "line", { oDay: 0.92, oNight: 0.8 });
  /** 一根火柴：从 a 到 b（世界坐标），头在 b */
  const match = (a, b, burnt = false, seed = 1) => {
    const [p, q] = [P(...a), P(...b)], L = Math.hypot(q[0] - p[0], q[1] - p[1]), u = [(q[0] - p[0]) / L, (q[1] - p[1]) / L], n = [-u[1], u[0]], w = 1.5;
    const at = (t, k) => [p[0] + u[0] * t + n[0] * k, p[1] + u[1] * t + n[1] * k];
    const upper = [at(0, -w), at(L, -w), at(L, 0.1), at(0, 0.1)], lower = [at(0, 0.1), at(L, 0.1), at(L, w), at(0, w)], stick = [at(0, -w), at(L, -w), at(L, w), at(0, w)];
    s.fill(upper, ["#EBD3A2", night("#EBD3A2", 0.5)]);
    s.fill(lower, ["#C69E66", night("#C69E66", 0.42)]);
    if (burnt) s.lgrad(stick, at(L * 0.55, 0), at(L, 0), [[0, [alpha("#3A2A20", 0), alpha("#120C08", 0)]], [0.5, [alpha("#3A2A20", 0.8), alpha("#120C08", 0.85)]], [1, ["#2A201A", "#0E0A07"]]]);
    s.lines([line([at(2, -0.5), at(L * 0.4, -0.7), at(L * 0.8, -0.4)], { w: 0.3, taper: 6, seed }), line([at(4, 0.8), at(L * 0.6, 0.7)], { w: 0.34, taper: 6, seed })], [alpha("#7A5630", 0.8), alpha("#E9D2A4", 0.4)]);
    edge(stick, 0.35, 0.8, seed);
    const head = Array.from({ length: 22 }, (_, i) => {
      const g = (i / 22) * Math.PI * 2, k = 1 + 0.06 * Math.sin(3 * g + seed);
      return at(L + 1.4 + 4.3 * k * Math.cos(g), 2.7 * k * Math.sin(g));
    });
    s.fill(head, burnt ? ["#2B2420", "#15100D"] : ["#B4382C", night("#B4382C", 0.6)]);
    s.dots2(stipple2({ region: head, tone: (c) => clamp(0.55 + 0.4 * (((c[0] - at(L, 0)[0]) * n[0] + (c[1] - at(L, 0)[1]) * n[1]) / 2.7)), gap: 0.85, rMin: 0.14, rMax: 0.34, seed }), burnt ? ["#0E0A08", "#0E0A08"] : ["#5E140E", "#5E140E"], ["#F0B8A0", "#F0B8A0"], { oDay: 0.9, oNight: 0.4 });
    if (!burnt) s.lines([line([at(L - 1, -1.3), at(L + 1.4, -1.6), at(L + 3.6, -1)], { w: 0.75, taper: 1.6 })], [alpha("#FFE3D2", 0.85), alpha("#FFD2BC", 0.6)]);
    edge(head, 0.35, 0.85, seed + 3);
  };

  // ── 抽屉 ── 先画里面：底、远处的两面内壁，再放火柴，最后近处的外壁压上来
  const x0 = W / 2 - 4, x1 = W / 2 + OUT, h = H - 3, d = D / 2 - 1.6, t = 1.2;
  const quad = (...v) => v.map((q) => Q(...q));
  const card = ["#D9BE92", night("#D9BE92", 0.42)];
  face(quad([x0, 1, -d], [x1, 1, -d], [x1, 1, d], [x0, 1, d]), ["#B99B6C", night("#B99B6C", 0.32)], 0.66, -YAW * 0.6, 21);
  face(quad([x0, 1, -d], [x1, 1, -d], [x1, h, -d], [x0, h, -d]), card, 0.5, 78, 22);
  face(quad([x1, 1, -d], [x1, 1, d], [x1, h, d], [x1, h, -d]), card, 0.42, 82, 23);
  for (let i = 0; i < 13; i++) {
    const z = -d + 4.4 + (i % 7) * 7.1 + (i > 6 ? 3.4 : 0) + (rnd() - 0.5), y = i > 6 ? 10.4 : 6, x = x1 - 7.6 - rnd() * 2.4, skew = (rnd() - 0.5) * 2.2;
    if (z < d - 3) match(put([x0 - 6, y, z]), put([x, y, z + skew]), false, 30 + i);
  }
  const wallF = quad([x0, 0, d + t], [x1 + t, 0, d + t], [x1 + t, h, d + t], [x0, h, d + t]), wallR = quad([x1 + t, 0, d + t], [x1 + t, 0, -d - t], [x1 + t, h, -d - t], [x1 + t, h, d + t]);
  face(wallF, card, 0.4, -YAW * 0.45, 24);
  face(wallR, card, 0.62, 80, 25);
  for (const lip of [quad([x0, h, d], [x1 + t, h, d], [x1 + t, h, d + t], [x0, h, d + t]), quad([x1, h, d], [x1 + t, h, d], [x1 + t, h, -d], [x1, h, -d]), quad([x0, h, -d - t], [x1 + t, h, -d - t], [x1 + t, h, -d], [x0, h, -d])]) {
    s.fill(lip, ["#F2E2C2", night("#F2E2C2", 0.5)]);
    edge(lip, 0.25, 0.5, 26);
  }
  for (const [i, w] of [wallF, wallR].entries()) edge(w, 0.45, 1.1, 27 + i);

  // ── 盒套 ──
  const [sv, sf] = block(W, H, D, put), seen = solid(sv, sf, P);
  const by = (i) => seen.find((f) => f.i === i);
  // 套口投在抽屉上的影
  s.clip([...wallF, ...quad([x0, h, -d], [x1, h, -d])].length ? hull([...wallF, ...quad([x0, h, -d - t], [x1, h, -d - t], [x1, 0, d + t])]) : wallF, () =>
    s.lgrad(hull([...wallF, ...quad([x0, h, -d - t], [x1, h, -d - t])]), Q(W / 2, h, 0), Q(W / 2 + 12, h, 0), [[0, [alpha("#1E130A", 0.62), alpha("#000000", 0.7)]], [1, [alpha("#1E130A", 0), alpha("#000000", 0)]]]));
  const front = by(2), topF = by(0);
  // 磨砂的那一条
  s.fill(front.poly, ["#8A5A44", night("#8A5A44", 0.46)]);
  const strike = quad([-W / 2 + 1.5, 3.4, D / 2], [W / 2 - 1.5, 3.4, D / 2], [W / 2 - 1.5, H - 3.4, D / 2], [-W / 2 + 1.5, H - 3.4, D / 2]);
  s.fill(strike, ["#4E352C", "#221511"]);
  s.dots2(stipple2({ region: strike, tone: (p) => 0.62 + 0.25 * noise2(p[0] * 0.08, p[1] * 0.2, 3), gap: 1.15, rMin: 0.16, rMax: 0.42, seed: 31 }, { th: 0.2 }), ["#1C100C", "#1C100C"], ["#C79A84", "#C79A84"], { oDay: 0.95, oNight: 0.5 });
  s.dots(stipple2({ region: strike, tone: () => 0.4, gap: 2.1, rMin: 0.14, rMax: 0.3, seed: 32 }, false).day, [alpha("#E9C0A8", 0.7), alpha("#E9C0A8", 0.2)]);
  // 划过的几道
  s.clip(strike, () => s.lines([[-20, 5, 14, 9], [-8, 13, 24, 10], [6, 5, 30, 8]].map(([a, b, c, e], i) => line([Q(a, b, D / 2), Q((a + c) / 2, (b + e) / 2 + 0.6, D / 2), Q(c, e, D / 2)], { w: 1.1, taper: 9, seed: i })), [alpha("#D8A98E", 0.8), alpha("#D8A98E", 0.5)]));
  s.lines2(hatch2({ region: front.poly, angle: -YAW * 0.42, gap: 1.5, tone: () => 0.5, w0: 0.1, w1: 0.6, th: 0.2, seed: 33 }, false), "line", "line", { oDay: 0.55 });

  // 纸标：一轮月亮，三道水，两根芦苇。都是面上的坐标，(0, 0) 在左后角，label 变成画面
  const label = ([u, v]) => Q(-W / 2 + u, H, -D / 2 + v), on = (pts) => pts.map(label);
  s.fill(topF.poly, ["#E9DCC0", night("#E9DCC0", 0.4)]);
  const inner = on([[4, 4], [W - 4, 4], [W - 4, D - 4], [4, D - 4]]);
  s.fill(inner, ["#2F5D62", "#16302F"]);
  s.clip(inner, () => {
    const disc = (cx, cy, r) => on(Array.from({ length: 60 }, (_, i) => [cx + r * Math.cos((i / 60) * Math.PI * 2), cy + r * Math.sin((i / 60) * Math.PI * 2)]));
    s.lines(hatch({ region: inner, angle: -YAW * 0.6, gap: 1.35, tone: (p) => clamp(0.7 - 0.9 * Math.exp(-((Math.hypot(p[0] - label([56, 21])[0], (p[1] - label([56, 21])[1]) * 1.4) / 24) ** 2))), w0: 0.12, w1: 0.72, th: 0.16, seed: 34 }), ["#10282B", "#10282B"], { o: [0.85, 0.7] });
    s.fill(disc(56, 21, 12), ["#F3E3B4", "#E2C98C"]);
    s.dots(stipple2({ region: disc(56, 21, 12), tone: (p) => clamp(0.1 + (p[0] - label([50, 18])[0]) / 40), gap: 1.5, seed: 35 }, false).day, [alpha("#A98A4A", 0.9), alpha("#6A5024", 0.9)]);
    for (const [k, v] of [[0, 38], [1, 43], [2, 48]]) {
      const wave = Array.from({ length: 70 }, (_, i) => [2 + i * 1.3, v + 1.1 * Math.sin(i * 0.42 + k * 1.7)]);
      s.lines([line(on(wave), { w: 1.15 - k * 0.12, taper: 16 })], ["#CFE0D2", "#9DB8AC"]);
    }
    for (const [x, lean, L] of [[20, 5, 36], [27, 9, 28]]) {
      const stem = Array.from({ length: 16 }, (_, i) => [x + lean * (i / 15) ** 2, D - 4 - (L * i) / 15]);
      s.lines([line(on(stem), { w: 1, taper: 4, wEnd: 0.6 })], ["#E7CF9A", "#C9AE72"]);
      const [a, b] = stem[15], plume = [[0, 0], [2.4, 3], [2.6, 8], [0.4, 12], [-1.8, 8], [-1.6, 3]].map(([p, q]) => [a + p + q * -0.12, b + q - 3]);
      s.fill(on(plume), ["#C98B4A", "#8E6030"]);
      s.lines(plume.slice(1).map((p, i) => line(on([[a, b + 2 + i], p]), { w: 0.4, taper: 1 })), [alpha("#5A3416", 0.8), alpha("#F0D09A", 0.4)]);
    }
  });
  s.stroke(on([[2.2, 2.2], [W - 2.2, 2.2], [W - 2.2, D - 2.2], [2.2, D - 2.2]]), ["#A8452F", "#C0664A"], 0.7);
  s.lines2(hatch2({ region: topF.poly, angle: 62, gap: 1.7, tone: (p) => clamp(0.1 + (p[0] - 60) / 420 + 0.1 * noise2(p[0] * 0.05, p[1] * 0.06, 3)), w0: 0.08, w1: 0.5, th: 0.16, seed: 36 }, false), "line", "line", { oDay: 0.5 });
  // 套子的纸是一层，棱上磨白了一点
  s.lines([line([Q(-W / 2, H, D / 2), Q(0, H, D / 2), Q(W / 2, H, D / 2)], { w: 1.1, taper: 16, wEnd: 0.4 }), line([Q(W / 2, H, D / 2), Q(W / 2, H, 0), Q(W / 2, H, -D / 2)], { w: 0.9, taper: 14, wEnd: 0.3 })], [alpha("#FFF6E2", 0.95), alpha("#FFEFC8", 0.7)]);
  edge(front.poly, 0.45, 1.2, 37);
  edge(topF.poly, 0.45, 1, 38);

  // ── 掉在外面的三根 ──
  const lay = (x, z, ang, len, burnt, seed) => {
    const a = (ang * Math.PI) / 180, e = [x + len * Math.cos(a), 1.5, z + len * Math.sin(a)], p = P(x, 0, z), q = P(...e);
    s.lines([line([[p[0] + 1, p[1] + 2.6], [(p[0] + q[0]) / 2 + 1, (p[1] + q[1]) / 2 + 2.8], [q[0] + 4, q[1] + 2.8]], { w: 2.2, taper: 6 })], [alpha("#4A382A", 0.3), alpha("#000000", 0.5)]);
    match([x, 1.5, z], e, burnt, seed);
  };
  lay(-54, 52, 6, 46, false, 51);
  lay(-20, 60, -13, 46, false, 52);
  lay(44, 56, 14, 45, true, 53);
  return s;
}
