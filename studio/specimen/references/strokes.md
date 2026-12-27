# 笔触谱

对着 `assets/strokes.png` 看，号码一一对应。函数都从 `lib/index.mjs` 引。

带 2 的函数一次给昼夜两套：昼是深色线刻在暗处，夜是浅色线刻在受光处。交给 `Scene` 时也用带 2 的：`lines2`、`dots2`、`rings2`。
夜里的明暗是昼的反面，门槛从 0.3 起，粗细是昼的七成，其余照昼的。要改夜的，写在第二个参数里：

```js
engrave2(线, { w1: 1, th: 0.24 }, { th: 0.28, w1: 0.8 })   // 前一个管昼，后一个管夜；给 false 就只刻昼
```

下面的 `edge` 是轮廓：一个点环 `[[x, y], ...]`，或几个环。几个环时，套在别的环里的当洞，`fill`、`clip`、`contour2` 都认。

## 1 轮廓 `contour2`

```js
s.rings2(contour2(edge, { w: 0.5, wDark: 1.35 }));
```

受光的一侧细，背光的一侧粗，夜里反过来。最后画。
轮廓一样粗，东西就贴在纸上；粗细一拉开，它就站起来了。

## 2 平行排线 `hatch2`

```js
s.lines2(hatch2({ region: edge, angle: -8, gap: 1.6, tone, w1: 1.05, th: 0.22 }));
```

平面用这个。`tone(p)` 给每一点的明暗，`angle` 是走向（度）。
`warp: (p) => [x, y]` 把直线掰弯；`th` 往上提，留白就多；`gamma` 大于 1，中间调更细；`floor` 让最亮处也留这么粗。

手上只有一个平面的形，明暗这样编：

| | |
|---|---|
| `domeTone(edge, { depth: 30 })` | 鼓起来的一团，`depth` 是从边到顶多远 |
| `rampTone(a, b, 0.2, 0.7)` | 从点 a 的 0.2 走到点 b 的 0.7 |
| `toneSpot(c, r, k)` | 圆斑，`k` 正的压暗，负的提亮；跟别的叠着用 |
| `toneAdd(f, g, ...)` | 叠起来，自动收在 0–1 |
| `(p) => ...` | 自己写，用 `noise2(p[0] * 0.06, p[1] * 0.06, 种子)` 加一点不匀 |

## 3 顺形线 `relief` + `cut` + `engrave2`

```js
const r = relief({ parts: { body: egg(50, 34, 44) }, box: [-54, -38, -48, 54, 38, 48], cx: 100, cy: 70, elev: 22, skin: matte() });
s.lines2(engrave2(r.cut((x, y, z) => y + 0.08 * z, 1.6), { w1: 1.05, th: 0.22 }), "line", "line", { inside: r.outline() });
```

先用体块把形塑出来，从看的人那边望过去，再一层层切开，切口就是刻线。
世界坐标 x 往右、y 往上、z 朝着看的人，单位就是画稿单位。

`relief` 要的几样：`box` 包住整个东西 `[x0, y0, z0, x1, y1, z1]`，宁大勿小；`cx, cy` 是世界原点落在画面哪一点；`elev` 是俯角，平视 0，杯碗要看见里面取 30 以上；`skin` 是材质；`shadow` 0–1，自己投在自己身上的影子多重。

**体块**

| | |
|---|---|
| `ball(r)`、`egg(rx, ry, rz)`、`slab(宽, 高, 深, 圆角)` | 球、椭球、方块，中心在原点 |
| `rod([x, y, z], [x, y, z], r0, r1)`、`tube(点列, r)` | 一根直的，一根弯的（把手、枝、绳子） |
| `hoop(R, r)` | 平放的圈，`R` 圈多大，`r` 圈多粗 |
| `lathe([[半径, 高], ...])` | 车出来的，绕 y 轴转一圈。实心的从上到下写外轮廓；空心的从里面的底写起，沿内壁上去，翻过口沿，顺外壁下来（`examples/teacup.mjs`） |
| `move(f, x, y, z)`、`turn(f, "x", 度)`、`squash(f, kx, ky, kz)` | 挪、转、压扁（猫耳朵是一根收尖的 `rod` 压扁） |
| `join(f, g)`、`melt(k, f, g)`、`carve(f, g)`、`bump(f, (x, y, z) => 高)` | 并、糅、挖、推鼓 |

