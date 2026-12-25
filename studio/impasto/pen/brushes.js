// 笔盒: canvas 画里用的笔和收尾。拼在 draw(ctx, W, H, rng) 那段程序前头一起跑 (页面里没有 import), 所以这里也没有 export。
//
//   function draw(ctx, W, H, rng) {
//     const b = brushes(ctx, W, H, rng);
//     b.ground("#2a1f2c"); b.oil([[200, 300], [420, 280], [640, 330]], 40, "#c98295"); b.impasto(); b.sign(W - 260, H - 90);
//   }
//
// 画布底下另有两层看不见的: 高低 (颜料多厚) 和金 (哪儿贴了箔)。笔下去时一起记, 收尾的时候照它们打光。
// 颜色收 "#rrggbb" 或 [r, g, b]; 点收 [x, y]; box 收 { x, y, w, h }, 不给就是整张。随机一律用 rng, 同一个种子画出来一样。
// 每样长什么样: node tools/pen/paint.mjs tools/pen/brushes-sheet.js <out.png> 1500 2000
function brushes(ctx, W, H, rng) {
  // ── 手边的小东西 ──
  const TAU = Math.PI * 2;
  const clamp = (x, a = 0, b = 1) => (x < a ? a : x > b ? b : x);
  const R = (a, b) => a + (b - a) * rng();
  const pick = (a) => a[(rng() * a.length) | 0];
  const hex = (s) => [1, 3, 5].map((i) => parseInt(s.slice(i, i + 2), 16));
  const col = (c) => (typeof c === "string" ? hex(c) : c);
  const byte = (v) => clamp(v, 0, 255) | 0;
  const rgb = (c, a = 1) => { const q = col(c); return `rgba(${byte(q[0])},${byte(q[1])},${byte(q[2])},${a})`; };
  const grey = (v) => { const g = byte(v); return `rgb(${g},${g},${g})`; };
  const mix = (a, b, t) => { const p = col(a), q = col(b); return p.map((v, i) => v + (q[i] - v) * t); };
  const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
  /** 正态分布的随机数, 均值 0、标准差 1。 */
  const gauss = () => { let u = 0; for (let i = 0; i < 6; i++) u += rng(); return (u - 3) / 0.7071; };
  const lattice = Float32Array.from({ length: 65536 }, () => rng());
  /** 一格一格的噪声, 0 到 1。 */
  const noise = (x, y) => {
    const i = Math.floor(x), j = Math.floor(y), a = x - i, b = y - j, u = a * a * (3 - 2 * a), v = b * b * (3 - 2 * b);
    const g = (p, q) => lattice[((p & 255) << 8) | (q & 255)];
    return (g(i, j) * (1 - u) + g(i + 1, j) * u) * (1 - v) + (g(i, j + 1) * (1 - u) + g(i + 1, j + 1) * u) * v;
  };
  const fbm = (x, y, o = 4) => { let s = 0, a = 0.5, n = 0; for (let k = 0; k < o; k++) { s += a * noise(x, y); n += a; a *= 0.5; x = x * 2.03 + 11.3; y = y * 2.03 + 5.7; } return s / n; };
  const area = (box) => {
    const x = clamp(Math.round(box?.x ?? 0), 0, W), y = clamp(Math.round(box?.y ?? 0), 0, H);
    return { x, y, w: clamp(Math.round(box?.w ?? W), 0, W - x), h: clamp(Math.round(box?.h ?? H), 0, H - y) };
  };

  /** 穿过这几个点的一条顺的线。closed 收口, m 是两点之间分几段。 */
  const curve = (P, { closed = false, m = 14 } = {}) => {
    const out = [], n = P.length, last = closed ? n : n - 1, at = (k) => P[closed ? (k + n) % n : clamp(k, 0, n - 1)];
    for (let i = 0; i < last; i++) {
      const a = at(i - 1), b = at(i), c = at(i + 1), d = at(i + 2);
      for (let j = 0; j < m; j++) {
        const t = j / m, t2 = t * t, t3 = t2 * t, f = (p, q, r, s) => 0.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - s) * t2 + (3 * q - p - 3 * r + s) * t3);
        out.push([f(a[0], b[0], c[0], d[0]), f(a[1], b[1], c[1], d[1])]);
      }
    }
    if (!closed) out.push(P[n - 1]);
    return out;
  };
  const path = (P, closed = true) => { const p = new Path2D(); P.forEach((q, i) => (i ? p.lineTo(q[0], q[1]) : p.moveTo(q[0], q[1]))); if (closed) p.closePath(); return p; };

  // ── 底下那两层 ──
  const layer = (fill) => { const x = new OffscreenCanvas(W, H).getContext("2d", { willReadFrequently: true }); x.fillStyle = fill; x.fillRect(0, 0, W, H); return x; };
  const hx = layer(grey(90)); // 高低
  const gx = layer("#000"); // 金: 白的地方贴了箔
  const three = [ctx, hx, gx];
  /** 铺底。h 是这层底有多高 (0–255), gold 是整张先贴上箔。 */
  const ground = (c, { box, h = 90, gold = false } = {}) => {
    const a = area(box);
    ctx.fillStyle = rgb(c); hx.fillStyle = grey(h); gx.fillStyle = gold ? "#fff" : "#000";
    for (const z of three) z.fillRect(a.x, a.y, a.w, a.h);
  };
  /** 只在这块里画 (三层一起裁)。shape 是 Path2D 或 box。 */
  const within = (shape, f) => {
    const p = shape instanceof Path2D ? shape : (() => { const a = area(shape), q = new Path2D(); q.rect(a.x, a.y, a.w, a.h); return q; })();
    for (const z of three) { z.save(); z.clip(p); }
    try { f(); } finally { for (const z of three) z.restore(); }
  };
  /** 平涂一块。h 给了就垫高到那儿, gold 是贴箔。 */
  const fill = (p, c, { h = null, gold = false } = {}) => {
    ctx.fillStyle = Array.isArray(c) || /^#[0-9a-f]{6}$/i.test(c) ? rgb(c) : c; ctx.fill(p);
    if (h !== null) { hx.fillStyle = grey(h); hx.fill(p); }
    gx.fillStyle = gold ? "#fff" : "#000"; gx.fill(p);
  };
  const line = (p, w, c, { h = null, gold = false, a = 1 } = {}) => {
    for (const z of three) { z.lineCap = z.lineJoin = "round"; z.lineWidth = w; }
    ctx.globalAlpha = a; ctx.strokeStyle = rgb(c); ctx.stroke(p); ctx.globalAlpha = 1;
    if (h !== null) { hx.strokeStyle = grey(h); hx.stroke(p); }
    gx.strokeStyle = gold ? "#fff" : "#000"; gx.stroke(p);
  };

  // ── 笔 ──
  const normals = (P) => P.map((_, i) => { const p = P[Math.max(0, i - 1)], q = P[Math.min(P.length - 1, i + 1)], dx = q[0] - p[0], dy = q[1] - p[1], d = Math.hypot(dx, dy) || 1; return [-dy / d, dx / d]; });

  /** 油画笔: 一束鬃毛顺着这几个点走。rad 半宽; c2 是没和匀的另一个颜色; dry 干, taper 越走越细, load 颜料多少, a 透。 */
  const oil = (P, rad, c, { c2 = null, dry = 0.14, load = 1, jit = 0.07, taper = 0, round = 0.7, ragged = 0.8, a = 1 } = {}) => {
    if (P.length < 2) return;
    if (P.length < 6) P = curve(P, { m: Math.ceil(6 / (P.length - 1)) }); // 点太少的先匀开, 收笔才只碎在梢上
    const n = P.length, base = col(c), other = c2 && col(c2), N = normals(P), m = clamp(Math.round(rad * 0.95), 3, 24), s = rng() * 40;
    for (const z of [ctx, hx]) { z.lineCap = z.lineJoin = "round"; z.lineWidth = (rad * 2 / m) * 1.75; }
    ctx.globalAlpha = a; hx.globalAlpha = Math.min(1, a * 1.05);
    for (let k = 0; k < m; k++) {
      const o = m > 1 ? (k / (m - 1)) * 2 - 1 : 0, off = o * rad * 0.92, tone = 1 + (rng() - 0.5) * 2 * jit, warm = (rng() - 0.5) * 70 * jit, lean = rng() - 0.3;
      const i0 = rng() < dry * (1 + Math.abs(o)) ? 1 : 0, i1 = n - (rng() < 0.3 + dry + 0.3 * Math.abs(o) ? 1 : 0) - (rng() < dry ? 1 : 0);
      if (i1 - i0 < 2) continue;
      const q = other && noise(k * 0.5 + rad, s) > 0.56 ? other : base;
      ctx.strokeStyle = rgb([q[0] * tone + warm, q[1] * tone, q[2] * tone - warm]);
      hx.strokeStyle = grey((92 + 92 * rng() + 46 * Math.pow(Math.abs(o), 3)) * load);
      ctx.beginPath(); hx.beginPath();
      for (let i = i0; i < i1; i++) {
        const tp = taper ? 1 - taper * (i / (n - 1)) : 1, cap = i === i0 ? -1 : i === i1 - 1 ? 1 : 0;
        const ex = cap * rad * tp * (round * Math.sqrt(Math.max(0, 1 - o * o)) + ragged * lean);
        const x = P[i][0] + N[i][0] * off * tp + N[i][1] * ex, y = P[i][1] + N[i][1] * off * tp - N[i][0] * ex;
        ctx.lineTo(x, y); hx.lineTo(x, y);
      }
      ctx.stroke(); hx.stroke();
    }
    ctx.globalAlpha = hx.globalAlpha = 1;
  };

  let cuts = 0;
  const along = (x, s = 0) => { const i = Math.floor(x), f = x - i, u = f * f * (3 - 2 * f), g = (k) => lattice[(k * 131 + s * 977) & 65535]; return g(i) * (1 - u) + g(i + 1) * u; };
  /** 刮刀: 以 (x, y) 为中心, 往 ang 拉 len 长, 刀口宽 wid。两个颜色顺着刀口一道一道没和匀, 两边挤出棱, 收刀的地方堆一道。 */
  const knife = (x, y, ang, len, wid, c, { c2 = null, dry = 0, load = 1, rag = 0.12, streak = 1, jit = 8 } = {}) => {
    const s = ++cuts, a = col(c), b = c2 ? col(c2) : mix(a, [255, 255, 255], 0.12), dx = Math.cos(ang), dy = Math.sin(ang), step = 1.35, m = Math.max(3, Math.round(wid / step));
    const shift = [R(-1, 1) * jit, R(-1, 1) * jit, R(-1, 1) * jit], f1 = R(0.02, 0.05), f2 = R(0.09, 0.2);
    for (const z of [ctx, hx]) { z.lineCap = "butt"; z.lineWidth = 1.9; }
    for (let i = 0; i < m; i++) {
      const o = (i / (m - 1) - 0.5) * wid, k = clamp((along(i * step * f1 + s * 7, s) * 1.25 + along(i * step * f2 + s * 3, s + 1) * 0.55 - 0.45) * streak), q = mix(a, b, k), g = (along(i * 0.55, s + 2) - 0.5) * 16;
      const from = -len / 2 + (along(i * 0.9, s + 3) - 0.5) * rag * 34, to = len / 2 - (along(i * 1.1, s + 4) * 0.5 + 0.8 * Math.pow(along(i * 0.07, s + 9), 3)) * rag * Math.min(len, 150);
      const edge = Math.abs(i / (m - 1) - 0.5) * 2, high = (78 + 62 * along(i * 0.33, s + 5) + (edge > 0.965 ? 62 : edge > 0.92 ? 24 : 0)) * load;
      const seg = (p, r, h) => {
        if (r - p < 1) return;
        ctx.strokeStyle = rgb(q.map((v, j) => v + shift[j] + g)); hx.strokeStyle = grey(h);
        for (const z of [ctx, hx]) { z.beginPath(); z.moveTo(x + dx * p - dy * o, y + dy * p + dx * o); z.lineTo(x + dx * r - dy * o, y + dy * r + dx * o); z.stroke(); }
      };
      if (dry > 0) { for (let p = from; p < to; ) { const l = R(14, 60), u = (p - from) / (to - from); if (along(i * 0.3 + p * 0.012 + 40, s + 6) > dry * (0.35 + 1.1 * u)) seg(p, Math.min(to, p + l + 1), high); p += l; } }
      else { seg(from, to - 5, high); seg(to - 5, to, high + 70 * load); }
    }
  };
  /** 一刀盖住一个方块 (左上角、宽、高): 顺着长的那边拉, 拉的方向随手换。 */
  const slab = (x, y, w, h, c, o = {}) => { const flat = o.across ?? w > h; knife(x + w / 2, y + h / 2, (flat ? 0 : Math.PI / 2) + (rng() < 0.5 ? Math.PI : 0) + R(-0.012, 0.012), flat ? w : h, flat ? h : w, c, o); };

  /** 水彩的一滩: 几十层半透的薄片往外化。颜色叠着更深, 画在浅底上。sq 压扁, rot 转, rough 边有多碎。 */
  const wash = (x, y, r, c, { layers = 46, alpha = 0.034, sq = 1, rot = 0, rough = 0.29, edge = true, drops = true } = {}) => {
    const g = () => clamp(gauss(), -1.9, 1.9);
    const spread = (P, v, n) => {
      for (let k = 0; k < n; k++) {
        const Q = [];
        for (let i = 0; i < P.length; i++) {
          const a = P[i], b = P[(i + 1) % P.length], t = clamp(0.5 + g() * 0.12, 0.2, 0.8), d = Math.hypot(b[0] - a[0], b[1] - a[1]) * v * a[2];
          Q.push(a, [a[0] + (b[0] - a[0]) * t + g() * d, a[1] + (b[1] - a[1]) * t + g() * d, a[2] * R(0.7, 1.15)]);
        }
        P = Q;
      }
      return P;
    };
    const cs = Math.cos(rot), sn = Math.sin(rot), start = Array.from({ length: 10 }, (_, i) => { const a = (TAU * i) / 10, q = r * R(0.82, 1.12), px = Math.cos(a) * q, py = Math.sin(a) * q * sq; return [x + px * cs - py * sn, y + px * sn + py * cs, R(0.35, 1.5)]; });
    const base = spread(start, rough, 4);
    ctx.save(); ctx.globalCompositeOperation = "multiply"; ctx.fillStyle = ctx.strokeStyle = rgb(c);
    for (let l = 0; l < layers; l++) {
      const p = path(spread(base, rough * (0.7 + (0.7 * l) / layers), 2));
      ctx.globalAlpha = alpha * R(0.7, 1.3); ctx.fill(p);
      if (edge && l % 6 === 0) { ctx.globalAlpha = alpha * 1.9; ctx.lineWidth = R(1, 3.4); ctx.stroke(p); }
    }
    // 没干的地方滴了清水, 往外推开一圈
    if (drops) for (let k = 0; k < 2 + r / 90; k++) {
      const a = R(0, TAU), d = r * Math.sqrt(rng()) * 0.7, bx = x + Math.cos(a) * d, by = y + Math.sin(a) * d * sq, br = r * R(0.1, 0.26), q = ctx.createRadialGradient(bx, by, 0, bx, by, br);
      q.addColorStop(0, "rgba(255,255,255,.9)"); q.addColorStop(0.75, "rgba(255,255,255,.35)"); q.addColorStop(0.9, rgb(mix(c, "#000000", 0.45), 0.35)); q.addColorStop(1, "rgba(255,255,255,0)");
      ctx.globalCompositeOperation = "soft-light"; ctx.globalAlpha = 0.5; ctx.fillStyle = q; ctx.beginPath(); ctx.arc(bx, by, br, 0, TAU); ctx.fill();
    }
    ctx.restore();
  };
  /** 溅出去的点: 从 (x, y) 往 ang 那边喷, 张开 open, 最远大约 reach。远的小、扁。 */
  const splash = (x, y, n, colors, { ang = -Math.PI / 2, open = 1, near = 0, reach = 400, size = 14, a = 0.9 } = {}) => {
    ctx.save(); ctx.globalCompositeOperation = "multiply";
    for (let i = 0; i < n; i++) {
      const t = ang + ((rng() + rng() + rng()) * 2 - 3) * open, d = near + Math.abs(gauss()) * reach * 0.45 + rng() * reach * 0.12, f = clamp(d / (reach * 1.6)), s = Math.max(0.9, (1 - f) * Math.pow(rng(), 3.4) * size), el = 1 + f * R(0.2, 1.6);
      ctx.globalAlpha = a * R(0.5, 1); ctx.fillStyle = rgb(pick(colors)); ctx.beginPath(); ctx.ellipse(x + Math.cos(t) * d, y + Math.sin(t) * d, s * el, s / Math.sqrt(el), t, 0, TAU); ctx.fill();
    }
    ctx.restore();
  };

  /** 毛笔: 一笔穿过这几个点。w 是宽, 或者 (t 0→1) => 宽; 走得快的地方细、起飞白 (dry)。 */
  const ink = (P, w, c, { hairs = 28, dry = 0.4, a = 0.92 } = {}) => {
    const fine = 4, s = curve(P, { m: 16 * fine }), n = s.length, wf = typeof w === "function" ? w : () => w, cum = [0];
    for (let i = 1; i < n; i++) cum.push(cum[i - 1] + Math.hypot(s[i][0] - s[i - 1][0], s[i][1] - s[i - 1][1]));
    ctx.save(); ctx.globalCompositeOperation = "multiply"; ctx.lineCap = ctx.lineJoin = "round"; ctx.strokeStyle = rgb(c);
    for (let k = 0; k < hairs; k++) {
      const o = (k / (hairs - 1) - 0.5) * 2, ph = R(0, 99), stop = 1 - dry * o * o * R(0, 0.5); let on = false;
      ctx.globalAlpha = a * R(0.55, 1); ctx.lineWidth = Math.max(1, (wf(0.6) * 2.3) / hairs); ctx.beginPath();
      for (let i = 1; i < n; i++) {
        const t = cum[i] / cum[n - 1]; if (t > stop) break;
        const dx = s[i][0] - s[i - 1][0], dy = s[i][1] - s[i - 1][1], d = Math.hypot(dx, dy) || 1, v = d * fine, half = (wf(t) * (1.12 - clamp(v / 34) * 0.5) * o) / 2;
        if (dry && v > 15 && Math.sin((i / fine) * 0.6 + ph) > 1.25 - clamp((v - 12) / 26) * 0.85) { on = false; continue; }
        const x = s[i][0] - (dy / d) * half, y = s[i][1] + (dx / d) * half;
        if (on) ctx.lineTo(x, y); else { ctx.moveTo(x, y); on = true; }
      }
      ctx.stroke();
    }
    ctx.restore();
  };

  /** 贴箔: 一张一张方的金箔铺满, 接缝看得见。size 是一张多大。 */
  const leaf = ({ box, size = 116, light = "#c0913a", deep = "#5f4218" } = {}) => {
    const a = area(box);
    within(a, () => {
      const g = ctx.createRadialGradient(a.x + a.w * 0.52, a.y + a.h * 0.42, a.w * 0.1, a.x + a.w * 0.52, a.y + a.h * 0.5, Math.max(a.w, a.h) * 0.8);
      g.addColorStop(0, rgb(light)); g.addColorStop(0.6, rgb(mix(light, deep, 0.45))); g.addColorStop(1, rgb(deep));
      ctx.fillStyle = g; hx.fillStyle = grey(96); gx.fillStyle = "#fff"; for (const z of three) z.fillRect(a.x, a.y, a.w, a.h);
      for (let y = a.y - size * 0.3, row = 0; y < a.y + a.h; y += size, row++) for (let x = a.x - size * (row % 2 ? 0.1 : 0.35); x < a.x + a.w; x += size) {
        const t = R(-0.13, 0.13), p = new Path2D(); p.rect(x + R(-5, 5), y + R(-5, 5), size + 4, size + 4);
        ctx.globalAlpha = Math.abs(t); ctx.fillStyle = t > 0 ? "#ffe09a" : "#3a240c"; ctx.fill(p); ctx.globalAlpha = 1;
        hx.strokeStyle = grey(124); hx.lineWidth = 1.6; hx.stroke(p);
      }
    });
  };
  /** 一圈一圈往里收的线 (给 line 用)。turns 几圈, dir 往哪边转。 */
  const spiral = (x, y, r, turns = 2.4, { dir = 1, from = 0 } = {}) => path(Array.from({ length: 91 }, (_, i) => { const t = i / 90, a = from + dir * t * TAU * turns, q = r * (1 - t * 0.96); return [x + Math.cos(a) * q, y + Math.sin(a) * q]; }), false);

  /** 整块糊开一点再接着画: 雾、水面、莫奈那种化在一起的颜色。op="screen" 是泛光。 */
  const soften = (px, { box, a = 1, op = "source-over" } = {}) => {
    const q = area(box), pad = Math.ceil(px * 3), blur = (z, r, alpha, mode) => {
      const copy = new OffscreenCanvas(q.w + pad * 2, q.h + pad * 2), cx = copy.getContext("2d");
      cx.drawImage(z.canvas, q.x, q.y, q.w, q.h, pad, pad, q.w, q.h);
      z.save(); z.beginPath(); z.rect(q.x, q.y, q.w, q.h); z.clip(); z.globalCompositeOperation = mode; z.globalAlpha = alpha; z.filter = `blur(${r}px)`; z.drawImage(copy, q.x - pad, q.y - pad); z.restore();
    };
    blur(ctx, px, a, op);
    if (op !== "source-over") return;
    blur(hx, px * 1.1 + 2, 1, op);
    hx.save(); hx.globalAlpha = 0.35; hx.fillStyle = grey(128); hx.fillRect(q.x, q.y, q.w, q.h); hx.restore();
  };

  // ── 收尾: 一张画收一次, 落款之后收 ──
  const each = (box, f) => { const A = area(box), im = ctx.getImageData(A.x, A.y, A.w, A.h); f(im.data, A); ctx.putImageData(im, A.x, A.y); };
  const slope = (F, w, h, n, x, y, near, far) => {
    const g = (p, q) => F[clamp(q, 0, h - 1) * w + clamp(p, 0, w - 1)];
    return (g(x - 1, y + 1) - g(x + 1, y - 1)) * near + (g(x - 3, y + 3) - g(x + 3, y - 3)) * far;
  };
  const calm = (F, w, h) => { const o = new Float32Array(w * h); for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const n = y * w + x; o[n] = (F[n] * 2 + F[x ? n - 1 : n] + F[x < w - 1 ? n + 1 : n] + F[y ? n - w : n] + F[y < h - 1 ? n + w : n]) / 6; } return o; };
  const shade = (x, y, w, h, v) => { const p = x / w - 0.46, q = y / h - 0.46; return 1 - v * 0.7 * Math.pow(p * p + q * q, 1.2) * 1.7; };

  /** 油画、刮刀的收尾: 右上来的光照在颜料的厚薄上。k 厚薄, spec 亮点, weave 布纹, vignette 四角压暗, contrast 收紧。 */
  const impasto = ({ box, k = 0.004, spec = 0.5, weave = 0, vignette = 0, contrast = 0.3 } = {}) => each(box, (d, { x: X, y: Y, w, h }) => {
    const hd = hx.getImageData(X, Y, w, h).data, a = new Float32Array(w * h); for (let n = 0; n < w * h; n++) a[n] = hd[n * 4];
    const b = calm(a, w, h);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const n = y * w + x, light = (d[n * 4] * 0.3 + d[n * 4 + 1] * 0.55 + d[n * 4 + 2] * 0.15) / 255, e = slope(b, w, h, n, x, y, 0.55, 0.3) * (1.12 - 0.6 * light), v = clamp(1 + e * k + weave * Math.sin(x * 1.05) * Math.sin(y * 1.05) * 0.03, 0.6, 1.45) * shade(x, y, w, h, vignette), sp = Math.max(0, e - 24) * spec;
      for (let c = 0; c < 3; c++) { let p = (d[n * 4 + c] / 255) * v; p = p * (1 - contrast) + p * p * (3 - 2 * p) * contrast; d[n * 4 + c] = byte(p * 255 + sp * (0.45 + p)); }
    }
  });
  /** 金箔的收尾: 贴了箔的地方坑洼、反光, 别处照颜料打光。 */
  const gilt = ({ box, vignette = 0.6 } = {}) => each(box, (d, { x: X, y: Y, w, h }) => {
    const hd = hx.getImageData(X, Y, w, h).data, gd = gx.getImageData(X, Y, w, h).data, a = new Float32Array(w * h);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const n = y * w + x; a[n] = hd[n * 4] + (noise(x / 26, y / 26) - 0.5) * 26 + (noise(x / 7, y / 7) - 0.5) * 15 + (noise(x / 2.4, y / 2.4) - 0.5) * 9; }
    const b = calm(a, w, h);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const n = y * w + x, i = n * 4, au = gd[i] / 255, e = slope(b, w, h, n, x, y, 0.5, 0.3), v = clamp(1 + e * (au * 0.0098 + (1 - au) * 0.003), 0.42, 1.6), sh = au * Math.pow(clamp((e + 14) / 74), 2.1) * 175, sw = au * (0.8 + 0.42 * noise(x / 210 + 7, y / 260 + 3)) + (1 - au), dim = shade(x, y, w, h, vignette);
      for (let c = 0; c < 3; c++) d[i + c] = byte((d[i + c] * v * sw + sh * [1, 0.86, 0.52][c]) * dim);
    }
  });
  /** 水彩、毛笔的收尾: 粗纹纸, 颜色沉在坑里。tooth 是纹多粗。 */
  const paper = ({ box, tooth = 1 } = {}) => each(box, (d, { w, h }) => {
    const p = new Float32Array(w * h);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) p[y * w + x] = noise(x / 3.4, y / 3.4) * 0.55 + noise(x / 7.5 + 40, y / 7.5) * 0.3 + noise(x / 1.7, y / 1.7 + 9) * 0.25;
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const n = y * w + x, i = n * 4, sat = (Math.max(d[i], d[i + 1], d[i + 2]) - Math.min(d[i], d[i + 1], d[i + 2])) / 255, g = (q) => p[clamp(q, 0, w * h - 1)];
      const e = (g(n - 1) + g(n - w) - g(n + 1) - g(n + w)) * 13 * tooth, sink = (p[n] - 0.55) * 58 * Math.pow(sat, 0.7) * tooth;
      for (let c = 0; c < 3; c++) d[i + c] = byte(d[i + c] + e * (0.55 + sat * 0.5) - sink * (c === 0 ? 0.5 : 1));
    }
  });
  /** 木版的收尾: 整块是和纸的纹, block 那一框里再压上木纹 (墨越深木纹越显)。 */
  const woodblock = ({ box, block, grain = 1 } = {}) => each(box, (d, { x: X, y: Y, w, h }) => {
    const B = area(block ?? box);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const i = (y * w + x) * 4, L = (d[i] * 0.3 + d[i + 1] * 0.59 + d[i + 2] * 0.11) / 255, inside = x + X >= B.x && x + X < B.x + B.w && y + Y >= B.y && y + Y < B.y + B.h;
      let e = (noise(x / 1.6, y / 1.6) - 0.5) * 7 + (noise(x / 90, y / 2.2) - 0.5) * 5;
      if (inside) { const ring = Math.sin((noise(x / 420 + 3, y / 34 + 2.2 * noise(x / 500, y / 160)) * 26 + y / 21) * 2.1); e += grain * ((ring * 7.5 + (noise(x / 130, y / 1.5) - 0.5) * 15) * (1.06 - L) + (noise(x / 2.2, y / 2.2 + 50) - 0.55) * 20 * (1 - L)); }
      for (let c = 0; c < 3; c++) d[i + c] = byte(d[i + c] + e);
    }
  });

  return {
    TAU, clamp, R, pick, hex, rgb, mix, smooth, gauss, noise, fbm, curve, path, spiral,
    ground, within, fill, line, oil, knife, slab, wash, splash, ink, leaf, soften,
    impasto, gilt, paper, woodblock,
  };
}
