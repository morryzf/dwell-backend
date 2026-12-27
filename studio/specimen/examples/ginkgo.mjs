// 银杏叶。两片，一片翻过来，叠着放在纸上。
// 看这几笔：薄的东西不塑体块，一个点环就够；叶脉从柄头放射、走远了分叉（veins）；明暗顺着叶子的褶子走；平放的影子照自己的形错开（flatShadow）。

import {
  Scene, alpha, blobPts, clamp, contour2, engrave2, flatShadow, line, night, noise1, noise2, rng, rot, smoothOpen,
  smoothShape, stipple2, veins,
} from "../lib/index.mjs";

export default function ginkgo() {
  const s = new Scene({ w: 220, h: 150, ground: 140, name: "ginkgo" });
  const rnd = rng(12);

  /** 一片叶子：at 柄头落在哪，turn 转几度，size 多大，back 是不是翻过来的 */
  const leaf = ({ at, turn, size, notch, seed, back = false }) => {
    // 叶子自己的坐标：柄头在原点，叶面朝上散开；SQ 是平放着斜看过去压扁的那一点
    const SQ = 0.86, put = ([x, y]) => {
      const p = rot([x, y], (turn * Math.PI) / 180);
      return [at[0] + p[0], at[1] + p[1] * SQ];
    };
    const A = 74; // 扇面往两边各张开多少度
    const rim = (a) => {
      const k = a / A, cut = Math.exp(-(((a - 3) / 5.5) ** 2)) * notch;
      return size * (0.92 + 0.08 * Math.cos(k * 2.6) + 0.036 * noise1(a * 0.075, seed) + 0.018 * noise1(a * 0.27, seed + 5)) * (1 - cut) * (1 - 0.16 * Math.abs(k) ** 5);
    };
    const ring = [[1.6, 1.4], [-1.6, 1.4]];
    const dir = (a, r) => [r * Math.sin((a * Math.PI) / 180), -r * Math.cos((a * Math.PI) / 180)];
    for (const q of [0.18, 0.4, 0.66]) ring.push(dir(-A + 7 * (1 - q) ** 2, size * q));
    for (let a = -A; a <= A; a += 2) ring.push(dir(a, rim(a)));
    for (const q of [0.66, 0.4, 0.18]) ring.push(dir(A - 7 * (1 - q) ** 2, size * q));
    const edge = smoothShape(ring.map(put), 0.9, 0.6).poly;

    // 叶柄：先垫影子，再画
    const stem = smoothOpen([[0, -1], [1.5, size * 0.2], [5, size * 0.42], [13, size * 0.62], [22, size * 0.7]].map(put), 1, 0.8).poly;
    const band = (w0, w1) => {
      const l = [], r = [];
      stem.forEach((p, i) => {
        const a = stem[Math.max(0, i - 1)], b = stem[Math.min(stem.length - 1, i + 1)], L = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
        const t = i / (stem.length - 1), w = w0 + (w1 - w0) * t + (t > 0.93 ? 0.7 : 0);
        l.push([p[0] - (w * (b[1] - a[1])) / L, p[1] + (w * (b[0] - a[0])) / L]);
        r.push([p[0] + (w * (b[1] - a[1])) / L, p[1] - (w * (b[0] - a[0])) / L]);
      });
      return [...l, ...r.reverse()];
    };
    const stalk = band(1.7, 1.15), col = back ? "#E6CC78" : "#E9B934";
    flatShadow(s, stalk, { dx: 1.4, dy: 2, seed });
    flatShadow(s, edge, { seed: seed + 1 });
    s.fill(stalk, ["#B99A3C", night("#B99A3C", 0.52)]);
    s.lines([line(stem.map(([x, y]) => [x + 0.5, y + 0.5]), { w: 0.8, taper: 8 })], "line", { v: "d", o: 0.7 });
    s.lines([line(stem.map(([x, y]) => [x - 0.45, y - 0.45]), { w: 0.6, taper: 8 })], [alpha("#FFF3C4", 0.9), alpha("#FFEFB4", 0.6)]);
    s.rings2(contour2(stalk, { w: 0.35, wDark: 0.9, seed }));

    // 叶面：实底，往柄头去偏青，边上偏褐
    s.fill(edge, [col, night(col, 0.56)]);
    s.clip(edge, () => {
      const root = put([0, 0]), heart = put([size * -0.24, size * -0.6]);
      s.rgrad(null, heart, size * 0.62, [[0, [alpha("#FFE98E", back ? 0.5 : 0.8), alpha("#C9A03C", 0.34)]], [1, [alpha("#FFE98E", 0), alpha("#C9A03C", 0)]]], { scale: [1, 0.72], rot: turn });
      s.rgrad(null, root, size * 0.6, [[0, [alpha("#8E9A36", 0.72), alpha("#3C4414", 0.66)]], [1, [alpha("#8E9A36", 0), alpha("#3C4414", 0)]]]);
      s.rgrad(null, put([size * 0.7, size * -0.42]), size * 0.62, [[0, [alpha("#B8641C", 0.46), alpha("#2A1403", 0.5)]], [1, [alpha("#B8641C", 0), alpha("#2A1403", 0)]]]);
    });
    // 褶子：叶面从柄头起一道道隆起，右边整个背光
    const local = (p) => {
      const q = rot([p[0] - at[0], (p[1] - at[1]) / SQ], (-turn * Math.PI) / 180);
      return [(Math.atan2(q[0], -q[1]) * 180) / Math.PI, Math.hypot(q[0], q[1])];
    };
    const tone = (p) => {
      const [a, r] = local(p), k = r / size;
      const fold = 0.2 * Math.sin(a * 0.17 + 1.1 + seed) * k + 0.08 * Math.sin(a * 0.43 + seed) * k;
      return clamp((back ? 0.34 : 0.36) + 0.24 * (a / A) + fold + 0.42 * Math.max(0, 1 - r / (size * 0.34)) + 0.2 * Math.exp(-(((a - 7) / 5) ** 2)) * k + 0.08 * noise2(p[0] * 0.06, p[1] * 0.06, seed));
    };
    const v = veins({ from: [0, 2], a0: -90 - A, a1: -90 + A, reach: size * 1.08, start: 7, gap: 1.35, bend: (a, r) => 2.6 * noise2(r * 0.035, a * 0.05, seed), map: put, region: edge, seed });
    s.lines2(engrave2(v, { tone, w0: 0.13, w1: back ? 0.64 : 0.74, th: 0.2, floor: 0.12, taper: 5 }, { floor: 0, th: 0.36, w1: 0.5 }), "line", ["#FFEDB2", "#FFEDB2"], { oDay: back ? 0.66 : 0.78, oNight: 0.5, inside: edge });
    // 焦了的边、几点霉斑
    s.clip(edge, () => {
      for (let i = 0; i < 7; i++) {
        const a = -A + rnd() * 2 * A, c = put(dir(a, rim(a) * 1.01)), q = 1.6 + 3.4 * rnd() ** 2;
        s.fill(smoothShape(blobPts(...c, q * 1.5, q, { n: 14, rough: 0.5, seed: seed + i, rotA: ((a + turn) * Math.PI) / 180 })).poly, [alpha("#8A4614", 0.66), alpha("#2C1604", 0.7)]);
      }
      s.dots2(stipple2({ region: edge, tone: (p) => clamp(0.24 + 0.5 * noise2(p[0] * 0.05, p[1] * 0.05, seed + 5)), gap: 2.8, rMin: 0.16, rMax: 0.5, th: 0.3, seed }), ["#7A3E10", "#7A3E10"], ["#FFEDB2", "#FFEDB2"], { oDay: 0.7, oNight: 0.22 });
    });
    // 边沿接住光的一线
    const lit = [];
    for (let a = -A + 4; a <= -4; a += 2) lit.push(put(dir(a, rim(a) - 1)));
    s.lines([line(lit, { w: 0.9, taper: 16 })], [alpha("#FFF9DC", 0.9), alpha("#FFF0BC", 0.6)]);
    s.rings2(contour2(edge, { w: 0.42, wDark: 1.15, seed: seed + 3 }));
  };

  leaf({ at: [138, 84], turn: 34, size: 74, notch: 0.34, seed: 3, back: true });
  leaf({ at: [84, 97], turn: -20, size: 86, notch: 0.46, seed: 8 });
  return s;
}
