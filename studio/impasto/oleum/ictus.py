"""把曲面化成一笔一笔，画出来。

    F = Forma(...); ...                      # 先把东西摆好
    pinge(F, "前缀", K, extra=[...])          # K=1.2 试看，K=1.6 成稿

出：前缀.png 透明底，前缀.jpg 垫着纸色。
每一笔顺着面走，颜色照光取。先垫一层深的，再一块一块铺；远的先落，近的压上去，瓣边和亮处最后点。
写在书页上的墨 (atramentum) 走 sub，垫在东西底下；另外落的笔盖住了曲面的地方写进 tego，褐线让开。
自己另外添的笔 (extra)：dict(p=[[x, y], ...], r=半宽, c=[r, g, b], c2=没和匀的另一个颜色或 None, z=前后, l=颜料厚薄, a=透)。

画布尺寸、显示高度（决定笔触缩放）、纸色都在 config.py 里，改那边就行，不用动这份。
"""
import json
import os
import subprocess
import sys
import time

from config import BRUSH_SCALE, CANVAS_H as H, CANVAS_W as W, PAPER_DAY
from res import *

HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.abspath(os.path.join(HERE, "..")); PAINT = os.path.join(REPO, "pen/paint.mjs")
RAD = dict(petal=13, spot=8, calyx=10, stem=7, gold=4.8, rosegold=4.8, silver=4.8, rose=15, silk=15, lining=12, leaf=15, fur=13, stripe=12, cream=12, nose=7)
SEG = dict(petal=62, spot=30, calyx=66, stem=110, gold=28, rosegold=28, silver=28, rose=84, silk=84, lining=70, leaf=86, fur=46, stripe=44, cream=38, nose=24)


TIP = dict(petal=dict(g=.10, d=.02), spot=dict(g=.1, d=.02), gold=dict(g=.1, d=0), silver=dict(g=.1, d=0), rosegold=dict(g=.1, d=0), rose=dict(g=.05, d=.01), silk=dict(g=.05, d=.01), lining=dict(g=.05, d=.01), calyx=dict(g=.2, d=.04), stem=dict(g=.1, d=.02), leaf=dict(g=.3, d=.06))
for n_ in ("viride", "aversum", "aridum"): RAD[n_] = 6.6; SEG[n_] = 120; TIP[n_] = dict(g=.10, d=.02)


def interp(P, u, v):
    nu, nv = P.shape[:2]; a, b = u * (nu - 1), v * (nv - 1); i, j = np.minimum(a.astype(int), nu - 2), np.minimum(b.astype(int), nv - 2); f, g = (a - i)[:, None], (b - j)[:, None]; return (P[i, j] * (1 - f) + P[i + 1, j] * f) * (1 - g) + (P[i, j + 1] * (1 - f) + P[i + 1, j + 1] * f) * g


