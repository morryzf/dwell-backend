// 几何底子：点、贝塞尔、过点曲线、多边形内外与裁切、变宽笔画的外轮廓、化简、带种子的随机数与噪声。
// 点一律写成 [x, y]，y 朝下，跟 SVG 一致。

export const add = (a, b) => [a[0] + b[0], a[1] + b[1]];
export const sub = (a, b) => [a[0] - b[0], a[1] - b[1]];
export const mul = (a, k) => [a[0] * k, a[1] * k];
export const dot = (a, b) => a[0] * b[0] + a[1] * b[1];
export const len = (a) => Math.hypot(a[0], a[1]);
export const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
export const norm = (a) => {
  const l = Math.hypot(a[0], a[1]) || 1;
  return [a[0] / l, a[1] / l];
};
export const perp = (a) => [-a[1], a[0]];
export const lerp = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
export const mix = (a, b, t) => a + (b - a) * t;
export const clamp = (x, lo = 0, hi = 1) => Math.max(lo, Math.min(hi, x));
export const smoothstep = (e0, e1, x) => {
  const t = clamp((x - e0) / (e1 - e0));
  return t * t * (3 - 2 * t);
};
export const deg = (d) => (d * Math.PI) / 180;

export function rot(p, ang, c = [0, 0]) {
  const s = Math.sin(ang), k = Math.cos(ang);
  const x = p[0] - c[0], y = p[1] - c[1];
  return [c[0] + x * k - y * s, c[1] + x * s + y * k];
}

/** 带种子的随机数（mulberry32，Tommy Ettinger，CC0）：同一个种子永远同一串数，重跑画稿不变 */
export function rng(seed) {
  let a = (seed >>> 0) || 1;
  const next = () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  next.range = (lo, hi) => lo + (hi - lo) * next();
  next.pick = (arr) => arr[Math.floor(next() * arr.length)];
  next.gauss = () => {
    const u = Math.max(1e-9, next()), v = next();
    return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v);
  };
  return next;
}

function hash2(ix, iy, seed) {
  let h = (ix * 374761393 + iy * 668265263 + seed * 1442695041) | 0;
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  h ^= h >>> 16;
  return (h >>> 0) / 4294967296;
}

/** 平滑值噪声，输出 [-1, 1] */
export function noise2(x, y, seed = 1) {
  const ix = Math.floor(x), iy = Math.floor(y);
  const fx = x - ix, fy = y - iy;
  const u = fx * fx * (3 - 2 * fx), v = fy * fy * (3 - 2 * fy);
  const a = hash2(ix, iy, seed), b = hash2(ix + 1, iy, seed);
  const c = hash2(ix, iy + 1, seed), d = hash2(ix + 1, iy + 1, seed);
  return (mix(mix(a, b, u), mix(c, d, u), v)) * 2 - 1;
}

export function noise1(x, seed = 1) {
  return noise2(x, 0.5, seed);
}

// ── 贝塞尔 ───────────────────────────────────────────────────────────────

export function cubicAt(p0, p1, p2, p3, t) {
  const u = 1 - t;
  const a = u * u * u, b = 3 * u * u * t, c = 3 * u * t * t, d = t * t * t;
  return [a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]];
}

export function flattenCubic(p0, p1, p2, p3, step = 1) {
  const est = dist(p0, p1) + dist(p1, p2) + dist(p2, p3);
  const n = Math.max(2, Math.ceil(est / step));
  const out = [];
  for (let i = 0; i <= n; i++) out.push(cubicAt(p0, p1, p2, p3, i / n));
  return out;
}

/** Catmull-Rom 过点曲线 → 三次贝塞尔段 [p0, c1, c2, p3]。tension 1 = 标准，越小越紧 */
export function crSegments(pts, closed = true, tension = 1) {
  const n = pts.length;
  const segs = [];
  const get = (i) => {
    if (closed) return pts[(i + n) % n];
    return pts[Math.max(0, Math.min(n - 1, i))];
  };
  const last = closed ? n : n - 1;
  for (let i = 0; i < last; i++) {
    const p0 = get(i - 1), p1 = get(i), p2 = get(i + 1), p3 = get(i + 2);
    const k = tension / 6;
    const c1 = [p1[0] + (p2[0] - p0[0]) * k, p1[1] + (p2[1] - p0[1]) * k];
    const c2 = [p2[0] - (p3[0] - p1[0]) * k, p2[1] - (p3[1] - p1[1]) * k];
    segs.push([p1, c1, c2, p2]);
  }
  return segs;
}