体块也可以自己写，只要是 `(x, y, z) => 离表面多远`，里面为负；算得不准就整个乘 0.6。

**切法** 决定线往哪走，`cut(fn, 线距)` 里的 `fn` 照东西的长法挑：

| 形 | `fn` |
|---|---|
| 罐、果子、铃：横着一圈圈 | `y + 0.08 * z` |
| 竖着的柄：顺着长 | `Math.atan2(x, z) * 半径` |
| 横着的枝、弯的把手 | `z + 0.02 * y` |
| 平的面、液面 | `z` |
| 盘、壳：从中心一圈圈 | `Math.hypot(x, z)` |
| 盘起来的管子、螺：生长线 | 沿管子走过的弧长（`examples/shell.mjs`） |

`parts` 分了名字，后面 `cut`、`outline`、`region` 都可以只取一件：`r.cut(fn, 1.3, { part: "leaf" })`、`r.outline("leaf")`。
`outline()` 返回几个环，大的在前，整个交给 `fill` 就好，别拆开一个个填，不然洞会被填上。

## 4 交叉

```js
s.lines(engrave(r.cut((x, y, z) => Math.atan2(x, z) * 44, 1.75), { w0: 0.08, w1: 0.62, th: 0.62 }), "line", { v: "d", o: 0.7, inside: edge });
```

第二组线，方向跟第一组错开，细一半，只在最暗的地方出现。它只管压暗，夜里不刻（`v: "d"`）。

## 5 点刻 `stipple2`

```js
s.dots2(stipple2({ region: edge, tone, gap: 1.25, rMin: 0.16, rMax: 0.5 }));
```

石头、泥、磨砂、果皮上的小斑、粉末。暗处密、大，亮处疏、小。`region` 只收一个环；`relief` 出来的形用 `r.outline()[0]`，明暗用 `r.toneAt`。

## 6 淡彩

```js
s.fill(edge, [col, night(col)]);
s.clip(edge, () => {
  s.rgrad(null, [52, 38], 46, [[0, [alpha("#D8E2CC", 0.8), alpha("#D8E2CC", 0.16)]], [1, [alpha("#D8E2CC", 0), alpha("#D8E2CC", 0)]]], { scale: [1.1, 0.7] });
});
```

先一块不透明的实底，再叠一两层：受光处往暖里偏，背光处往深里压。到这儿为止，剩下的深浅都归线。
`night(色, k)` 把颜色压暗配夜里那一半，`k` 越大越亮，缺省 0.46。黄色压暗会发绿，直接写一个偏棕的。
`wash()` 是正片叠底的薄彩，`glow()` 是滤色的光，都写成昼夜一对。

## 7 高光

```js
for (const q of r.region((p) => p.win)) s.fill(q, ["#FBFCF2", alpha("#F2F4DC", 0.7)]);
```

大片的亮是空出来的，不用画。有釉、打过蜡、金属的，再点一块硬边的反光：`glaze()`、`metal()` 会把反光的位置记在 `win` 里，`region` 取它的形。
`glaze({ size })` 越接近 1 反光越小，缺省 0.95；杯、瓶这类竖着的给 `tall: true`，反光拉成一长条。

## 8 影子 `castShadow`、`flatShadow`

```js
castShadow(s, { cx: 100, y: r.bottom[1] - 2, rx: 64 });   // 立着的、有厚度的
flatShadow(s, edge);                                       // 平放在纸上的叶子、纸片、布
```

一团很淡的影，加一排横线。最先画。整套只用这两种，东西才像摆在同一张纸上。
`castShadow` 的 `y` 放在东西底边往上 1–3，让东西压住影子；`r.bottom` 是画面上最低的那一点。`rx` 比东西的半宽大一成多，`ry` 是影子的厚薄，缺省是 `rx` 的 0.16。

## 9 合起来

次序见 `SKILL.md`，写法见 `examples/pebble.mjs`。

夜里那一版（谱上没画）不是把昼反过来：底色压暗，浅线刻在受光的地方，轮廓亮在受光的一侧，交叉线不刻。带 2 的函数已经照这个来了。

