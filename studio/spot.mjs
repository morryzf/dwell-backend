// 小物件的出图，在画室的沙盒里跑（app/studio.py 的 draw_spot）：
//
//     node /tools/spot.mjs /job/piece.mjs /job/out
//
// piece.mjs 是他写的 specimen 画稿（export default 一个返回 Scene 的函数，从 /specimen/lib/index.mjs 引）。
// 出四样：day.png、night.png（透明底，裁掉四周空白，两张一样大，放进故事页）；
// look.jpg（给他看的：左昼右夜垫着纸色，底下缩小的两档）；meta.json（宽高和外形，app 拿它让字绕着排）。
// SVG 转 PNG 用 sharp（libvips 里的 librsvg），不开浏览器。

import { createRequire } from "node:module";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const require = createRequire("/studio/pen/");
const sharp = require("sharp");
const { toSVG } = await import("/specimen/lib/svg.mjs");

const LONG = 480;          // 透明图长边多少像素（页上大约 90 点宽，三倍屏够用）
const ROWS = 48;           // 外形切成多少行
const SOLID = 40;          // alpha 过这个才算东西（影子最淡的边不算）
const PAPER = { day: "#FBF1EA", night: "#2C2521" };

function fail(message) {
  console.error(message);
  process.exit(2);
}

const [piecePath, outDir] = process.argv.slice(2);
if (!piecePath || !outDir) fail("用法：node spot.mjs piece.mjs out");
mkdirSync(outDir, { recursive: true });

let scene;
try {
  const mod = await import(pathToFileURL(piecePath).href);
  if (typeof mod.default !== "function") fail("画稿要 export default 一个返回 Scene 的函数");
  scene = await mod.default();
} catch (error) {
  fail(error?.stack || String(error));
}
if (!scene || !Array.isArray(scene.layers) || !(scene.w > 0) || !(scene.h > 0)) fail("default 函数要返回一个 Scene（new Scene({ w, h })）");
if (scene.w > 2000 || scene.h > 2000 || scene.w / scene.h > 4 || scene.h / scene.w > 4) fail(`画框 ${scene.w}×${scene.h} 不对：长边 200 上下，长宽比不超过 4`);
if (!scene.layers.length) fail("画稿里一层都没有");

const scale = LONG / Math.max(scene.w, scene.h);
const W = Math.round(scene.w * scale), H = Math.round(scene.h * scale);

async function raster(side) {
  const svg = toSVG(scene, side, { paper: false, width: W });
  const { data, info } = await sharp(Buffer.from(svg), { density: 72 }).resize(W, H).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  return { data, width: info.width, height: info.height };
}

const day = await raster("day"), night = await raster("night");

// 两张合起来的外框：昼夜同一个框，换昼夜时东西不跳
let x0 = W, y0 = H, x1 = -1, y1 = -1;
for (const img of [day, night])
  for (let y = 0; y < img.height; y++)
    for (let x = 0; x < img.width; x++)
      if (img.data[(y * img.width + x) * 4 + 3] > 8) {
        if (x < x0) x0 = x;
        if (x > x1) x1 = x;
        if (y < y0) y0 = y;
        if (y > y1) y1 = y;
      }
if (x1 < 0) fail("画出来是空的：什么都没画上");
const pad = 2;
x0 = Math.max(0, x0 - pad); y0 = Math.max(0, y0 - pad);
x1 = Math.min(W - 1, x1 + pad); y1 = Math.min(H - 1, y1 + pad);
const cw = x1 - x0 + 1, ch = y1 - y0 + 1;
if (cw < 24 || ch < 24) fail(`画出来太小了（${cw}×${ch} 像素），东西要占画框的七八成`);

// 外形：从上到下切 ROWS 行，每行最左、最右有东西的地方（0–1）；空行是 null
const rows = [];
for (let r = 0; r < ROWS; r++) {
  const ya = y0 + Math.floor((r * ch) / ROWS), yb = y0 + Math.floor(((r + 1) * ch) / ROWS);
  let lo = cw, hi = -1;
  for (const img of [day, night])
    for (let y = ya; y < Math.max(yb, ya + 1); y++)
      for (let x = x0; x <= x1; x++)
        if (img.data[(y * img.width + x) * 4 + 3] > SOLID) {
          if (x - x0 < lo) lo = x - x0;
          if (x - x0 > hi) hi = x - x0;
        }
  rows.push(hi < 0 ? null : [+(lo / cw).toFixed(3), +((hi + 1) / cw).toFixed(3)]);
}
if (!rows.some(Boolean)) fail("画出来太淡了：几乎都是透明的");

const crop = (img) => sharp(img.data, { raw: { width: img.width, height: img.height, channels: 4 } })
  .extract({ left: x0, top: y0, width: cw, height: ch });
const dayPng = await crop(day).png({ compressionLevel: 9 }).toBuffer();
const nightPng = await crop(night).png({ compressionLevel: 9 }).toBuffer();
writeFileSync(join(outDir, "day.png"), dayPng);
writeFileSync(join(outDir, "night.png"), nightPng);

// 给他看的：大的两张垫纸色，底下 110、64 像素各一档（页上真正的大小差不多是 90）
const big = 360, bigH = Math.round((big * ch) / cw);
const cell = async (png, side, w) => {
  const h = Math.max(1, Math.round((w * ch) / cw));
  const img = await sharp(png).resize(w, h).toBuffer();
  return sharp({ create: { width: w + 24, height: h + 24, channels: 3, background: PAPER[side] } })
    .composite([{ input: img, left: 12, top: 12 }]).png().toBuffer();
};
const parts = [
  { input: await cell(dayPng, "day", big), left: 0, top: 0 },
  { input: await cell(nightPng, "night", big), left: big + 24, top: 0 },
];
let left = 0;
for (const w of [110, 64])
  for (const side of ["day", "night"]) {
    parts.push({ input: await cell(side === "day" ? dayPng : nightPng, side, w), left, top: bigH + 24 });
    left += w + 24;
  }
const lookW = Math.max((big + 24) * 2, left), lookH = bigH + 24 + Math.round((110 * ch) / cw) + 24;
await sharp({ create: { width: lookW, height: lookH, channels: 3, background: "#8A8580" } })
  .composite(parts).jpeg({ quality: 86 }).toFile(join(outDir, "look.jpg"));

writeFileSync(join(outDir, "meta.json"), JSON.stringify({ width: cw, height: ch, rows }));
console.log(`${scene.name || "piece"}  ${cw}×${ch}`);
