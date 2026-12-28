// 玻璃罐，装着半罐糖。
// 看这几笔：透明的东西反着来，自己几乎不排线，靠边上的双线、口沿、厚厚的底和几条反光；
// 次序是：后壁 → 里头的东西（照样实底、排线）→ 贴着玻璃压暗一层 → 前面的反光 → 口沿和盖子。

import {
  Scene, alpha, castShadow, clamp, contour2, ellipsePts, glaze, hatch2, lathe, engrave2, line, night, relief, rng, smoothOpen,
} from "../lib/index.mjs";

export default function candyJar() {
  const s = new Scene({ w: 170, h: 190, ground: 170, name: "candy-jar" }), rnd = rng(14), CX = 85;
  castShadow(s, { cx: 92, y: 166, rx: 60, ry: 10, seed: 7 });

  // ── 瓶身 ── 半边轮廓 [离中线多远, 高]，左右一照就是整个形
  const half = smoothOpen([[27, 47], [28, 53], [41, 60], [47, 72], [47.6, 100], [47, 140], [44, 158], [36, 165]], 0.9, 1).poly;
  const sym = (inset = 0, y0 = 0, y1 = 0) => {
    const h = half.filter(([, y]) => y >= 47 + y0 && y <= 165 - y1).map(([x, y]) => [x - inset, y]);
    return [...h.map(([x, y]) => [CX - x, y]), ...h.slice().reverse().map(([x, y]) => [CX + x, y])];
  };
  const base = ellipsePts(CX, 164.5, 36, 5.4, 40, 0, Math.PI), wall = [...sym().slice(0, half.length), ...base.slice().reverse(), ...sym().slice(half.length)];
  const inside = [...sym(3.2, 2, 6).slice(0, sym(3.2, 2, 6).length / 2), ...ellipsePts(CX, 156.6, 40.6, 5.2, 30, 0, Math.PI).reverse(), ...sym(3.2, 2, 6).slice(sym(3.2, 2, 6).length / 2)];
  s.fill(wall, [alpha("#CFE0DC", 0.42), alpha("#3C5654", 0.5)]);

  // ── 糖 ── 从后往前、从下往上堆；每颗都是一件小东西：实底、一弯排线、一点反光、轮廓
  const COL = ["#C9484A", "#E0A23C", "#7FA36A", "#D98A94", "#E8D3A0", "#6C8FA8"];
  s.clip(inside, () => {
    const balls = [];
    for (let row = 0; row < 6; row++) for (let i = 0; i < 7; i++) balls.push([CX - 42 + i * 13.6 + (row % 2) * 6.8 + (rnd() - 0.5) * 3, 154 - row * 10.6 + (rnd() - 0.5) * 3 + (row === 5 ? 3 * Math.abs(i - 3) : 0), 7.2 + rnd() * 0.9, rnd()]);
    for (const [x, y, q, k] of balls.sort((a, b) => a[1] - b[1])) {
      if (y < 104 + 6 * rnd()) continue;
      const c = COL[Math.floor(k * COL.length)], e = ellipsePts(x, y, q, q * 0.96, 28), deep = clamp((y - 100) / 90);
      s.fill(e, [c, night(c, 0.5)]);
      s.lines2(hatch2({ region: e, angle: 18, gap: 1.25, tone: (p) => clamp(0.46 + ((p[0] - x) * 0.6 + (p[1] - y) * 0.8) / q * 0.55 + 0.2 * deep), w0: 0.1, w1: 0.78, th: 0.3, taper: 2, seed: Math.round(k * 99), warp: (p) => [p[0], p[1] + 2.4 * (1 - ((p[0] - x) / q) ** 2)] }), "line", "line", { oDay: 0.78, oNight: 0.45, inside: e });
      s.fill(ellipsePts(x - q * 0.36, y - q * 0.4, q * 0.26, q * 0.17, 14, 0, Math.PI * 2, -0.6), ["#FFF8EA", alpha("#FFF1D8", 0.7)]);
      s.rings2(contour2(e, { w: 0.35, wDark: 0.95, seed: Math.round(k * 50) }), "line", "line", { oDay: 0.88, oNight: 0.6 });
    }
    // 贴着玻璃两边压暗一层：里头的东西到边上会深、会挤
    s.lgrad(inside, [CX - 45, 0], [CX - 30, 0], [[0, [alpha("#2F4A48", 0.5), alpha("#050B0B", 0.55)]], [1, [alpha("#2F4A48", 0), alpha("#050B0B", 0)]]]);
    s.lgrad(inside, [CX + 24, 0], [CX + 45, 0], [[0, [alpha("#2F4A48", 0), alpha("#050B0B", 0)]], [1, [alpha("#2F4A48", 0.62), alpha("#050B0B", 0.66)]]]);
  });

  // ── 玻璃 ── 只在右边最暗的一溜刻几根，跟着瓶身往里弯
  const edge = [];
  for (let k = 0; k < 5; k++) edge.push(line(half.filter(([, y]) => y > 62 + k * 3 && y < 156 - k * 4).map(([x, y]) => [CX + x - 1.4 - k * 1.5, y]), { w: 0.62 - k * 0.09, taper: 22, seed: k }));
  s.lines(edge, "line", { v: "d", o: 0.62 });
  s.lines([line(half.filter(([, y]) => y > 60 && y < 158).map(([x, y]) => [CX - x + 3.2, y]), { w: 0.5, taper: 16 }), line(half.filter(([, y]) => y > 60 && y < 158).map(([x, y]) => [CX + x - 3.2, y]), { w: 0.55, taper: 16 })], "line", { o: [0.72, 0.6] });
  // 厚底：亮一道、暗一道
  s.lines([line(ellipsePts(CX, 157, 38, 5.4, 40, 0.12, Math.PI - 0.12), { w: 0.9, taper: 14 })], "line", { o: [0.8, 0.5] });
  s.lines([line(ellipsePts(CX, 160.4, 37, 5.2, 40, 0.5, Math.PI - 0.2), { w: 1.5, taper: 18 })], [alpha("#FFFFFF", 0.95), alpha("#E9F6F2", 0.7)]);
  // 反光：左边一长条，边上再一条细的，右下一小截
  const strip = (x0, x1, y0, y1) => half.filter(([, y]) => y >= y0 && y <= y1);
  const long = strip(0, 0, 68, 144), glare = [...long.map(([x, y]) => [CX - x + 9, y]), ...long.slice().reverse().map(([x, y]) => [CX - x + 14.5, y])];
  s.fill(smoothOpen(glare.filter((_, i) => i % 6 === 0), 0.8, 1).poly, [alpha("#FFFFFF", 0.82), alpha("#EAF6F2", 0.42)]);
  s.lines([line(strip(0, 0, 74, 126).map(([x, y]) => [CX - x + 18, y]), { w: 0.9, taper: 14 }), line(strip(0, 0, 118, 148).map(([x, y]) => [CX + x - 10, y]), { w: 1.3, taper: 10 })], [alpha("#FFFFFF", 0.85), alpha("#EAF6F2", 0.5)]);
  s.rings2(contour2(wall, { w: 0.55, wDark: 1.35, seed: 31 }), "line", "line", { oDay: 0.92, oNight: 0.85 });

  // ── 盖子 ── 车出来的一块软木，压着一圈口沿
  const rim = [...ellipsePts(CX, 48, 31, 4.6, 40, 0, Math.PI), [CX - 31, 44], ...ellipsePts(CX, 44, 31, 4.6, 40, Math.PI, Math.PI * 2)];
  const cork = relief({ parts: lathe([[0, 40], [22, 40], [24.4, 38.6], [25.4, 34], [24.6, 14], [23.4, 11], [0, 11]]), box: [-27, 9, -27, 27, 42, 27], cx: CX, cy: 60, elev: 12, skin: glaze({ size: 0.995, ambient: 0.12 }) }), ce = cork.outline();
  s.fill(ce, ["#C49A66", night("#C49A66", 0.48)]);
  s.lines2(engrave2(cork.cut((x, y, z) => Math.atan2(x, z) * 24, 1.5), { w0: 0.14, w1: 0.85, th: 0.24, floor: 0.12, taper: 3 }, { floor: 0 }), "line", "line", { oDay: 0.7, oNight: 0.45, inside: ce });
  s.rings2(contour2(ce, { w: 0.45, wDark: 1.2, seed: 33 }), "line", "line", { oDay: 0.92, oNight: 0.8 });
  s.fill(rim, [alpha("#E4EFEC", 0.86), alpha("#4E6A68", 0.8)]);
  s.lines([line(ellipsePts(CX, 45.6, 29.4, 4, 40, 0.35, Math.PI - 0.5), { w: 1.2, taper: 12 })], [alpha("#FFFFFF", 0.95), alpha("#EAF6F2", 0.7)]);
  s.rings2(contour2(rim, { w: 0.45, wDark: 1.1, seed: 34 }), "line", "line", { oDay: 0.92, oNight: 0.8 });
  return s;
}
