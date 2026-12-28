// 图层表 → SVG。side: "day" | "night"。没有依赖，出来的文件浏览器直接能开。

import { INK } from "./palette.mjs";
import { asRings, outline, rdpIdx } from "./geom.mjs";

const n1 = (v) => +v.toFixed(1);
const n2 = (v) => +v.toFixed(2);

function ringD(ring) {
  let s = "", px, py;
  ring.forEach(([x, y], i) => {
    const X = n2(x), Y = n2(y);
    s += i ? `${i === 1 ? "l" : " "}${n2(X - px)} ${n2(Y - py)}` : `M${X} ${Y}`;
    px = X;
    py = Y;
  });
  return s + "z";
}

const pathD = (d) => (typeof d === "string" ? d : asRings(d).map(ringD).join(""));
/** 给的是几个环：里面的环当洞 */
const holes = (d) => typeof d !== "string" && asRings(d).length > 1;

/** 化简一条变宽的线：走向和粗细变化小的点去掉 */
function slim({ pts, ws }, eps = 0.05, wTol = 0.05) {
  const idx = rdpIdx(pts, eps), keep = [];
  for (let k = 0; k < idx.length; k++) {
    keep.push(idx[k]);
    const j = idx[k + 1];
    let last = idx[k];
    for (let m = last + 1; m < j; m++) {
      const w = ws[last] + ((ws[j] - ws[last]) * (m - last)) / (j - last);
      if (Math.abs(ws[m] - w) > wTol) keep.push((last = m));
    }
  }
  return outline(keep.map((i) => pts[i]), keep.map((i) => ws[i]));
}

/** paper 要不要纸底；width 写死像素宽；ids 几张拼进同一页时给不同的前缀 */
export function toSVG(scene, side = "day", { paper = true, width = null, ids = "i" } = {}) {
  const S = side === "night" ? 1 : 0;
  const defs = [];
  const paint = (hex, attr) => {
    const a = hex.length > 7 ? parseInt(hex.slice(7), 16) / 255 : 1;
    return `${attr}="${hex.slice(0, 7)}"${a < 1 ? ` ${attr}-opacity="${n2(a)}"` : ""}`;
  };
  const id = (body) => {
    defs.push(body(`${ids}${defs.length}`));
    return `${ids}${defs.length - 1}`;
  };
  const one = (v) => (Array.isArray(v) ? v[S] : v);
  const draw = (l) => {
    if (l.v && l.v !== (S ? "n" : "d")) return "";
    const c = l.c?.[S], m = one(l.m), o = one(l.o);
    if (c && c.length > 7 && c.slice(7) === "00") return "";
    const at = (m && m !== "normal" ? ` style="mix-blend-mode:${m}"` : "") + (o !== undefined && o < 1 ? ` opacity="${n2(o)}"` : "");
    const stops = () => l.stops.map(([k, p]) => `<stop offset="${n2(k)}" ${paint(p[S], "stop").replace('stop="', 'stop-color="')}/>`).join("");
    switch (l.t) {
      case "fill":
        return `<path d="${pathD(l.d)}"${holes(l.d) ? ' fill-rule="evenodd"' : ""} ${paint(c, "fill")}${at}/>`;
      case "ring":
        return `<path d="${l.rings.map(ringD).join("")}" ${paint(c, "fill")}${at}/>`;
      case "stroke":
        return `<path d="${pathD(l.d)}" fill="none" ${paint(c, "stroke")} stroke-width="${n2(l.w)}" stroke-linecap="round" stroke-linejoin="round"${at}/>`;
      case "lines":
        return `<path d="${l.lines.map((q) => (q.pts.length > 1 ? ringD(slim(q)) : "")).join("")}" ${paint(c, "fill")}${at}/>`;
      case "dots": {
        // 按半径分档，一档一条路径，圆头的零长线就是一个点
        const by = new Map();
        for (let i = 0; i < l.dots.length; i += 3) {
          const w = n1(Math.max(0.1, l.dots[i + 2] * 2));
          by.set(w, (by.get(w) ?? "") + `M${n1(l.dots[i])} ${n1(l.dots[i + 1])}h.01`);
        }
        return `<g fill="none" ${paint(c, "stroke")} stroke-linecap="round"${at}>${[...by].map(([w, d]) => `<path d="${d}" stroke-width="${w}"/>`).join("")}</g>`;
      }
      case "lgrad": {
        const g = id((i) => `<linearGradient id="${i}" gradientUnits="userSpaceOnUse" x1="${n1(l.a[0])}" y1="${n1(l.a[1])}" x2="${n1(l.b[0])}" y2="${n1(l.b[1])}">${stops()}</linearGradient>`);
        return `<path d="${pathD(l.d)}"${holes(l.d) ? ' fill-rule="evenodd"' : ""} fill="url(#${g})"${at}/>`;
      }
      case "rgrad": {
        const [x, y] = l.at;
        const g = id((i) => `<radialGradient id="${i}" gradientUnits="userSpaceOnUse" cx="0" cy="0" r="${n2(l.r)}" gradientTransform="translate(${n1(x)} ${n1(y)}) rotate(${n1(l.rot)}) scale(${n2(l.scale[0])} ${n2(l.scale[1])})">${stops()}</radialGradient>`);
        const d = l.d ? pathD(l.d) : `M${n1(x - l.r * 1.5)} ${n1(y - l.r * 1.5)}h${n1(l.r * 3)}v${n1(l.r * 3)}h${n1(-l.r * 3)}z`;
        return `<path d="${d}" fill="url(#${g})"${at}/>`;
      }
      case "clip": {
        const g = id((i) => `<clipPath id="${i}"><path d="${pathD(l.d)}"${holes(l.d) ? ' clip-rule="evenodd"' : ""}/></clipPath>`);
        return `<g clip-path="url(#${g})"${at}>${l.layers.map(draw).join("")}</g>`;
      }
      case "group": {
        const f = l.blur ? ` filter="url(#${id((i) => `<filter id="${i}" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="${n2(l.blur)}"/></filter>`)})"` : "";
        return `<g${f}${at}>${l.layers.map(draw).join("")}</g>`;
      }
    }
    throw new Error(`不认得的图层：${l.t}`);
  };
  const body = scene.layers.map(draw).join("\n");
  const size = width ? ` width="${width}" height="${Math.round((width * scene.h) / scene.w)}"` : "";
  const bg = paper ? `<rect width="${scene.w}" height="${scene.h}" fill="${INK.paper[S]}"/>` : "";
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${scene.w} ${scene.h}"${size} style="isolation:isolate">\n<defs>${defs.join("")}</defs>${bg}\n${body}\n</svg>\n`;
}
