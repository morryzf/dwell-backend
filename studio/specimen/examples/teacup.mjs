// 茶杯。青瓷，带把，半杯茶。
// 看这几笔：空心的东西，截面从杯底里面写起，沿内壁上去、翻过口沿、顺外壁下来（lathe）；把手是一根弯的管子（tube）；
// 釉的长条反光（glaze 的 tall）；茶面几乎不排线，只有一圈亮边和两道弯的反光。

import {
  Scene, alpha, castShadow, contour2, engrave, engrave2, glaze, lathe, line, matte, night, relief, smoothOpen, tube,
} from "../lib/index.mjs";

export default function teacup() {
  const s = new Scene({ w: 210, h: 150, ground: 128, name: "teacup" });
  const soft = (pts) => smoothOpen(pts, 1, 1.4).poly;
  const inner = soft([[0.5, 7], [14, 7.6], [25, 13], [33, 25], [37.4, 40], [39.4, 55]]), outer = soft([[42.2, 55], [40.6, 40], [36.4, 24], [29, 12], [21.4, 6], [20.6, 1.4]]);
  const cup = lathe([...inner, [40.2, 56.6], [41.6, 56.6], ...outer, [19.6, 0], [17.4, 0], [16.6, 2.4], [0, 3]]);
  const grip = tube(smoothOpen([[42.4, 45.6, 0], [51, 48.6, 0], [59, 42.6, 0], [59, 31, 0], [49.6, 21, 0], [35.6, 17.5, 0]].map(([x, y]) => [x, y]), 1, 3).poly.map(([x, y]) => [x, y, 0]), 3.3);
  const tea = lathe([[0, 43], [37.8, 43], [37.8, 41], [0, 41]]);
  const r = relief({
    parts: { cup, grip, tea }, box: [-44, -2, -44, 67, 60, 44], cx: 92, cy: 108, elev: 32, shadow: 0.5,
    skin: { cup: glaze({ amp: 0.86, ambient: 0.02, size: 0.948, tall: true, crevice: 0.2 }), grip: glaze({ amp: 0.9, size: 0.945 }), tea: matte({ ambient: 0.3, amp: 0.5, crevice: 0.5 }) },
  });
  castShadow(s, { cx: 100, y: r.bottom[1] - 3, rx: 62, ry: 11, seed: 6 });

  const GLAZE = "#A9C9B6", over = r.outline("cup"), handle = r.outline("grip"), top = r.outline("tea");
  for (const [edge, part] of [[handle, "grip"], [over, "cup"]]) {
    s.fill(edge, [GLAZE, night(GLAZE, 0.42)]);
    s.clip(edge, () => {
      s.rgrad(null, [66, 78], 62, [[0, [alpha("#E4F0E4", 0.85), alpha("#8FAE9E", 0.32)]], [1, [alpha("#E4F0E4", 0), alpha("#8FAE9E", 0)]]]);
      s.rgrad(null, [132, 122], 66, [[0, [alpha("#4F7F74", 0.6), alpha("#0B1714", 0.6)]], [1, [alpha("#4F7F74", 0), alpha("#0B1714", 0)]]]);
    });
    s.lines2(engrave2(r.cut(part === "cup" ? (x, y) => y : (x, y, z) => z + 0.02 * y, part === "cup" ? 1.6 : 1.25, { part }), { w1: 0.94, th: 0.3, gamma: 1.2 }, { th: 0.32, w1: 0.6 }), "line", ["#DDEBDD", "#DDEBDD"], { oDay: 0.8, oNight: 0.55, inside: edge });
    s.lines(engrave(r.cut((x, y, z) => Math.atan2(x, z) * 36, 1.75, { part }), { w0: 0.08, w1: 0.58, th: 0.66 }), "line", { v: "d", o: 0.66, inside: edge });
    for (const q of r.region((p) => (part === "cup" && Math.hypot(p.x, p.z) < 20 ? 0 : p.win), { part, least: 2 })) s.fill(q, ["#FBFDF6", alpha("#F0F6E4", 0.62)]);
    if (part === "grip") s.rings2(contour2(edge, { w: 0.45, wDark: 1.2, seed: 12 }), "line", "line", { oDay: 0.92, oNight: 0.8 });
  }

  // ── 茶 ── 近口的一圈亮，中间透下去的深
  s.fill(top, ["#A8662A", night("#A8662A", 0.5)]);
  s.clip(top, () => {
    s.rgrad(null, [84, 66], 40, [[0, [alpha("#6A3512", 0.7), alpha("#1C0C04", 0.7)]], [1, [alpha("#6A3512", 0), alpha("#1C0C04", 0)]]], { scale: [1, 0.55] });
    s.rgrad(null, [112, 78], 26, [[0, [alpha("#E2A650", 0.75), alpha("#B47A34", 0.5)]], [1, [alpha("#E2A650", 0), alpha("#B47A34", 0)]]], { scale: [1.2, 0.5] });
  });
  s.lines2(engrave2(r.cut((x, y, z) => z, 1.9, { part: "tea" }), { w1: 0.6, th: 0.34, taper: 8 }, { th: 0.5, w1: 0.4 }), "line", ["#F2C88A", "#F2C88A"], { oDay: 0.6, oNight: 0.4, inside: top });
  const arc = (q, a0, a1) => Array.from({ length: 30 }, (_, i) => {
    const a = ((a0 + ((a1 - a0) * i) / 29) * Math.PI) / 180;
    return [q * Math.cos(a), 43.1, -q * Math.sin(a)];
  });
  for (const [q, a0, a1, w] of [[33.6, 108, 172, 1.6], [29.6, 122, 158, 0.8]]) for (const v of r.see(arc(q, a0, a1), 2)) s.lines([line(v, { w, taper: 14 })], [alpha("#FFF2D2", 0.95), alpha("#FFE3B0", 0.7)]);
  s.rings2(contour2(top, { w: 0.4, wDark: 0.8, seed: 13 }), "line", "line", { oDay: 0.9, oNight: 0.6 });

  // ── 口沿 ── 朝外的一圈接住光，里外两道细线
  const lip = (q, y) => Array.from({ length: 121 }, (_, i) => [q * Math.cos((i / 120) * Math.PI * 2), y, q * Math.sin((i / 120) * Math.PI * 2)]);
  for (const v of r.see(lip(40.9, 56.7), 2)) s.lines([line(v, { w: 1.1, taper: 3, wEnd: 0.7 })], [alpha("#FFFFFF", 0.92), alpha("#F4FAEC", 0.75)]);
  for (const v of r.see(lip(39.5, 55.4), 2)) s.lines([line(v, { w: 0.55, taper: 6 })], "line", { o: [0.85, 0.5] });
  s.rings2(contour2(over, { w: 0.5, wDark: 1.35, seed: 14 }), "line", "line", { oDay: 0.92, oNight: 0.85 });
  return s;
}