export function segsFlatten(segs, step = 1) {
  const out = [];
  segs.forEach((s, i) => {
    const pts = flattenCubic(s[0], s[1], s[2], s[3], step);
    if (i > 0) pts.shift();
    out.push(...pts);
  });
  return out;
}

// ── 数字与路径串 ───────────────────────────────────────────────────────────

export function f1(n) {
  const r = Math.round(n * 10) / 10;
  return (Object.is(r, -0) ? 0 : r).toString();
}
export function f2(n) {
  const r = Math.round(n * 100) / 100;
  return (Object.is(r, -0) ? 0 : r).toString();
}

export function segsD(segs, closed = true) {
  if (!segs.length) return "";
  let d = `M${f1(segs[0][0][0])} ${f1(segs[0][0][1])}`;
  for (const s of segs) d += `C${f1(s[1][0])} ${f1(s[1][1])} ${f1(s[2][0])} ${f1(s[2][1])} ${f1(s[3][0])} ${f1(s[3][1])}`;
  return closed ? d + "Z" : d;
}

export function polyD(points, closed = true) {
  if (!points.length) return "";
  let d = `M${f1(points[0][0])} ${f1(points[0][1])}L`;
  d += points.slice(1).map((p) => `${f1(p[0])} ${f1(p[1])}`).join(" ");
  return closed ? d + "Z" : d;
}

/** 平滑闭合形 → { d, poly }：d 是曲线串，poly 是展平的多边形（算内外、排线用） */
export function smoothShape(pts, tension = 1, step = 0.8) {
  const segs = crSegments(pts, true, tension);
  return { d: segsD(segs, true), poly: segsFlatten(segs, step), segs };
}

export function smoothOpen(pts, tension = 1, step = 0.8) {
  const segs = crSegments(pts, false, tension);
  return { d: segsD(segs, false), poly: segsFlatten(segs, step), segs };
}

// ── 多边形 ────────────────────────────────────────────────────────────────

/** rings: 一个环 [[x,y]...] 或多个环 [[[x,y]...], ...]（奇偶规则，环可以当洞） */
export function asRings(poly) {
  poly = poly.poly ?? poly; // smoothShape 的结果也能直接给
  if (!poly.length) return [];
  return Array.isArray(poly[0][0]) ? poly : [poly];
}

export function bounds(poly) {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const ring of asRings(poly)) for (const [x, y] of ring) {
    if (x < x0) x0 = x;
    if (y < y0) y0 = y;
    if (x > x1) x1 = x;
    if (y > y1) y1 = y;
  }
  return { x0, y0, x1, y1, w: x1 - x0, h: y1 - y0, cx: (x0 + x1) / 2, cy: (y0 + y1) / 2 };
}

export function inside(pt, poly) {
  let c = false;
  const [x, y] = pt;
  for (const ring of asRings(poly)) {
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      const [xi, yi] = ring[i], [xj, yj] = ring[j];
      if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) c = !c;
    }
  }
  return c;
}

function segDist(p, a, b) {
  const ab = sub(b, a), ap = sub(p, a);
  const t = clamp(dot(ap, ab) / (dot(ab, ab) || 1));
  return dist(p, add(a, mul(ab, t)));
}

/** 到边的最近距离（不分内外） */
export function edgeDist(pt, poly) {
  let m = Infinity;
  for (const ring of asRings(poly)) {
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      const d = segDist(pt, ring[j], ring[i]);
      if (d < m) m = d;
    }
  }
  return m;
}

export function centroid(ring) {
  let x = 0, y = 0;
  for (const p of ring) {
    x += p[0];
    y += p[1];
  }
  return [x / ring.length, y / ring.length];
}

