// 海螺。一根越转越粗的管子绕着轴盘上去，口朝着看的人。
// 看这几笔：刻线就是生长线（顺着管子一圈圈切，疏密按弧长走，顶上小的几圈不会挤成一团）；褐色的斑先取形、再压在刻线底下。

import {
  Scene, alpha, carve, castShadow, contour2, engrave, engrave2, glaze, line, night, noise2, relief, smoothstep,
} from "../lib/index.mjs";

const TAU = Math.PI * 2;
// 对数螺线：转到 t 时管子多粗、离轴多远、多高。T 是口沿的位置
const T = 0.62 * TAU, G = 0.112;
const R = (t) => 32 * Math.exp(G * (t - T)) * (1 + 0.1 * smoothstep(T - 0.7, T, t)); // 口沿外翻一点
const RHO = (t) => 0.88 * 32 * Math.exp(G * (t - T));
const Y = (t) => 60 - 2.3 * 32 * Math.exp(G * (t - T));

/** 离点 (x, y, z) 最近的那一圈：{ d 离管壁多远, t 转到哪, a 在管子截面上的角度 } */
function whorl(x, y, z, fat = 1, end = T) {
  const q = Math.hypot(x, z), th = Math.atan2(z, x), last = th + Math.floor((end + Math.PI - th) / TAU) * TAU;
  let best = { d: 1e9, t: 0, a: 0 };
  for (let t = last; t > last - 6 * TAU; t -= TAU) {
    const c = Math.min(t, end), u = q - RHO(c), v = y - Y(c);
    let d = Math.hypot(u, v) - R(c) * fat;
    if (t > end) d = Math.hypot(Math.max(d, 0), (t - end) * q); // 过了口沿：算到口沿那一圈
    if (d < best.d) best = { d, t: c, a: Math.atan2(v, u) };
  }
  return best;
}

export default function shell() {
  const s = new Scene({ w: 190, h: 168, ground: 142, name: "shell" });
  castShadow(s, { cx: 98, y: 131, rx: 62, seed: 9 });

  const solid = (x, y, z) => whorl(x, y, z).d * 0.62;
  const hollow = (x, y, z) => {
    const w = whorl(x, y, z, 0.88, T + 0.4);
    return Math.max(w.d, (T - 1.15 - w.t) * 20) * 0.62;
  };
  const body = carve(solid, hollow, 0.6);
  const turn = T + 0.55, c = Math.cos(turn), n = Math.sin(turn);
  const spin = (f) => (x, y, z) => f(x * c - z * n, y, x * n + z * c);
  const inMouth = (x, y, z) => hollow(x * c - z * n, y, x * n + z * c) < 0.9;
  const r = relief({
    parts: spin(body), box: [-70, -56, -70, 70, 62, 70], cx: 86, cy: 84, elev: 14, shadow: 0.6,
    skin: glaze({ ambient: 0.04, amp: 0.9, size: 0.965, crevice: 0.55 }),
  });
  const at = (x, y, z) => whorl(x * c - z * n, y, x * n + z * c);

  const out = r.outline();
  s.fill(out, ["#EADBC0", night("#EADBC0", 0.36)]);
  s.clip(out, () => {
    s.rgrad(null, [80, 70], 74, [[0, [alpha("#FFFDF4", 0.8), alpha("#A89878", 0.35)]], [1, [alpha("#FFFDF4", 0), alpha("#A89878", 0)]]]);
    s.rgrad(null, [150, 150], 84, [[0, [alpha("#B88A5C", 0.55), alpha("#1A120A", 0.6)]], [1, [alpha("#B88A5C", 0), alpha("#1A120A", 0)]]]);
    // 褐斑：沿着螺旋排成三带，一块一块
    const spots = r.region(({ x, y, z }) => {
      if (inMouth(x, y, z)) return 0;
      const w = at(x, y, z), len = RHO(w.t) / G;
      const row = [-0.95, -0.45, 0.05, 0.55, 1.05, 1.5].findIndex((k) => Math.abs(w.a - k) < 0.25), k = [-0.95, -0.45, 0.05, 0.55, 1.05, 1.5][row];
      if (row < 0) return 0;
      const wave = Math.sin(len / (row === 5 ? 3.4 : 2.1) + row * 1.9) + 0.7 * noise2(len * 0.12, row * 3, 4);
      return smoothstep(-0.1, 0.5, wave) * smoothstep(row === 5 ? 0.24 : 0.15, 0.06, Math.abs(w.a - k));
    }, { least: 1.6, soft: 0.35 });
    for (const q of spots) s.fill(q, [alpha("#A9683C", 0.82), alpha("#6B4226", 0.9)]);
    // 口里面：往里越来越深的粉
    for (const q of r.region(({ x, y, z }) => +inMouth(x, y, z), { soft: 0.5 })) {
      s.fill(q, ["#E9B9A0", night("#E9B9A0", 0.42)]);
      s.clip(q, () => {
        const xs = q.map((p) => p[0]), ys = q.map((p) => p[1]), mx = (Math.min(...xs) + Math.max(...xs)) / 2, my = (Math.min(...ys) + Math.max(...ys)) / 2;
        s.rgrad(null, [mx - 7, my - 4], (Math.max(...ys) - Math.min(...ys)) * 0.52, [[0, [alpha("#4A2015", 0.92), alpha("#0C0402", 0.92)]], [0.5, [alpha("#A5583E", 0.6), alpha("#2A120A", 0.7)]], [1, [alpha("#E9B9A0", 0), alpha("#4A2A1E", 0)]]], { scale: [0.82, 1], rot: 16 });
      });
    }
  });
  // 生长线：每隔一小段弧长一道，越到口沿越疏
  const growth = (x, y, z) => RHO(at(x, y, z).t) / G;
  s.lines2(engrave2(r.cut(growth, 1.62), { w1: 0.98, th: 0.2, gamma: 1.2, floor: 0 }, { th: 0.32, w1: 0.66 }), "line", "line", { oDay: 0.84, oNight: 0.6, inside: out });
  // 暗处顺着管子再交叉一组
  s.lines(engrave(r.cut((x, y, z) => { const w = at(x, y, z); return w.a * R(w.t); }, 1.7, { where: (x, y, z, t) => t > 0.6 }), { w0: 0.08, w1: 0.6, th: 0.6 }), "line", { v: "d", o: 0.7, inside: out });
  for (const q of r.region((p) => p.win, { least: 2 })) s.fill(q, [alpha("#FFFFFF", 0.92), alpha("#FFF2D4", 0.66)]);
  // 口沿：贴着边描一圈亮，里外各一道暗
  const back = (x, y, z) => [x * c + z * n, y, -x * n + z * c];
  const edge = (k) => Array.from({ length: 80 }, (_, i) => {
    const a = (i / 79) * TAU, q = RHO(T) + R(T) * k * Math.cos(a);
    return back(q * Math.cos(T), Y(T) + R(T) * k * Math.sin(a), q * Math.sin(T));
  });
  for (const v of r.see(edge(0.94), 3)) s.lines([line(v, { w: 1.5, taper: 10 })], [alpha("#FFFDF2", 0.95), alpha("#FFF2D4", 0.75)]);
  for (const v of r.see(edge(0.87), 3)) s.lines([line(v, { w: 0.8, taper: 6 })], "line", { o: [0.9, 0.5] });
  s.rings2(contour2(out, { w: 0.5, wDark: 1.35, seed: 31 }), "line", "line", { oDay: 0.92, oNight: 0.85 });
  return s;
}