## 10 换成石头 `matte`

同一个形，`skin: matte()`，没有反光；点刻压过排线，轮廓抖一点（`contour2(edge, { jit: 0.4 })`）。

## 11 换成金属 `metal`

还是那个形，`skin: metal()`。亮的一块和暗的一条紧挨着。车出来的长东西用 `metal({ tall: true })`，见 `examples/handbell.mjs`。

## 12 刻面 `solid`

```js
const P = projector({ cx: 75, cy: 78, elev: 26 }), [verts, faces] = block(40, 24, 30, place({ ry: 24 }));
for (const f of solid(verts, faces, P)) {
  s.fill(f.poly, ["#8698A6", "#2A333A"]);
  s.lines2(hatch2({ region: f.poly, angle: f.i * 47, gap: 1.5, tone: () => f.tone }));
  s.rings2(contour2(f.poly, { w: 0.35, wDark: 0.8 }));
}
```

每一面一个方向、一个深浅，棱自己就出来了。`block` 给长方体，`prism` 给柱子，别的凸形自己写顶点和面；`place({ rx, ry, rz, at })` 转和挪。朝光的棱再补一道白。

## 13 放射的脉 `veins`

```js
s.lines2(engrave2(veins({ from: [75, 101], a0: -154, a1: -26, reach: 82, gap: 1.6, region: edge }), { tone, w1: 0.8, floor: 0.14 }, { floor: 0 }));
```

从一点散开，走远了自己分叉，疏密一直差不多：银杏叶、扇贝、扇骨、菊瓣。角度 0 朝右，-90 朝上。`map` 把每一点最后再变一次，压扁、转、贴到面上都行，见 `examples/ginkgo.mjs`。

## 14 侧脉 `ribs`

```js
s.lines2(engrave2(ribs({ spine, region: edge, gap: 2, angle: 48, curl: 14 }), { tone, w1: 0.86, floor: 0.13 }, { floor: 0 }));
s.lines([line(spine, { w: 1.5, taper: 30 })]);
```

寻常的叶子、羽毛。`spine` 是从柄到尖的主脉，两边每隔 `gap` 出一根，`angle` 是夹角，`curl` 是越走越往尖上弯多少度。

## 15 一笔 `line`

```js
s.lines([line(pts, { w: 0.9, taper: 8 })], "line");
```

两头收尖的一笔：主脉、裂缝、刻痕。`taper` 是收尖的长度。
刻痕和起棱都画成一对：一道暗，紧贴着一道亮。贴在弯面上的线，先写三维的点，再用 `r.see(points)` 变成画面上看得见的几段。

## 16 布纹

经线一组，纬线一组，都用 `engrave` 加 `floor`，亮处也不断。褶子的明暗只靠线的粗细。写法见 `scripts/chart.mjs` 最后一格：每根线给 `{ pts, t }`，`t` 是一路上的明暗。

## 不在谱上的一笔：毛 `fur`

```js
s.lines2(engrave2(r.fur((x, y, z, part) => [0, -1, 0.2], { gap: 2.2, len: [6, 11] }), { w1: 0.9, th: 0.1, floor: 0.13, taper: 4.5 }, { floor: 0, th: 0.4, w1: 0.6 }));
```

贴着 `relief` 的表面，一撮撮短线，顺着给的方向倒：毛、羽、草、头发。方向按部位写，头往后、身上往下、尾巴四面炸开；不用管长短，会自己贴到面上。
细小的部位 `gap` 1.6–1.8、`len` 短一点。毛不交叉：暗处靠更粗更密，嫌不够就再铺一层短的。

```js
s.lines(r.rim(grow, { part, len: [1.4, 4.4] }), ["#3A2A1C", "#D9C29C"], { o: 0.9 });          // 毛边，代替硬轮廓
r.fur(grow, { part, gap: 1.6, where: (x, y, z) => Math.sin(y * 0.3) > 0.4 })                 // 斑纹：只在这些地方再长一层深色的毛
```

斑纹靠换毛色，不靠色块，色块在毛底下会像贴上去的。从背后看的动物，花纹别凑成一张脸。整只的写法见 `examples/rabbit.mjs`。