/** 按弧长等距重采样 */
export function resample(pts, step) {
  if (pts.length < 2) return pts.slice();
  const out = [pts[0]];
  let carry = 0;
  for (let i = 1; i < pts.length; i++) {
    const a = pts[i - 1], b = pts[i];
    const L = dist(a, b);
    let t = step - carry;
    while (t <= L) {
      out.push(lerp(a, b, t / L));
      t += step;
    }
    carry = L - (t - step);
  }
  const last = pts[pts.length - 1];
  if (dist(out[out.length - 1], last) > step * 0.25) out.push(last);
  return out;
}

/** 折线按区域裁成在里面的几段（端点用二分逼到边上） */
export function clipPolyline(pts, poly, test = null) {
  const isIn = test || ((p) => inside(p, poly));
  const runs = [];
  let cur = null;
  let prevIn = false, prev = null;
  for (let i = 0; i < pts.length; i++) {
    const p = pts[i];
    const pin = isIn(p);
    if (i === 0) {
      if (pin) cur = [p];
    } else if (pin !== prevIn) {
      let a = prev, b = p;
      for (let k = 0; k < 8; k++) {
        const m = lerp(a, b, 0.5);
        if (isIn(m) === prevIn) a = m;
        else b = m;
      }
      const edge = lerp(a, b, 0.5);
      if (pin) cur = [edge, p];
      else {
        cur.push(edge);
        runs.push(cur);
        cur = null;
      }
    } else if (pin) cur.push(p);
    prevIn = pin;
    prev = p;
  }
  if (cur && cur.length > 1) runs.push(cur);
  return runs;
}

/** Ramer–Douglas–Peucker（带宽度的点一起化简：idx 里留下的索引） */
export function rdpIdx(pts, eps) {
  const keep = new Uint8Array(pts.length);
  keep[0] = 1;
  keep[pts.length - 1] = 1;
  const stack = [[0, pts.length - 1]];
  while (stack.length) {
    const [s, e] = stack.pop();
    let md = -1, mi = -1;
    for (let i = s + 1; i < e; i++) {
      const d = segDist(pts[i], pts[s], pts[e]);
      if (d > md) {
        md = d;
        mi = i;
      }
    }
    if (md > eps && mi > 0) {
      keep[mi] = 1;
      stack.push([s, mi], [mi, e]);
    }
  }
  const idx = [];
  for (let i = 0; i < pts.length; i++) if (keep[i]) idx.push(i);
  return idx;
}

/** 变宽笔画的外轮廓：左边一路过去、右边一路回来 */
export function outline(pts, widths) {
  const n = pts.length;
  if (n < 2) return null;
  const L = [], R = [];
  for (let i = 0; i < n; i++) {
    const a = pts[Math.max(0, i - 1)], b = pts[Math.min(n - 1, i + 1)];
    const t = norm(sub(b, a));
    const nrm = perp(t);
    const h = widths[i] / 2;
    L.push(add(pts[i], mul(nrm, h)));
    R.push(sub(pts[i], mul(nrm, h)));
  }
  return L.concat(R.reverse());
}

export function ellipsePts(cx, cy, rx, ry, n = 48, a0 = 0, a1 = Math.PI * 2, rotA = 0) {
  const out = [];
  const closed = Math.abs(a1 - a0 - Math.PI * 2) < 1e-6;
  const m = closed ? n : n + 1;
  for (let i = 0; i < m; i++) {
    const t = a0 + ((a1 - a0) * i) / n;
    const p = [cx + rx * Math.cos(t), cy + ry * Math.sin(t)];
    out.push(rotA ? rot(p, rotA, [cx, cy]) : p);
  }
  return out;
}

/** 有机的闭合形：椭圆上加两层噪声的起伏 */
export function blobPts(cx, cy, rx, ry, { n = 28, rough = 0.12, seed = 1, rotA = 0, squash = null } = {}) {
  const out = [];
  for (let i = 0; i < n; i++) {
    const t = (i / n) * Math.PI * 2;
    const k = 1 + rough * (0.7 * noise1(i * 0.55, seed) + 0.3 * noise1(i * 1.7, seed + 9));
    let x = Math.cos(t) * rx * k, y = Math.sin(t) * ry * k;
    if (squash) y = squash(x, y, t);
    const p = rotA ? rot([x, y], rotA) : [x, y];
    out.push([cx + p[0], cy + p[1]]);
  }
  return out;
}
