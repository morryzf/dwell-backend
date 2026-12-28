// 兔子的背影。
// 看这几笔：活物先挑一个好认、又不用画脸的姿势；体块从大到小（身子、两边的后腿、头、耳朵、尾巴）；
// 毛是一撮撮的短线，顺着长的方向倒（fur），边上让毛自己出去，不描一圈硬轮廓。

import {
  Scene, alpha, castShadow, egg, engrave2, matte, melt, move, night, noise2, relief, smoothstep, turn,
} from "../lib/index.mjs";

export default function rabbit() {
  const s = new Scene({ w: 170, h: 190, ground: 166, name: "rabbit" });

  // ── 形 ── z 朝着看的人，所以尾巴在 +z，脸在看不见的那一边
  const trunk = melt(12, move(egg(27, 33, 27), 0, 34, 2), move(egg(19, 21, 21), 0, 58, -6));
  const legs = melt(6, move(egg(15, 19, 21), -20, 18, 6), move(egg(15, 19, 21), 20, 18, 6));
  const ear = (k) => move(turn(turn(egg(6.2, 25, 3.6), "z", k > 0 ? -13 : 9), "x", -8), k * 9.5, k > 0 ? 107 : 110, -9);
  const [left, right] = [ear(-1), ear(1)];
  const r = relief({
    parts: { body: melt(7, trunk, legs), head: melt(5, move(egg(15.5, 14.5, 16.5), 0, 78, -9), move(egg(9, 9, 8), 0, 66, -4)), ears: (x, y, z) => Math.min(left(x, y, z), right(x, y, z)), tail: move(egg(9.4, 9, 8), 1, 14.5, 31) },
    box: [-42, -3, -34, 42, 138, 44], cx: 85, cy: 150, elev: 14, shadow: 0.5, skin: matte({ ambient: 0.04, amp: 0.94, crevice: 0.55 }),
  });
  castShadow(s, { cx: 90, y: r.bottom[1] - 3, rx: 58, ry: 10, seed: 8 });

  // 毛往哪边长：耳朵往上，头从前往后，身上往下，腿上斜着往后，尾巴四面炸开
  const grow = (x, y, z, part) => {
    if (part === "ears") return [0.05 * x, 1, 0];
    if (part === "tail") return [x - 1, y - 12, 0.4];
    if (part === "head") return [0.3 * x, -0.9, 0.5];
    return [0.03 * x + (Math.abs(x) > 16 ? 0.4 * Math.sign(x) * smoothstep(38, 10, y) : 0), -1, 0.25];
  };
  const COAT = { body: "#A98D6C", head: "#AE9272", ears: "#9C7F61", tail: "#F4ECDD" };
  for (const part of ["ears", "body", "head", "tail"]) {
    const o = r.outline(part);
    s.fill(o, [COAT[part], night(COAT[part], part === "tail" ? 0.62 : 0.48)]);
    if (part !== "tail")
      s.clip(o, () => {
        s.rgrad(null, [60, 70], 66, [[0, [alpha("#DCC6A4", 0.7), alpha("#A08058", 0.34)]], [1, [alpha("#DCC6A4", 0), alpha("#A08058", 0)]]], { scale: [0.7, 1.2] });
        s.rgrad(null, [118, 138], 66, [[0, [alpha("#5C452F", 0.6), alpha("#0E0905", 0.6)]], [1, [alpha("#5C452F", 0), alpha("#0E0905", 0)]]], { scale: [0.7, 1] });
      });
    const fine = part === "body" ? { gap: 2.2, len: [6, 11] } : part === "tail" ? { gap: 1.7, len: [4, 7] } : { gap: 1.8, len: [4, 7.5] };
    s.lines2(engrave2(r.fur(grow, { part, seed: 5, ...fine }), { w0: 0.15, w1: part === "tail" ? 0.62 : 0.9, th: part === "tail" ? 0.24 : 0.1, floor: part === "tail" ? 0 : 0.13, taper: 4.5, minLen: 1.6 }, { floor: 0, th: 0.4, w1: 0.6 }), "line", ["#F0DEBE", "#F0DEBE"], { oDay: part === "tail" ? 0.66 : 0.84, oNight: 0.6 });
    // 毛色不匀：几片地方再长一层深色的毛
    if (part !== "tail") {
      const patch = r.fur(grow, { part, seed: 11, ...fine, gap: fine.gap * 0.9, where: (x, y, z) => noise2(x * 0.07 + 2, y * 0.045, 12) + 0.14 * noise2(z * 0.2, y * 0.2, 3) > 0.3 });
      s.lines2(engrave2(patch, { w0: 0.2, w1: 0.8, th: 0, floor: 0.34, taper: 4.5, minLen: 1.6 }, { floor: 0.2, th: 0.2, w1: 0.5 }), ["#5E4630", "#5E4630"], ["#3A2A1C", "#3A2A1C"], { oDay: 0.62, oNight: 0.7 });
    }
    // 边上让毛自己出去，软软的一圈，代替硬轮廓
    s.lines(r.rim(grow, { part, seed: 9, len: part === "tail" ? [1, 3] : [1.4, 4.4] }), part === "tail" ? ["#8C7A62", "#EFE2C8"] : ["#3A2A1C", "#D9C29C"], { o: [0.9, 0.7] });
  }
  return s;
}
