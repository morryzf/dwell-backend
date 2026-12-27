// 平面围成的东西：砖、板、盒子、晶体。给出看得见的面，每一面一个屏幕多边形、一个明暗，拿去各刻各的方向。
// 世界坐标：x 往右，y 往上，z 朝着看的人。正交投影，elev 是俯角。

import { clamp } from "./geom.mjs";
import { unit } from "./strokes.mjs";

export const LIGHT = unit([-0.55, 0.75, 0.62]);

export function projector({ cx = 0, cy = 0, elev = 32 } = {}) {
  const e = (elev * Math.PI) / 180, se = Math.sin(e), ce = Math.cos(e);
  const P = (x, y, z) => [cx + x, cy - y * ce + z * se];
  P.eye = [0, se, ce];
  P.elev = elev;
  return P;
}

/** 世界法线的明暗（0 亮，1 暗） */
export function faceTone(n, { ambient = 0.08, amp = 0.92, light = LIGHT } = {}) {
  return clamp(ambient + amp * (1 - Math.max(0, n[0] * light[0] + n[1] * light[1] + n[2] * light[2])));
}

/** 转：按 x、y、z 轴依次转几度，再平移 */
export function place({ rx = 0, ry = 0, rz = 0, at = [0, 0, 0] } = {}) {
  const [a, b, c] = [rx, ry, rz].map((d) => (d * Math.PI) / 180);
  return ([x, y, z]) => {
    [y, z] = [y * Math.cos(a) - z * Math.sin(a), y * Math.sin(a) + z * Math.cos(a)];
    [x, z] = [x * Math.cos(b) + z * Math.sin(b), -x * Math.sin(b) + z * Math.cos(b)];
    [x, y] = [x * Math.cos(c) - y * Math.sin(c), x * Math.sin(c) + y * Math.cos(c)];
    return [x + at[0], y + at[1], z + at[2]];
  };
}

/**
 * 凸的多面体：verts 是三维顶点，faces 是每一面的顶点序号（顺逆不限）。
 * 返回看得见的面，远的在前：{ i 第几面, poly 屏幕多边形, n 法线, tone 明暗, verts 三维顶点 }
 */
export function solid(verts, faces, P, tone = {}) {
  const mid = [0, 1, 2].map((k) => verts.reduce((s, v) => s + v[k], 0) / verts.length);
  const out = [];
  faces.forEach((f, i) => {
    const v = f.map((k) => verts[k]);
    const c = [0, 1, 2].map((k) => v.reduce((s, q) => s + q[k], 0) / v.length);
    const a = [0, 1, 2].map((k) => v[1][k] - v[0][k]), b = [0, 1, 2].map((k) => v[2][k] - v[0][k]);
    let n = unit([a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]);
    if (n[0] * (c[0] - mid[0]) + n[1] * (c[1] - mid[1]) + n[2] * (c[2] - mid[2]) < 0) n = n.map((q) => -q);
    const vis = n[0] * P.eye[0] + n[1] * P.eye[1] + n[2] * P.eye[2];
    if (vis > 0.001) out.push({ i, poly: v.map((q) => P(...q)), n, tone: faceTone(n, tone), verts: v, near: c[1] * P.eye[1] + c[2] * P.eye[2] });
  });
  return out.sort((p, q) => p.near - q.near);
}

/** 长方体：w 宽（x）、h 高（y）、d 深（z），底面中心在原点。面的次序：0 顶 1 底 2 前 3 后 4 左 5 右 */
export function block(w, h, d, move = (v) => v) {
  const [x, z] = [w / 2, d / 2];
  const verts = [[-x, 0, -z], [x, 0, -z], [x, 0, z], [-x, 0, z], [-x, h, -z], [x, h, -z], [x, h, z], [-x, h, z]].map(move);
  return [verts, [[4, 5, 6, 7], [0, 1, 2, 3], [3, 2, 6, 7], [1, 0, 4, 5], [0, 3, 7, 4], [2, 1, 5, 6]]];
}

/** 柱：outline 是底面在 (x, z) 上的凸多边形，往上长 h。面的次序：0 顶 1 底，之后是侧面 */
export function prism(outline, h, move = (v) => v) {
  const n = outline.length, idx = outline.map((_, i) => i);
  const verts = [...outline.map(([x, z]) => [x, 0, z]), ...outline.map(([x, z]) => [x, h, z])].map(move);
  return [verts, [idx.map((i) => i + n), idx, ...idx.map((i) => [i, (i + 1) % n, ((i + 1) % n) + n, i + n])]];
}

/** 一组屏幕点的凸包：一整块东西的外轮廓 */
export function hull(points) {
  const p = points.slice().sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  const turn = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
  const half = (pts) => {
    const h = [];
    for (const q of pts) {
      while (h.length >= 2 && turn(h[h.length - 2], h[h.length - 1], q) <= 0) h.pop();
      h.push(q);
    }
    h.pop();
    return h;
  };
  return [...half(p), ...half(p.reverse())];
}
