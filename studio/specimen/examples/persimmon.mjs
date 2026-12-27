// 柿子。果皮、干了的萼、一截丁字枝。
// 看这几笔：顺着形走的刻线（relief）、薄蜡面上一小片硬边的反光、萼片上顺着叶脉的短线、果肩上的点刻。

import {
  Scene, alpha, bump, castShadow, clamp, contour2, egg, engrave, engrave2, glaze, line, matte, melt, night, noise2,
  relief, rod, smoothstep, stipple2,
} from "../lib/index.mjs";

export default function persimmon() {
  const s = new Scene({ w: 220, h: 170, ground: 134, name: "persimmon" });
  castShadow(s, { cx: 112, y: 133, rx: 72, seed: 4 });

  // ── 形 ── 果身：压扁的一只，四道很浅的沟，顶上凹下去一点坐着萼
  const top = (r) => 39 * Math.sqrt(Math.max(0, 1 - (r / 52) ** 2)) - 5 * Math.exp(-((r / 13) ** 2));
  const fruit = bump(egg(52, 39, 52), (x, y, z) => {
    const r = Math.hypot(x, z);
    return (1.5 * Math.cos(4 * Math.atan2(z, x) + 0.5) * smoothstep(4, 40, r) - 5 * Math.exp(-((r / 13) ** 2))) * smoothstep(-6, 22, y);
  });
  // 萼：四片，贴着果肩伏下去，尖上翘起来
  const calyx = (x, y, z) => {
    const r = Math.hypot(x, z), a = Math.atan2(z, x) + 0.32, k = Math.abs(Math.cos(2 * a));
    const edge = 31 * (0.36 + 0.64 * Math.pow(k, 0.7)) + 1.2 * Math.sin(a * 9);
    const lift = 1.2 + 7.5 * Math.pow(Math.min(r, 34) / 31, 3) + 0.9 * Math.sin(a * 8 + 1) * smoothstep(8, 24, r);
    return Math.max((Math.abs(y - top(r) - lift) - 0.75) * 0.62, (r - edge) * 0.62);
  };
  const twig = melt(1.5, rod([0, 33, 0], [1.5, 47, -1], 2.9, 2.5), rod([-10, 48, 1.5], [14, 47.5, -3.5], 2.3, 2.9));
  const r = relief({
    parts: { fruit, calyx, twig }, box: [-56, -40, -56, 56, 54, 56], cx: 110, cy: 92, elev: 33, shadow: 0.55,
    skin: { fruit: glaze({ amp: 0.92, size: 0.952, crevice: 0.5 }), calyx: matte({ ambient: 0.16, crevice: 0.3 }), twig: matte({ ambient: 0.2 }) },
  });

  // ── 果身 ── 实底，再压两层淡彩：受光处偏黄，背光处偏红
  const skin = r.outline("fruit");
  s.fill(skin, ["#DC7B36", night("#DC7B36", 0.44)]);
  s.clip(skin, () => {
    s.rgrad(null, [84, 78], 62, [[0, [alpha("#F6B765", 0.85), alpha("#B8743A", 0.5)]], [1, [alpha("#F6B765", 0), alpha("#B8743A", 0)]]], { scale: [1.1, 0.72], rot: -18 });
    s.rgrad(null, [148, 132], 74, [[0, [alpha("#A8401A", 0.62), alpha("#1E0B04", 0.62)]], [1, [alpha("#A8401A", 0), alpha("#1E0B04", 0)]]], { scale: [1.2, 0.6], rot: -14 });
  });
  s.lines2(engrave2(r.cut((x, y, z) => y + 0.1 * z, 1.6, { part: "fruit" }), { w1: 1.02, th: 0.24, gamma: 1.25 }, { w1: 0.74, th: 0.34 }), "line", ["#F7C58A", "#F7C58A"], { oDay: 0.84, oNight: 0.62, inside: skin });
  // 最暗的一侧再交叉一组
  s.lines(engrave(r.cut((x, y, z) => Math.atan2(x, z) * 46, 1.7, { part: "fruit", where: (x, y, z, t) => t > 0.62 }), { w0: 0.08, w1: 0.62, th: 0.62 }), "line", { v: "d", o: 0.7, inside: skin });
  // 果肩上几粒小斑
  s.dots2(stipple2({ region: skin[0], tone: (p) => clamp(0.28 + 0.3 * noise2(p[0] * 0.09, p[1] * 0.09, 6)), gap: 3.2, rMin: 0.14, rMax: 0.36, th: 0.24, seed: 8 }), ["#7A2E10", "#7A2E10"], ["#F7C58A", "#F7C58A"], { oDay: 0.6, oNight: 0.35 });
  for (const q of r.region((p) => p.win, { part: "fruit" })) s.fill(q, ["#FFF4DC", alpha("#FFE2B0", 0.72)]);

  // ── 萼 ── 顺着每一片的方向排线，再挑出主脉
  const leaf = r.outline("calyx");
  s.fill(leaf, ["#8C8A4E", night("#8C8A4E", 0.42)]);
  s.clip(leaf, () => s.rgrad(null, [110, 62], 34, [[0, [alpha("#5E6A38", 0.7), alpha("#1A2010", 0.6)]], [1, [alpha("#A07A45", 0.55), alpha("#4A3418", 0.5)]]], { scale: [1, 0.56] }));
  const along = (x, y, z) => {
    const a = Math.round((Math.atan2(z, x) + 0.32) / (Math.PI / 2)) * (Math.PI / 2) - 0.32;
    return -x * Math.sin(a) + z * Math.cos(a);
  };
  s.lines2(engrave2(r.cut(along, 1.25, { part: "calyx" }), { w0: 0.14, w1: 0.8, th: 0.16, taper: 2, minLen: 1.4 }), "line", ["#D9D6A0", "#D9D6A0"], { oDay: 0.82, oNight: 0.5, inside: leaf });
  for (let k = 0; k < 4; k++) {
    const a = k * (Math.PI / 2) - 0.32, vein = [];
    for (let q = 7; q < 30; q += 0.6) vein.push([q * Math.cos(a), top(q) + 2.1 + 7.5 * Math.pow(q / 31, 3), q * Math.sin(a)]);
    for (const v of r.see(vein)) s.lines([line(v, { w: 0.75, taper: 7 })], [alpha("#E8E2B0", 0.85), alpha("#E8E2B0", 0.5)]);
  }
  s.rings2(contour2(leaf, { w: 0.4, wDark: 0.95, seed: 21 }), "line", "line", { oDay: 0.9, oNight: 0.7 });

  // ── 丁字枝 ──
  const wood = r.outline("twig");
  s.fill(wood, ["#8A6A48", night("#8A6A48")]);
  s.lines2(engrave2(r.cut((x, y, z) => y * 0.9 + z, 0.95, { part: "twig" }), { w1: 0.66, th: 0.2, taper: 1.5, minLen: 1.2 }), "line", "line", { oDay: 0.85, oNight: 0.5, inside: wood });
  s.rings2(contour2(wood, { w: 0.4, wDark: 1, seed: 22 }), "line", "line", { oDay: 0.92, oNight: 0.75 });

  s.rings2(contour2(skin, { w: 0.5, wDark: 1.35, seed: 23 }), "line", "line", { oDay: 0.92, oNight: 0.85 });
  return s;
}
