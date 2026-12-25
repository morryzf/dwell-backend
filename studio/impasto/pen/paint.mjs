// 在 shell 里画一张 canvas 画: 笔盒 (brushes.js) 拼在程序前头, 渲染成 PNG, 顺手出预览给自己看。
//
//   node tools/pen/paint.mjs <程序.js> <out.png> <宽> <高> [--seed=1874] [--look=<预览.jpg>] [--crop=x,y,宽,高]
//
// 程序里定义 function draw(ctx, W, H, rng), 要用笔盒就 const b = brushes(ctx, W, H, rng)。
// --look 出整张的预览 (长边 1400); --crop 另出那一块的原寸 (小的放大到 1100 宽), 存在预览旁边的 <名字>.crop.jpg。
// 可以给几个 --crop。渲染走 render-canvas.mjs 那台单开的无头 Chrome: 断网、读不到文件, 三分钟画不完就掐掉。
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import sharp from "sharp";
import { renderCanvas } from "./render-canvas.mjs";

export const BRUSHES = readFileSync(new URL("./brushes.js", import.meta.url), "utf8");
/** 程序前头拼上笔盒。 */
export const withBrushes = (code) => `${BRUSHES}\n${code}`;

/** 预览: 整张缩到长边 1400; 每块 crop 原寸裁, 窄于 1100 的放大。返回写下的路径。 */
export async function writeLooks(png, look, crops = []) {
  const out = [];
  mkdirSync(dirname(resolve(look)), { recursive: true });
  await sharp(png).resize({ width: 1400, height: 1400, fit: "inside", withoutEnlargement: true }).flatten({ background: "#ffffff" }).jpeg({ quality: 88 }).toFile(look);
  out.push(look);
  for (const [i, [left, top, width, height]] of crops.entries()) {
    const f = look.replace(/\.jpe?g$/i, "") + `.crop${crops.length > 1 ? i + 1 : ""}.jpg`;
    await sharp(png).extract({ left, top, width, height }).resize({ width: Math.max(width, 1100) }).flatten({ background: "#ffffff" }).jpeg({ quality: 90 }).toFile(f);
    out.push(f);
  }
  return out;
}

export function parseFlags(argv) {
  const flags = argv.filter((a) => a.startsWith("--")), all = (k) => flags.filter((a) => a.startsWith(`--${k}=`)).map((a) => a.slice(k.length + 3));
  const crops = all("crop").map((c) => c.split(",").map(Number));
  if (crops.some((c) => c.length !== 4 || c.some((n) => !Number.isInteger(n) || n < 0))) throw new Error("--crop 要四个整数: x,y,宽,高");
  return { rest: argv.filter((a) => !a.startsWith("--")), look: all("look")[0], crops, seed: all("seed")[0], has: (k) => flags.includes(`--${k}`), all };
}

if (process.argv[1] && fileURLToPath(import.meta.url) === resolve(process.argv[1])) {
  const { rest, look, crops, seed } = parseFlags(process.argv.slice(2));
  const [src, out, w, h] = rest;
  if (!src || !out || !(Number(w) > 0) || !(Number(h) > 0)) {
    console.error("用法: node tools/pen/paint.mjs <程序.js> <out.png> <宽> <高> [--seed=1874] [--look=<预览.jpg>] [--crop=x,y,宽,高]");
    process.exit(2);
  }
  const t0 = Date.now();
  const png = await renderCanvas({ code: withBrushes(readFileSync(src, "utf8")), width: Number(w), height: Number(h), seed: Number(seed ?? 1874), timeoutMs: 180_000 });
  mkdirSync(dirname(resolve(out)), { recursive: true });
  writeFileSync(out, png);
  console.log(`画好了 ${out} · ${w}×${h} · ${(png.byteLength / 1048576).toFixed(1)}MB · ${((Date.now() - t0) / 1000).toFixed(1)}s`);
  if (look) for (const f of await writeLooks(png, look, crops)) console.log(`看 ${f}`);
}
