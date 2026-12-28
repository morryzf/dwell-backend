// 铜手铃。车出来的黄铜罩子，车出来的木柄。
// 看这几笔：金属的亮和暗挨在一起（窗光、暗带、右边一道窄光），刻痕一道暗贴着一道亮；木柄的纹竖着走，断不得，用 floor 托住。

import {
  Scene, alpha, castShadow, contour2, engrave, engrave2, glaze, lathe, line, metal, night, relief, smoothOpen,
} from "../lib/index.mjs";

/** 几个点过一遍顺滑的曲线，当车刀走的轮廓 */
const profile = (pts) => smoothOpen(pts, 1, 1.2).poly;

export default function handbell() {
  const s = new Scene({ w: 180, h: 220, ground: 192, name: "handbell" });
  castShadow(s, { cx: 92, y: 190, rx: 62, seed: 3 });

  const cup = [...profile([[5, 80], [14, 79], [22, 75], [26.5, 66], [28.5, 52], [31, 36], [35.5, 22], [42, 12], [48, 5], [49.6, 1.4]]), [49, -1], [46, -2]];
  const grip = profile([[0.6, 158], [5, 157], [8.4, 151], [8.6, 143], [6.2, 134], [5.4, 124], [7.2, 112], [9.4, 104], [8, 97], [5.4, 93]]);
  const collar = profile([[5.6, 94], [8.6, 93], [8.6, 89.5], [6, 88], [6.4, 86], [10, 84.5], [10.6, 81], [9, 79]]);
  const r = relief({
    parts: { cup: lathe(cup), collar: lathe(collar), grip: lathe(grip) }, box: [-51, -4, -51, 51, 160, 51], cx: 90, cy: 184, elev: 12, shadow: 0.35,
    skin: { cup: metal({ tall: true }), collar: metal({ band: 0.4, tall: true }), grip: glaze({ ambient: 0.14, amp: 0.86, size: 0.9 }) },
  });

  // ── 木柄 ──
  const wood = r.outline("grip");
  s.fill(wood, ["#7C4A2E", night("#7C4A2E", 0.5)]);
  s.clip(wood, () => s.lgrad(wood, [80, 0], [101, 0], [[0, [alpha("#B9764A", 0.7), alpha("#8A5A3A", 0.45)]], [0.45, [alpha("#B9764A", 0), alpha("#8A5A3A", 0)]], [1, [alpha("#3A1C10", 0.7), alpha("#120804", 0.7)]]]));
  s.lines2(engrave2(r.cut((x, y, z) => Math.atan2(x, z) * 8.6 + 0.5 * Math.sin(y * 0.11 + x) + 0.02 * y, 1.02, { part: "grip" }), { w0: 0.16, w1: 0.74, th: 0.1, floor: 0.14, taper: 5 }, { floor: 0, w1: 0.5 }), "line", ["#E6B88E", "#E6B88E"], { oDay: 0.84, oNight: 0.55, inside: wood });
  for (const q of r.region((p) => p.win, { part: "grip" })) s.fill(q, [alpha("#FFEBD2", 0.86), alpha("#FFDFB4", 0.55)]);
  s.rings2(contour2(wood, { w: 0.45, wDark: 1.2, seed: 41 }), "line", "line", { oDay: 0.92, oNight: 0.8 });

  // ── 黄铜 ──
  for (const part of ["collar", "cup"]) {
    const o = r.outline(part);
    s.fill(o, ["#CDA64B", night("#CDA64B", 0.44)]);
    s.clip(o, () => {
      s.lgrad(o, [42, 0], [138, 0], [[0, [alpha("#8E6620", 0.4), alpha("#3A2A0C", 0.5)]], [0.26, [alpha("#F6DE98", 0.72), alpha("#B98E3E", 0.5)]], [0.52, [alpha("#CDA64B", 0), alpha("#5A4820", 0)]], [1, [alpha("#7A4E18", 0.66), alpha("#1C1204", 0.72)]]]);
    });
    s.lines2(engrave2(r.cut((x, y) => y, 1.5, { part }), { w1: 1, th: 0.2, gamma: 1.2 }, { w1: 0.8, th: 0.28 }), "line", ["#F6DC98", "#F6DC98"], { oDay: 0.86, oNight: 0.7, inside: o });
    s.lines(engrave(r.cut((x, y, z) => Math.atan2(x, z) * 34, 1.7, { part, where: (x, y, z, t) => t > 0.66 }), { w0: 0.08, w1: 0.6, th: 0.66 }), "line", { v: "d", o: 0.7, inside: o });
    for (const q of r.region((p) => (part === "cup" && p.y < 17 ? 0 : p.win), { part, least: 2 })) s.fill(q, ["#FFF7DE", alpha("#FFEBB8", 0.72)]);
  }
  // 车刀留下的几道槽：一道暗，底下贴一道亮
  const ring = (rad, y) => Array.from({ length: 91 }, (_, i) => [rad * Math.sin((i / 90 - 0.5) * Math.PI), y, rad * Math.cos((i / 90 - 0.5) * Math.PI)]);
  for (const [rad, y] of [[27.6, 60], [28, 57], [40.4, 15], [43.4, 11.4]])
    for (const v of r.see(ring(rad, y), 3)) {
      s.lines([line(v, { w: 0.95, taper: 8 })], "line", { o: [0.9, 0.95], v: "d" });
      s.lines([line(v, { w: 0.8, taper: 8 })], ["#1C1204", "#1C1204"], { v: "n", o: 0.9 });
      s.lines([line(v.map(([x, y]) => [x - 0.15, y + 0.95]), { w: 0.6, taper: 14 })], [alpha("#FFF4CF", 0.9), alpha("#FFE9B0", 0.75)]);
    }
  for (const [i, part] of ["collar", "cup"].entries()) s.rings2(contour2(r.outline(part), { w: 0.5, wDark: 1.35, seed: 42 + i }), "line", "line", { oDay: 0.92, oNight: 0.85 });
  return s;
}
