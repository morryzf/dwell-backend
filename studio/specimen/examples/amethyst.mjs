// 紫水晶。一簇六棱的尖，长在一块糙石头上。
// 看这几笔：每个面一个方向、一个深浅，面和面就分开了；柱面上横着的生长纹；尖上颜色深、根上淡；石头用点刻。

import {
  Scene, alpha, blobPts, castShadow, centroid, clamp, contour2, domeTone, hatch, hatch2, hull, line, mix, noise2,
  place, projector, rng, smoothShape, solid, stipple2, toneNoise,
} from "../lib/index.mjs";

const blend = (a, b, t) => "#" + [1, 3, 5].map((i) => Math.round(mix(parseInt(a.slice(i, i + 2), 16), parseInt(b.slice(i, i + 2), 16), t)).toString(16).padStart(2, "0")).join("");

export default function amethyst() {
  const s = new Scene({ w: 220, h: 200, ground: 172, name: "amethyst" });
  const P = projector({ cx: 110, cy: 146, elev: 24 }), rnd = rng(7);
  castShadow(s, { cx: 112, y: 170, rx: 84, seed: 12 });

  // ── 底下那块石头 ──
  const rock = smoothShape(blobPts(110, 150, 74, 23, { n: 30, rough: 0.16, seed: 3 }), 0.8, 0.8).poly;
  s.fill(rock, ["#8E8478", "#3A342D"]);
  const rt = toneNoise(domeTone(rock, { depth: 20, height: 0.8, ambient: 0.16 }), 0.24, 0.12, 5);
  s.lines2(hatch2({ region: rock, angle: -8, gap: 1.6, tone: rt, w0: 0.12, w1: 0.95, th: 0.34, seed: 13, minLen: 1.6, warp: (p) => [p[0], p[1] + 2 * noise2(p[0] * 0.07, 2, 8)] }), "line", "line", { oDay: 0.75, oNight: 0.45 });
  s.dots2(stipple2({ region: rock, tone: rt, gap: 1.5, rMin: 0.16, rMax: 0.5, seed: 14 }), "line", "line", { oDay: 0.85, oNight: 0.5 });
  s.rings2(contour2(rock, { w: 0.5, wDark: 1.4, seed: 15 }), "line", "line", { oDay: 0.9, oNight: 0.7 });

  // ── 晶体 ── [根的位置 x、z，往两边歪、往前后歪（度），粗，长，自转]
  const crystals = [
    [-6, -14, 2, -7, 15, 92, 8], [20, -12, 15, -6, 12, 70, 26], [-32, -10, -17, -4, 12.5, 66, 40], [46, -4, 31, 2, 9, 46, 12], [-54, -2, -36, 3, 8.4, 40, 20],
    [8, 6, 7, 9, 11, 56, 48], [-20, 8, -11, 11, 9.4, 42, 16], [32, 10, 21, 13, 8.6, 34, 34], [-42, 10, -26, 14, 7.2, 27, 52], [-4, 17, -2, 20, 7.4, 25, 10], [18, 19, 13, 23, 6, 19, 30],
  ];
  for (const [x, z, lean, fore, rad, len, spin] of crystals) {
    // 六棱柱加六面的尖：棱不等宽，尖偏一点，才像长出来的
    const ring = Array.from({ length: 6 }, (_, i) => {
      const a = ((i * 60 + spin + (rnd() - 0.5) * 16) * Math.PI) / 180, q = rad * (0.9 + 0.2 * rnd());
      return [q * Math.cos(a), q * Math.sin(a)];
    });
    const up = place({ rx: fore, rz: -lean, at: [x, -6, z] }), cut = ring.map(() => len + (rnd() - 0.5) * rad * 0.7);
    const tip = [(rnd() - 0.5) * rad * 0.5, len + rad * 1.25, (rnd() - 0.5) * rad * 0.5];
    const verts = [...ring.map(([a, b]) => up([a * 0.94, 0, b * 0.94])), ...ring.map(([a, b], i) => up([a, cut[i], b])), up(tip)];
    const faces = [...ring.map((_, i) => [i, (i + 1) % 6, 6 + ((i + 1) % 6), 6 + i]), ...ring.map((_, i) => [6 + i, 6 + ((i + 1) % 6), 12])];
    const seen = solid(verts, faces, P, { ambient: 0.02, amp: 1 });
    const root = P(...up([0, 0, 0])), head = P(...up([0, len, 0])), axis = (Math.atan2(head[1] - root[1], head[0] - root[0]) * 180) / Math.PI;
    for (const f of seen) {
      const isTip = f.i >= 6, t = clamp(f.tone);
      s.fill(f.poly, [blend("#D9C8F0", "#5A3796", t * 0.92), blend("#7C63B0", "#1D1036", t)]);
      // 尖上深、根上透
      s.lgrad(f.poly, head, root, [[0, [alpha("#4A2590", isTip ? 0.34 : 0.4), alpha("#2A1458", 0.5)]], [0.62, [alpha("#8E6CC8", 0.06), alpha("#4A3480", 0.1)]], [1, [alpha("#F1EAFA", 0.72), alpha("#A896CC", 0.35)]]]);
      const seed = 100 + f.i + Math.round(len);
      // 柱面横着刻（生长纹），尖面顺着斜边刻，两种方向一碰，棱就出来了
      const angle = isTip ? axis + (f.i % 2 ? 24 : -28) : axis + 90 + (f.n[0] > 0 ? 7 : -7);
      s.lines2(hatch2({ region: f.poly, angle, gap: isTip ? 1.25 : 1.5, tone: (p) => clamp(t * 0.96 + 0.1 + 0.16 * noise2(p[0] * 0.1, p[1] * 0.1, seed)), w0: 0.1, w1: 0.86, th: 0.2, taper: 2.2, minLen: 1.4, seed, wobble: 0.12 }, { th: 0.36, w1: 0.5 }), ["#24123F", "#24123F"], ["#E2D3FA", "#E2D3FA"], { oDay: 0.82, oNight: 0.5 });
      if (t > 0.62) s.lines(hatch({ region: f.poly, angle: axis + 4, gap: 1.7, tone: () => t, w0: 0.08, w1: 0.55, th: 0.5, taper: 3, seed: seed + 9 }), ["#24123F", "#24123F"], { v: "d", o: 0.7 });
      // 里头的裂隙：几丝白
      if (!isTip && t < 0.75 && rad > 8) {
        const c = centroid(f.poly), wisps = [];
        for (let k = 0; k < 3; k++) {
          const p = [c[0] + (rnd() - 0.5) * rad * 0.7, c[1] + (rnd() - 0.2) * len * 0.4], a = ((axis + 30 + rnd() * 40) * Math.PI) / 180, L = 3 + rnd() * 5;
          wisps.push(line([p, [p[0] + Math.cos(a) * L * 0.5 + 0.5, p[1] + Math.sin(a) * L * 0.5], [p[0] + Math.cos(a) * L, p[1] + Math.sin(a) * L]], { w: 0.55, taper: 2 }));
        }
        s.clip(f.poly, () => s.lines(wisps, [alpha("#FFFFFF", 0.75), alpha("#E9DEFA", 0.45)]));
      }
    }
    // 棱：朝光的亮，背光的暗
    const edges = new Map();
    for (const f of seen) f.verts.forEach((v, i) => {
      const w = f.verts[(i + 1) % f.verts.length], k = [v, w].map((q) => q.map((n) => n.toFixed(2)).join()).sort().join("|");
      edges.set(k, [...(edges.get(k) ?? []), { v, w, t: f.tone }]);
    });
    for (const e of edges.values()) {
      if (e.length < 2) continue;
      const a = P(...e[0].v), b = P(...e[0].w), lit = Math.min(e[0].t, e[1].t) < 0.5, mid = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
      s.lines([line([a, mid, b], { w: lit ? 0.85 : 0.55, taper: 2, wEnd: 0.3 })], lit ? [alpha("#FFFFFF", 0.92), alpha("#EDE2FF", 0.75)] : [alpha("#24123F", 0.8), alpha("#CDB9EE", 0.4)]);
    }
    s.rings2(contour2(hull(seen.flatMap((f) => f.poly)), { w: 0.5, wDark: 1.2, seed: 60 + len }), ["#20102F", "#20102F"], ["#E6DAF8", "#E6DAF8"], { oDay: 0.92, oNight: 0.8 });
  }
  // 根上散着的几粒碎晶
  for (let i = 0; i < 16; i++) {
    const a = (i / 16) * Math.PI * 2, c = [110 + Math.cos(a) * (50 + rnd() * 16), 156 + Math.sin(a) * (6 + rnd() * 7)], q = 1.6 + rnd() * 2.2;
    if (c[1] < 152) continue;
    const chip = [[c[0] - q, c[1] + q * 0.4], [c[0] - q * 0.4, c[1] - q], [c[0] + q * 0.7, c[1] - q * 0.7], [c[0] + q, c[1] + q * 0.5]];
    s.fill(chip, [blend("#D9C8F0", "#7A58B8", rnd()), blend("#6A529C", "#2A1A4A", rnd())]);
    s.rings2(contour2(chip, { w: 0.3, wDark: 0.7, seed: i }), "line", "line", { oDay: 0.85, oNight: 0.6 });
  }
  return s;
}