def ictus(F, seed=1, scale=1.0, rad={}, seg={}, under=.95, hue=.030, bend=.10, lay=((1.55, .78, 1.5), (1.0, 1.0, 1.0))):
    """F 画过一遍 (paint) 以后，出笔。lay 每一层 (笔宽几倍, 多深, 多长)。"""
    rad, seg = {**RAD, **rad}, {**SEG, **seg}; g = np.random.default_rng(seed); k = F.k; cf, If, xf = F.cf, F.If, F.xf; H, W = If.shape; out = []
    xi = lambda p: np.clip(((p[:, 0] - F.box[0]) * k).astype(int), 0, W - 1); yi = lambda p: np.clip(((p[:, 1] - F.box[1]) * k).astype(int), 0, H - 1)
    for me, P, mat, rim in F.rec:
        dv = np.linalg.norm(np.diff(P[..., :2], axis=1), axis=-1); wd = dv.sum(1); ln = np.linalg.norm(np.diff(P[..., :2], axis=0), axis=-1).sum(0); W0 = np.percentile(wd, 85); z0 = float(P[..., 2].mean())
        for li, (rf, dk, sf) in enumerate(lay):
            R0 = rad.get(mat, 8) * scale * rf; n = max(1, int(round(W0 / (R0 * 1.28))))
            for j in g.permutation(n):
                v0 = np.clip((j + .5 + g.uniform(-.25, .25)) / n, .03, .97); L0 = np.interp(v0, np.linspace(0, 1, len(ln)), ln); m = max(6, int(L0 / 4)); u = np.linspace(0, 1 - (15 if li else 20) / max(L0, 40) if rim else 1, m); p = interp(P, u, np.clip(v0 + bend / n * np.sin(u * g.uniform(3, 7) + g.uniform(0, 6)), .01, .99)); x_, y_ = xi(p), yi(p); ok = If[y_, x_] == me; c, x = cf[y_, x_], xf[y_, x_]; w = np.interp(u, np.linspace(0, 1, len(wd)), wd); lab, q = ndi.label(ok)
                for l in range(1, q + 1):
                    I = np.nonzero(lab == l)[0]
                    if len(I) < 3: continue
                    d = np.linalg.norm(np.diff(p[I][:, :2], axis=0), axis=1).sum()
                    if d < R0 * getattr(F, "brevis", 0): continue          # 太短的碎笔不落
                    ns = max(1, int(round(d / (seg.get(mat, 60) * scale * sf * g.uniform(.7, 1.3))))); cut = np.linspace(0, len(I) - 1, ns + 1)
                    for s in range(ns):
                        e = .14 * len(I) / ns; J = I[int(max(0, cut[s] - e)):int(min(len(I) - 1, cut[s + 1] + e)) + 1]
                        if len(J) < 2: continue
                        J = J[np.unique(np.linspace(0, len(J) - 1, min(10, len(J))).astype(int))]
                        if len(J) < 2: continue
                        cc = np.average(c[J], 0, weights=np.sin(np.linspace(.4, np.pi - .4, len(J)))); xx = float(x[J].mean()); r = min(R0 * g.uniform(.82, 1.22), max(1.8, w[J].mean() / n * .92)); h = g.normal(0, hue, 3) * [1, .7, 1.1]
                        if li == 0 and len(lay) > 1: cc = cc * dk * np.array([1.0, .90, .84]) ** .7
                        o = c[J][x[J].argmax()] if g.random() < .55 else c[J][x[J].argmin()]; c2 = cc * .45 + o * .55 if li else cc * 1.06; f = 1 + g.normal(0, .035); out.append(dict(p=p[J][:, :2].round(1).tolist(), r=round(float(r), 2), c=(np.clip(cc * f + h, 0, 1) * 255).round().tolist(), c2=(np.clip(c2 * f + h, 0, 1) * 255).round().tolist() if g.random() < .30 else None, z=z0 + (-3 if li == 0 else 0) + .8 * xx + g.normal(0, .5), l=round(.62 + .62 * float(np.clip(xx, 0, 1)), 2), m=mat, **TIP.get(mat, {})))
    for me, P, mat, rim in F.rec:                             # 瓣边：从中间往两边各描一笔亮的
        if not rim: continue
        rc, rm, rw = rim
        for a, b in ((.50, .06), (.50, .94)):
            v = np.linspace(a, b, 12); le = np.linalg.norm(np.diff(P[:, 11, :2], axis=0), axis=-1).sum(); p = interp(P, np.full(12, 1 - min(.12, rw * 1.1 / max(le, 30))), v); ok = If[yi(p), xi(p)] == me; lab, k_ = ndi.label(ok)
            for l in range(1, k_ + 1):
                J = np.nonzero(lab == l)[0]
                if len(J) < 4: continue
                cc = cf[yi(p[J]), xi(p[J])].mean(0); lt = float(xf[yi(p[J]), xi(p[J])].mean()); cc = cc * (1 - rm) + np.array(rc) * rm * (.86 + .14 * min(1, lt * 1.3)); out.append(dict(p=p[J][:, :2].round(1).tolist(), r=round(float(rw * g.uniform(.83, 1.17)) * scale, 2), c=(np.clip(cc + g.normal(0, .015, 3), 0, 1) * 255).round().tolist(), c2=None, z=float(P[..., 2].mean()) + 1.6, l=1.25, m="rim", g=.05, d=0))
    for me, poly, mat, z in getattr(F, "recp", []):          # 平的一片 (钥匙的齿)：顺着长的那边几笔
        c0 = poly.mean(0); u_, s_, vt = np.linalg.svd(poly - c0, full_matrices=False); d, e = vt[0], vt[1]; a, b = (poly - c0) @ d, (poly - c0) @ e; r = 3.4 * scale; n = max(2, int(round((b.max() - b.min()) / (r * 1.3))))
        for j in range(n):
            q = b.min() + (j + .5) / n * (b.max() - b.min()); tt = np.linspace(a.min(), a.max(), 60); p = c0 + tt[:, None] * d + q * e; ok = If[yi(p), xi(p)] == me; lab, k_ = ndi.label(ok)
            for l in range(1, k_ + 1):
                J = np.nonzero(lab == l)[0]
                if len(J) < 3: continue
                cc = cf[yi(p[J]), xi(p[J])].mean(0) * (1 + g.normal(0, .05)); out.append(dict(p=p[J][np.linspace(0, len(J) - 1, min(6, len(J))).astype(int)].round(1).tolist(), r=round(r * g.uniform(.9, 1.15), 2), c=(np.clip(cc, 0, 1) * 255).round().tolist(), c2=None, z=z + .1, l=1.1, m=mat, g=.05, d=0))
    for m in getattr(F, "mas", ()): out += m.ictus(**m.kw)          # 一整团的 (massa)
    out.sort(key=lambda s: s["z"]); return out


