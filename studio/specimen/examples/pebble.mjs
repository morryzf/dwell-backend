// 石子。最小的一件，新画一样东西从这份抄起。
// 每一行后面的号，对着 assets/strokes.png 和 references/strokes.md。

import {
  Scene, alpha, bump, castShadow, contour2, egg, engrave, engrave2, glaze, night, noise2, relief,
} from "../lib/index.mjs";

export default function pebble() {
  const s = new Scene({ w: 200, h: 140, name: "pebble" });
  const r = relief({
    parts: bump(egg(58, 34, 46), (x, y, z) => 2.4 * noise2(x * 0.04, y * 0.05 + z * 0.03, 3)), // 形：一只蛋，表面推得不匀一点
    box: [-64, -38, -50, 64, 38, 50], cx: 98, cy: 66, elev: 24, skin: glaze({ size: 0.958 }),
  });
  const edge = r.outline(), col = "#8FA88C";

  castShadow(s, { cx: 100, y: r.bottom[1] - 2, rx: 64 }); // 8 影子
  s.fill(edge, [col, night(col)]); // 6 实底
  s.lines2(engrave2(r.cut((x, y, z) => y + 0.08 * z, 1.6), { w1: 1, th: 0.24, gamma: 1.2 }), "line", "line", { oDay: 0.84, oNight: 0.6, inside: edge }); // 3 顺形线
  s.lines(engrave(r.cut((x, y, z) => Math.atan2(x, z) * 44, 1.75), { w0: 0.08, w1: 0.62, th: 0.62 }), "line", { v: "d", o: 0.7, inside: edge }); // 4 交叉，只在最暗处
  for (const q of r.region((p) => p.win)) s.fill(q, ["#FBFCF2", alpha("#F2F4DC", 0.7)]); // 7 高光
  s.rings2(contour2(edge)); // 1 轮廓
  return s;
}
