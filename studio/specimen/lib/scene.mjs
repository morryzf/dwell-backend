// 一张画：一层一层往上铺的图层表。画稿只管往里放层，出图在 svg.mjs。
// 颜色都是 [昼, 夜] 一对（或 INK 里的名字，或 wash / glow 返回的那种）；v: "d" 只在昼画，"n" 只在夜画。

import { INK } from "./palette.mjs";

const paintOf = (p) => (typeof p === "string" ? { c: INK[p] ?? [p, p] } : Array.isArray(p) ? { c: p } : p);

export class Scene {
  /** w、h 是画框（画稿单位，长边 200 上下最顺手）；ground 是东西落地的那一行 */
  constructor({ w, h, ground = h, name = "piece" }) {
    Object.assign(this, { w, h, ground, name, layers: [] });
    this.stack = [this.layers];
  }

  push(layer, paint, opts = {}) {
    const p = paint ? paintOf(paint) : {};
    const l = { ...layer, c: p.c, m: opts.m ?? p.m, o: opts.o, v: opts.v };
    this.stack[this.stack.length - 1].push(l);
    return l;
  }

  /** 填一块。d 是路径串、一个点环，或几个环（套在里面的当洞） */
  fill(d, paint, opts) {
    return this.push({ t: "fill", d }, paint, opts);
  }

  /** 等宽的线（少用：多数线都该有粗细，走 lines） */
  stroke(d, paint, w = 0.5, opts) {
    return this.push({ t: "stroke", d, w }, paint, opts);
  }

  /** 变宽的刻线：[{ pts, ws }]。inside 给一个轮廓，线头就不会戳到外面去 */
  lines(lines, paint = "line", { inside, ...opts } = {}) {
    if (!lines?.length) return;
    if (inside) this.clip(inside, () => this.lines(lines, paint, opts));
    else this.push({ t: "lines", lines }, paint, opts);
  }

  /** 点刻：[x, y, r, x, y, r, ...] */
  dots(dots, paint = "line", { inside, ...opts } = {}) {
    if (!dots?.length) return;
    if (inside) this.clip(inside, () => this.dots(dots, paint, opts));
    else this.push({ t: "dots", dots }, paint, opts);
  }

  /** 昼夜两套刻线：{ day, night } 各画在自己那一面 */
  lines2(pair, dayPaint = "line", nightPaint = "line", { oDay, oNight, inside } = {}) {
    this.lines(pair.day, dayPaint, { v: "d", o: oDay, inside });
    this.lines(pair.night, nightPaint, { v: "n", o: oNight, inside });
  }

  dots2(pair, dayPaint = "line", nightPaint = "line", { oDay, oNight, inside } = {}) {
    this.dots(pair.day, dayPaint, { v: "d", o: oDay, inside });
    this.dots(pair.night, nightPaint, { v: "n", o: oNight, inside });
  }

  /** 轮廓的带子（contour2 的返回） */
  rings2(pair, dayPaint = "line", nightPaint = "line", { oDay, oNight } = {}) {
    for (const r of pair.day) this.push({ t: "ring", rings: r }, dayPaint, { v: "d", o: oDay });
    for (const r of pair.night) this.push({ t: "ring", rings: r }, nightPaint, { v: "n", o: oNight });
  }

  /** 线性渐变：stops = [[位置, 颜色], ...] */
  lgrad(d, a, b, stops, opts) {
    return this.push({ t: "lgrad", d, a, b, stops: stops.map(([k, p]) => [k, paintOf(p).c]) }, null, opts);
  }

  /** 径向渐变：d 可以不给（整个椭圆）；scale 压成椭圆，rot 转角（度） */
  rgrad(d, c, r, stops, { scale = [1, 1], rot = 0, ...opts } = {}) {
    return this.push({ t: "rgrad", d, at: c, r, scale, rot, stops: stops.map(([k, p]) => [k, paintOf(p).c]) }, null, opts);
  }

  /** 裁在 d 里面画 */
  clip(d, fn, opts) {
    const l = this.push({ t: "clip", d, layers: [] }, null, opts);
    this.stack.push(l.layers);
    fn();
    this.stack.pop();
  }

  /** 整组一起透明；blur 是模糊半径。主体的颜色别只放在模糊的组里 */
  group({ blur = 0, ...opts }, fn) {
    const l = this.push({ t: "group", blur, layers: [] }, null, opts);
    this.stack.push(l.layers);
    fn();
    this.stack.pop();
  }
}