def lumen(F, seed=2, scale=1.0, q=.90, each=3, mats=("petal", "rose", "gold", "silver", "rosegold", "silk", "calyx"), r=(2.6, 5.4), ln=(8, 20)):
    """最亮的地方，厚厚地点几笔。"""
    g = np.random.default_rng(seed); out = []; k = F.k; H, W = F.If.shape
    for me, P, mat, _ in F.rec:
        if mat not in mats: continue
        L = max(6, np.linalg.norm(np.diff(P[:, P.shape[1] // 2, :2], axis=0), axis=1).sum()); U, V = g.random(90), g.random(90); p = interp(P, U, V); x, y = np.clip(((p[:, 0] - F.box[0]) * k).astype(int), 0, W - 1), np.clip(((p[:, 1] - F.box[1]) * k).astype(int), 0, H - 1); ok = F.If[y, x] == me; t = F.xf[y, x]; c_ = np.nonzero(ok & (t > q))[0]
        for i in c_[np.argsort(-t[c_])][:each]:
            d = g.uniform(*ln) * scale / L; uu = np.clip(np.linspace(U[i] - d, U[i] + d, 5), 0, 1); s = interp(P, uu, np.full(5, V[i])); wmax = np.linalg.norm(P[int(U[i] * (len(P) - 1)), -1, :2] - P[int(U[i] * (len(P) - 1)), 0, :2]); mt = mat in ('gold', 'rosegold'); c = np.clip(F.cf[y[i], x[i]] * (.5 if mt else .30) + np.array([1, .95, .74] if mt else [1, 1, 1]) * (.5 if mt else .70), 0, 1); out.append(dict(p=s[:, :2].round(1).tolist(), r=round(float(min(g.uniform(*r) * scale, max(1.2, wmax * .22))), 2), c=(c * 255).round().tolist(), c2=None, z=float(P[..., 2].mean()) + 2, l=1.45, m="hi", g=.1, d=0))
    return out


JS = """
function draw(ctx, W, H, rng) {
  const b = brushes(ctx, W, H, rng), K = %(K)s, S = %(S)s;
  for (const s of S) b.oil(s.p.map((q) => [q[0] * K, q[1] * K]), s.r * K, s.c, { c2: s.c2, load: s.l ?? 1, dry: s.d ?? .12, jit: s.j ?? .014, taper: s.t ?? 0, ragged: s.g ?? .55, a: s.a ?? 1 });
  b.impasto({ k: %(relief)s, spec: %(spec)s, contrast: %(contrast)s });
}
"""


def oil(S, out, W, H, K=2, relief=.0026, spec=.26, contrast=.22, seed=1874):
    """交给笔盒里那支油画笔落。"""
    js = out[:-4] + ".js"; open(js, "w").write(JS % dict(K=K, S=json.dumps(S, separators=(",", ":")), relief=relief, spec=spec, contrast=contrast)); r = subprocess.run(["node", PAINT, js, out, str(int(W * K)), str(int(H * K)), f"--seed={seed}"], capture_output=True, text=True, cwd=REPO); print((r.stdout + r.stderr).strip()[-300:]); return Image.open(out)


G = ndi.gaussian_filter


def tensor(c, s1, s2):
    """每一处颜色往哪边走 (顺着形的方向)，和有多顺。"""
    E = F = H = 0
    for k in range(3):
        g = G(c[..., k], s1); gy, gx = np.gradient(g)
        E, F, H = E + gx * gx, F + gx * gy, H + gy * gy
    E, F, H = [G(z, s2) for z in (E, F, H)]
    d = np.sqrt((E - H) ** 2 + 4 * F * F)
    return .5 * np.arctan2(2 * F, E - H) + np.pi / 2, d / (E + H + 1e-9)


def kuwahara(c, th, an, R=6, q=8, N=8):
    """顺着形的方向，把颜色收成一小块一小块：每一点看八个扇面，挑最匀的那几面。边是清的，里头是匀的。"""
    h, w, _ = c.shape
    r = int(math.ceil(R * 1.6))
    y, x = np.mgrid[-r:r + 1, -r:r + 1].astype(np.float32)
    al = 1 + .9 * an
    co, si = np.cos(th), np.sin(th)
    m = [np.zeros((h, w, 3), np.float32) for _ in range(N)]
    s = [np.zeros((h, w, 3), np.float32) for _ in range(N)]
    W = [np.zeros((h, w), np.float32) for _ in range(N)]
    pad = np.pad(c, ((r, r), (r, r), (0, 0)), mode="edge")
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            u = (co * dx + si * dy) / (R * al)
            v = (-si * dx + co * dy) / (R / al)
            d2 = u * u + v * v
            ins = d2 <= 1
            if not ins.any():
                continue
            g = np.exp(-2.2 * d2) * ins
            a = np.arctan2(v, u)
            p = pad[r + dy:r + dy + h, r + dx:r + dx + w]
            for k in range(N):
                da = np.abs((a - 2 * np.pi * k / N + np.pi) % (2 * np.pi) - np.pi)
                ww = g * np.clip(1 - da / (np.pi / N * 1.35), 0, 1)
                W[k] += ww; m[k] += ww[..., None] * p; s[k] += ww[..., None] * p * p
    num, den = 0, 0
    mW = sum(W) / N
    for k in range(N):
        n = np.maximum(W[k], 1e-6)[..., None]
        mu = m[k] / n
        va = np.sqrt(np.clip(s[k] / n - mu * mu, 0, None)).sum(-1)
        t = (1 / (1 + (255 * va) ** (q * .5)) + 1e-12) * np.clip(W[k] / (mW + 1e-6) * 2 - .5, 0, 1) + 1e-20
        num, den = num + t[..., None] * mu, den + t
    return num / den[..., None]


def _strip(a): return kuwahara(*a[:3], R=a[3])


def solve(im, R=2.6, mix=.72, n=8):
    """把笔里一根根的丝化开一点，留下一块一块的颜色。"""
    from concurrent.futures import ThreadPoolExecutor
    a = np.asarray(im, np.float32) / 255; al = a[..., 3]; i = ndi.distance_transform_edt(al < .05, return_distances=False, return_indices=True); c = a[..., :3][i[0], i[1]]; ys, xs = np.nonzero(al > .02); y0, y1, x0, x1 = max(0, ys.min() - 12), ys.max() + 12, max(0, xs.min() - 12), xs.max() + 12; q = c[y0:y1, x0:x1]; th, an = tensor(q, 1.2, 4.0); w = q.shape[1]; e = np.linspace(0, w, n + 1).astype(int); pad = int(R * 1.6) + 4; J = [(max(0, e[j] - pad), min(w, e[j + 1] + pad)) for j in range(n)]
    with ThreadPoolExecutor(n) as ex: r = list(ex.map(_strip, [(q[:, s:t], th[:, s:t], an[:, s:t], R) for s, t in J]))
    k = np.concatenate([r[j][:, e[j] - J[j][0]:e[j + 1] - J[j][0]] for j in range(n)], 1); c = c.copy(); c[y0:y1, x0:x1] = q * (1 - mix) + k * mix; return Image.fromarray((np.dstack([c, al]).clip(0, 1) * 255 + .5).astype(np.uint8), "RGBA")


def cut(im, pad=0): a = np.asarray(im)[..., 3]; ys, xs = np.nonzero(a > 8); return im.crop((max(0, xs.min() - pad), max(0, ys.min() - pad), min(im.width, xs.max() + 1 + pad), min(im.height, ys.max() + 1 + pad)))


def velum(F, tego, sh):
    """tego [(一串点, 半宽)]：这几道上头不描褐线。也可以直接给一张遮罩 (1 描，0 不描)。"""
    if isinstance(tego, np.ndarray): return tego[: sh[0], : sh[1]]
    m = Image.new("L", (sh[1], sh[0]), 255); d = ImageDraw.Draw(m)
    for P, r in tego: d.line([tuple(np.asarray(v[:2], float) - F.box[:2]) for v in P], fill=0, width=int(2 * r + 3), joint="curve")
    return np.asarray(m) / 255.0


def atramentum(P, w, K, guttae=(), sc=3, seed=3):
    """书页上的一道墨，不是油彩：P 密密一串点，w 每点半宽，guttae [(点, 横半径, 竖半径)] 溅开的墨点。出一张透明底，交给 pinge 的 sub。"""
    k = K * sc; im = Image.new("L", (int(W * k), int(H * k)), 0); d = ImageDraw.Draw(im)
    for i in range(len(P) - 1): t = P[min(i + 1, len(P) - 1)] - P[max(0, i - 1)]; t = t / (np.linalg.norm(t) + 1e-9); q = np.array([-t[1], t[0]]); a_, b_ = P[i], P[i + 1]; d.polygon([tuple(v * k) for v in (a_ + q * w[i], b_ + q * w[i + 1], b_ - q * w[i + 1], a_ - q * w[i])], fill=255); d.ellipse([*((b_ - w[i + 1]) * k), *((b_ + w[i + 1]) * k)], fill=255)
    for j, (c, a, b) in enumerate(guttae): th = np.linspace(0, 2 * math.pi, 60); s = 1 if j == 0 else j - 1; f = 1 + .10 * np.sin(2 * th + s) + .06 * np.sin(3 * th + 2 * s); d.polygon([tuple(v) for v in (np.stack([c[0] + a * f * np.cos(th), c[1] + b * f * np.sin(th)], 1) * k)], fill=255)
    al = np.asarray(im.resize((int(W * K), int(H * K)), Image.LANCZOS), np.float32) / 255; g = np.random.default_rng(seed); n1, n2 = [ndi.gaussian_filter(g.standard_normal(al.shape).astype(np.float32), v * K) for v in (1.1, 16)]; n1 /= n1.std(); n2 /= n2.std(); f = np.clip(.30 + .30 * n2, 0, 1); lo, hi = np.array([32, 27, 76.]), np.array([60, 52, 116.]); c = lo + (hi - lo) * f[..., None] + 3.0 * n1[..., None]; al = al * np.clip(1.0 - .05 * np.clip(n1 - 1.2, 0, 1), 0, 1); return Image.fromarray(np.dstack([c, al * 255]).clip(0, 255).astype(np.uint8), "RGBA")


def pinge(F, base, K=1.2, extra=(), seed=4, line=.55, blend=True, lume=2, sub=None, tego=(), intra=0, post=None, **kw):
    """intra：笔收在外轮廓里头几个点，边就齐 (大叶子、布这类)。0 是笔头随它出去一点。post(im, K)：画完再过一手 (刻字)。

    笔触的粗细/长短默认按 config.BRUSH_SCALE 缩放（画布大小、最终显示多高换算出来的）；
    想在某一张里单独盖掉，直接传 scale=... 就行。
    """
    kw.setdefault("scale", BRUSH_SCALE); os.makedirs(os.path.dirname(os.path.abspath(base)), exist_ok=True)
    t = time.time(); c, al, lc, la = F.paint()
    if intra: d = ndi.distance_transform_edt(F.If != 0); F.If = np.where(d < intra * F.k, 0, F.If); F.brevis = 1.7
    S = ictus(F, seed, **kw) + lumen(F, seed + 1, each=lume, scale=kw.get("scale", 1.0)) + list(extra); S.sort(key=lambda s: s["z"]); im = oil(S, os.path.abspath(base + "-oil.png"), W, H, K)
    # 笔没盖到的缝里露出底下那层深的
    e_ = 3 if intra else 7; al2 = ndi.gaussian_filter(ndi.grey_erosion(al, size=(e_, e_)), .8); b = Image.new("RGBA", (W, H), (0, 0, 0, 0)); b.paste(Image.fromarray((np.dstack([np.clip(c * [.76, .70, .68], 0, 1), al2]) * 255).astype(np.uint8), "RGBA"), (int(F.box[0]), int(F.box[1]))); im = Image.alpha_composite(b.resize(im.size, Image.BICUBIC), im.convert("RGBA"))
    if blend:                                                  # C 的那份快十几倍，机器也不响；编不出来再走这边的
        try: from solvo import solvo; im = solvo(im, 2.2 * K, n=4)
        except Exception as e: print("用慢的那份", e); im = solve(im, 2.2 * K)
    if len(tego): la = la * velum(F, tego, la.shape)
    L = Image.new("RGBA", (W, H), (0, 0, 0, 0)); L.paste(Image.fromarray((np.dstack([np.clip(lc, 0, 1), np.clip(la * line, 0, 1)]) * 255).astype(np.uint8), "RGBA"), (int(F.box[0]), int(F.box[1]))); im = Image.alpha_composite(im, L.resize(im.size, Image.BICUBIC)); im = im if sub is None else Image.alpha_composite(sub.resize(im.size), im); im = post(im, K) if post else im; im.save(base + ".png")
    bg = Image.new("RGB", im.size, PAPER_DAY); bg.paste(im, (0, 0), im); bg.resize((W, H), Image.LANCZOS).save(base + ".jpg", quality=95, subsampling=0)
    print(f"{len(S)} 笔，{time.time() - t:.0f} 秒"); return im
