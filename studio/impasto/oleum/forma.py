"""曲面和光。一样东西拆成一片一片的曲面，照着左上来的光调出颜色；画的时候 ictus.py 再把它化成一笔一笔。

    F = Forma((x0, y0, x1, y1))             # 一块地方，坐标照整张画布 (2640×930)
    F.patch(P, "petal", ...)                # P (nu, nv, 3)：x 右、y 下、z 朝人。笔顺着头一个下标走
    F.tube(pts, r, "gold")                  # 圆的一根：枝子、灯柱、把手
    F.plate(poly, z, bev, "gold")           # 平的一片：钥匙的齿
    materia("felt", "暗 … 亮 七个颜色", ink="描线的颜色", gloss=0, lift=0)      # 添一样料子
"""
import math, os, sys
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from penna import spl, resample, nrm, alen, at, hx, ss  # noqa: E402

RAMP = dict(
    petal="b4641c e09a30 f5c545 fbdc6e fdec9e fff7d2 fffdf0", spot="86321a bd5020 e17632 f2a05a f8c48c fde2be fff5e6",
    calyx="4d6a48 71905f 99b480 bdd1a0 dbe6c2 eff3dc fcfcf2", rib="3c573a 5a7e4f 7f9f6b a5bf8b c9d9ae e4ecd0 f5f8ea",
    stem="48623c 698852 91ae70 b6cb94 d4dfb8 ebf0d6 fafbee", leaf="2c5040 487058 6d9374 96b48e bfd2ae dfe8cf f6f8ea", vein="54785c 779a78 9fba94 c4d5b2 dfe8cc f1f5e4 fcfdf5",
    gold="4c2410 8c4a16 c47f28 e5ae48 f6d47c fdecb6 fffbea", rosegold="5c2422 984a3c cb8068 e6ac92 f5d0bc fce9dd fffaf5", silver="38425c 61708e 919fb8 bbc6d6 dce3eb f1f4f8 ffffff",
    rose="7c2442 b2486c da809a efabba f9ced5 fee9ea fffafa", lining="9c5068 c67f92 e2a9b4 f1c8cd fadfdf fff0ec fffdfb", silk="8c4a66 b87a92 d8a6b6 ecc8d0 f7e0e2 fdf2f0 ffffff",
    band="2f4852 405e69 557682 73929a 9bb3b6 c6d3cf eef0e6", pearl="8d7a6c b7a493 d8cbbc ece3d6 f7f1e8 fdfaf4 ffffff",
    fur="7e3a14 b8641e de8c34 f0b05a f9cd8a fee6bc fff6e4", stripe="5c260e 8c4214 b86420 d68a38 eaae62 f6ce94 fce8c6", cream="a98674 cfae98 e8d0ba f6e4d0 fdf1e4 fffaf3 ffffff", nose="8a3a3e bb6468 dd8f8e f0b4ae f9d2cb fde9e4 fffaf8")
INK = dict(petal="7c4a1c", spot="7c4a1c", calyx="485040", rib="485040", stem="46482f", leaf="293c3c", vein="293c3c", gold="452a14", silver="333a48", rose="5e3038", lining="6a3f3c", silk="33505c", band="22363e", pearl="7a5a4c", rosegold="5a2420", fur="6a3012", stripe="5a260e", cream="8a6a58", nose="7a3438")
LIFT = dict(petal=.25, spot=.10, calyx=.05, rib=.03, leaf=.02, rose=.03, silk=.04, lining=.06)          # 薄的东西透光，自己就亮
SOFT = dict(petal=.45, spot=.45, calyx=.75, rib=.75, pearl=.7)                  # 影子落在上头轻几分
GLOSS = dict(gold=.26, silver=.28, rosegold=.26, rose=.16, lining=.12, silk=.16, pearl=.4)
NAMES = list(RAMP); TAB = np.stack([np.array([hx(v) for v in RAMP[n].split()], np.float32) for n in NAMES]); INKT = np.stack([hx(INK[n]) for n in NAMES]).astype(np.float32); GLT = np.array([GLOSS.get(n, .05) for n in NAMES], np.float32); LFT = np.array([LIFT.get(n, 0) for n in NAMES], np.float32); SFT = np.array([SOFT.get(n, 1) for n in NAMES], np.float32)
_L = np.array([-.52, -.62, .59]); _L = (_L / np.linalg.norm(_L)).astype(np.float32); _Hv = _L + np.array([0, 0, 1], np.float32); _Hv /= np.linalg.norm(_Hv)
_g = np.random.default_rng(7); _z = _g.standard_normal((1024, 1024)).astype(np.float32)
NOI = ndi.gaussian_filter(_z, 1.3, mode="wrap"); NOI /= NOI.std(); NO2 = ndi.gaussian_filter(_z, 7, mode="wrap"); NO2 /= NO2.std()


def materia(name, ramp, ink=None, gloss=.05, lift=0.0, soft=1.0):
    """添一样料子：七个颜色从暗到亮；gloss 亮点，lift 薄的东西透光，soft 影子落在上头轻几分。"""
    global TAB, INKT, GLT, LFT, SFT
    r = np.array([[hx(q) for q in ramp.split()]], np.float32); v = hx(ink or ramp.split()[0])[None].astype(np.float32); f = np.float32
    if name in NAMES: k = NAMES.index(name); TAB[k], INKT[k], GLT[k], LFT[k], SFT[k] = r[0], v[0], gloss, lift, soft
    else: NAMES.append(name); TAB = np.concatenate([TAB, r]); INKT = np.concatenate([INKT, v]); GLT = np.r_[GLT, f(gloss)]; LFT = np.r_[LFT, f(lift)]; SFT = np.r_[SFT, f(soft)]


def col(ix, x):
    """每点自己的料子号和明暗，查颜色。"""
    n = TAB.shape[1]; f = np.clip(x, 0, 1) * (n - 1); i = np.minimum(f.astype(np.int32), n - 2); f = (f - i)[..., None].astype(np.float32); return TAB[ix, i] * (1 - f) + TAB[ix, i + 1] * f


def _up(P, nu, nv):
    a, b = P.shape[:2]; u = np.linspace(0, a - 1, nu); v = np.linspace(0, b - 1, nv); i = np.minimum(u.astype(int), a - 2); j = np.minimum(v.astype(int), b - 2); fu = (u - i)[:, None]; fv = (v - j)[None, :]
    if P.ndim == 3: fu = fu[..., None]; fv = fv[..., None]
    Q = P[i] * (1 - fu.reshape(-1, *([1] * (P.ndim - 1)))) + P[i + 1] * fu.reshape(-1, *([1] * (P.ndim - 1))); return Q[:, j] * (1 - fv) + Q[:, j + 1] * fv


class Forma:
    def __init__(s, box, K=1, up=2):
        s.box, s.K, s.up, s.k = box, K, up, K * up; x0, y0, x1, y1 = box; s.w, s.h = int(round((x1 - x0) * s.k)), int(round((y1 - y0) * s.k)); n = s.w * s.h; f = np.float32
        s.Z = np.full(n, -1e6, f); s.N = np.zeros((n, 3), f); s.I = np.zeros(n, np.int32); s.M = np.zeros(n, np.int8); s.M2 = np.zeros(n, np.int8); s.Q = np.zeros(n, f); s.T = np.zeros(n, f); s.S = np.zeros(n, f); s.tmp = np.zeros(n, np.int32); s.id = 0; s.g = np.random.default_rng(5); s.rec = []

    def patch(s, P, mat, mat2=None, q=None, tone=None, grain=(3.0, 26.0), ga=.055, id=None, rim=None):
        """q 往第二样颜色去几分，tone 明暗加减，grain 顺着、横着笔有多密。rim 边上补一笔亮的：(颜色, 掺几成, 笔宽)。"""
        P = np.asarray(P, np.float32); nu, nv = P.shape[:2]; k = s.k
        du = np.linalg.norm(np.diff(P[..., :2], axis=0), axis=-1).max() * k * (nu - 1); dv = np.linalg.norm(np.diff(P[..., :2], axis=1), axis=-1).max() * k * (nv - 1)
        Nu, Nv = int(min(max(du / .62, 4), 240000)), int(min(max(dv / .62, 4), 9000))
        U = np.gradient(P, axis=0); V = np.gradient(P, axis=1); n = np.cross(U, V); n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9; n = np.where(n[..., 2:] < 0, -n, n)
        s.id += 1; me = s.id if id is None else id; s.rec.append((me, P, mat, rim))
        o = s.g.uniform(0, 1024, 2); m = NAMES.index(mat); m2 = NAMES.index(mat2) if mat2 else m
        for a in range(0, Nu, 1500):          # 一段一段地铺，省地方
            uu = np.arange(a, min(Nu, a + 1500)) / (Nu - 1) * (nu - 1); i = np.minimum(uu.astype(int), nu - 2); fu = (uu - i).astype(np.float32); vv = np.linspace(0, nv - 1, Nv); j = np.minimum(vv.astype(int), nv - 2); fv = (vv - j).astype(np.float32)
            def g(A):
                e = (1,) * (A.ndim - 2); B = A[i] * (1 - fu).reshape(-1, 1, *e) + A[i + 1] * fu.reshape(-1, 1, *e); return (B[:, j] * (1 - fv).reshape(1, -1, *e) + B[:, j + 1] * fv.reshape(1, -1, *e))
            p = g(P); x = ((p[..., 0] - s.box[0]) * k).astype(np.int32); y = ((p[..., 1] - s.box[1]) * k).astype(np.int32); ok = (x >= 0) & (x < s.w) & (y >= 0) & (y < s.h)
            if not ok.any(): continue
            ix = (y * s.w + x)[ok]; z = p[..., 2][ok]; r = np.argsort(z, kind="stable"); ix = ix[r]; s.tmp[ix] = r; un = np.unique(ix); w = s.tmp[un]; b = z[w] > s.Z[un]; un, w = un[b], w[b]
            if not len(un): continue
            s.Z[un] = z[w]; s.N[un] = g(n)[ok][w]; s.I[un] = me; s.M[un] = m; s.M2[un] = m2
            s.Q[un] = g(np.asarray(q, np.float32))[ok][w] if q is not None else 0
            t = g(np.asarray(tone, np.float32))[ok][w] if tone is not None else np.zeros(len(un), np.float32)
            U_, V_ = np.meshgrid(uu / (nu - 1), vv / (nv - 1), indexing="ij"); a1 = (U_[ok][w] * grain[0] * 24 + o[0]).astype(int) % 1024; a2 = (V_[ok][w] * grain[1] * 6 + o[1]).astype(int) % 1024
            s.T[un] = t; s.S[un] = ga * NOI[a1, a2]
        return me

    def tube(s, pts, r, mat, z=0.0, tip=(0, 0), flat=1.0, id=None, n=9, **kw):
        """圆的一根。pts (n,2) 或 (n,3)。r 一个数或顺着走的几个数。"""
        P = np.asarray(pts, float); P = np.column_stack([P, np.zeros(len(P))]) if P.shape[1] == 2 else P; P = P.copy(); P[:, 2] += z; m = len(P); t = np.linspace(0, 1, m); R = np.interp(t, np.linspace(0, 1, len(r)), r) if np.ndim(r) else np.full(m, float(r))
        if tip[0]: R = R * np.clip(t / tip[0], .10, 1) ** .8
        if tip[1]: R = R * np.clip((1 - t) / tip[1], .10, 1) ** .8
        N = nrm(P[:, :2])[1]; th = np.linspace(-np.pi / 2, np.pi / 2, n); O = P[:, None] + np.stack([N[:, None, 0] * np.sin(th) * R[:, None], N[:, None, 1] * np.sin(th) * R[:, None], np.cos(th) * R[:, None] * flat], -1)
        return s.patch(O, mat, id=id, grain=kw.pop("grain", (4.0, 3.0)), **kw)

    def plate(s, poly, z, bev, mat, th=1.0, id=None, tone=0.0):
        """一片平的 (钥匙的齿)。"""
        o = (np.asarray(poly, float) - s.box[:2]) * s.k; x0, y0 = np.maximum(np.floor(o.min(0)).astype(int) - 2, 0); x1, y1 = np.ceil(o.max(0)).astype(int) + 3; x1, y1 = min(x1, s.w), min(y1, s.h)
        if x1 <= x0 or y1 <= y0: return
        im = Image.new("1", (x1 - x0, y1 - y0)); ImageDraw.Draw(im).polygon((o - (x0, y0)).ravel().tolist(), fill=1); m = np.asarray(im); d = ndi.distance_transform_edt(m); b = max(1, bev * s.k); H = np.where(d < b, np.sqrt(np.clip(1 - (1 - d / b) ** 2, 0, 1)), 1) * bev * th; H = ndi.gaussian_filter(H, .8)
        gy, gx = np.gradient(H * s.k); n = np.stack([-gx, -gy, np.ones_like(gx)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True); yy, xx = np.nonzero(m); ix = (yy + y0) * s.w + xx + x0; zz = (z + H[yy, xx]).astype(np.float32); b = zz > s.Z[ix]; ix = ix[b]; s.id += 1
        s.recp = getattr(s, 'recp', []) + [(s.id if id is None else id, np.asarray(poly, float), mat, z)]
        s.Z[ix] = zz[b]; s.N[ix] = n[yy[b], xx[b]]; s.I[ix] = s.id if id is None else id; k = NAMES.index(mat); s.M[ix] = k; s.M2[ix] = k; s.Q[ix] = 0; s.T[ix] = tone; s.S[ix] = .04 * NOI[(yy[b] * 3) % 1024, (xx[b] * 3) % 1024]

    def paint(s, line=1.35, ink=1.0, ao=.42, cast=.40, wrap=.30, key=.80, base=.08, split=True):
        """打光、上色、描线。回来的是颜色、透明、线的颜色、线的透明；cf If xf 留给 ictus 取色。"""
        h, w, k = s.h, s.w, s.k; Z = s.Z.reshape(h, w); a = Z > -1e5; f = a.astype(np.float32)
        z3, z1 = np.zeros((h // s.up, w // s.up, 3), np.float32), np.zeros((h // s.up, w // s.up), np.float32)
        if not a.any(): return (z3, z1, z3, z1) if split else (z3, z1)
        N = s.N.reshape(h, w, 3); I = s.I.reshape(h, w); M = s.M.reshape(h, w).astype(int); M2 = s.M2.reshape(h, w).astype(int); Zf = np.where(a, Z, 0)
        d = np.clip((N @ _L + wrap) / (1 + wrap), 0, 1); sp = np.clip(N @ _Hv, 0, 1) ** 22; sf = SFT[M]; x = base + key * d * (1 - .45 * np.minimum(LFT[M] / .27, 1.1)) + .12 * N[..., 2] + GLT[M] * sp + LFT[M]
        rf = np.clip(N @ np.array([.60, .62, .20], np.float32), 0, 1) ** 2; x = x + .10 * rf
        # 夹缝里暗下去
        for r, g in ((3.0 * k, .55), (9.0 * k, .45)):
            b = ndi.gaussian_filter(f, r); zb = ndi.gaussian_filter(Zf, r) / np.maximum(b, 1e-3); x = x - ao * g * np.clip((zb - Zf) / (r / k * .9), 0, 1.2) * a * sf
        # 上头的落影在下头
        sh = np.zeros((h, w), np.float32)
        for st in (2.5, 5, 9, 14, 20):
            dx, dy = int(round(.62 * st * k)), int(round(.74 * st * k))
            if dy >= h or dx >= w: break
            v = np.zeros((h, w), np.float32); v[dy:, dx:] = np.clip((np.where(a, Z, -1e6)[:h - dy, :w - dx] - Zf[dy:, dx:] - st * .62) / 3.0, 0, 1); sh = np.maximum(sh, v)
        x = x - cast * ndi.gaussian_filter(sh, 1.2 * k) * a * sf
        x = x + s.T.reshape(h, w) + s.S.reshape(h, w); q = np.clip(s.Q.reshape(h, w), 0, 1)[..., None]; c = col(M, x) * (1 - q) + col(M2, x) * q
        # 褐线：外形粗一点，里头细；亮处变细、断开
        e = np.zeros((h, w), bool); o = np.zeros((h, w), bool)
        for ax in (0, 1):
            A, B = (I[1:], I[:-1]) if ax == 0 else (I[:, 1:], I[:, :-1]); za, zb = (Z[1:], Z[:-1]) if ax == 0 else (Z[:, 1:], Z[:, :-1]); D = (A != B) | (np.abs(za - zb) > 7.0); O = (A == 0) != (B == 0)
            if ax == 0: e[1:] |= D; e[:-1] |= D; o[1:] |= O; o[:-1] |= O
            else: e[:, 1:] |= D; e[:, :-1] |= D; o[:, 1:] |= O; o[:, :-1] |= O
        yy, xx = np.mgrid[0:h, 0:w]; n2 = NO2[(yy // max(1, k)) % 1024, (xx // max(1, k)) % 1024]; xs = ndi.gaussian_filter(np.where(a, x, .5), 1.5 * k)
        wd = line * k * np.clip(1.22 - .95 * np.clip(xs, 0, 1) + .22 * n2, .18, 1.6); L = np.zeros((h, w), np.float32)
        for m_, g in ((o, 1.18), (e & ~o, .82)):
            if m_.any(): L = np.maximum(L, np.clip(wd * g * .5 + .6 - ndi.distance_transform_edt(~m_), 0, 1))
        s.cf, s.If, s.xf = c, I, x
        L = L * ink * a; ic = INKT[M] * .82 + c * .18; u = s.up; H, W = h // u, w // u
        def dn(v, m): pm = (v * m[..., None])[:H * u, :W * u].reshape(H, u, W, u, 3).mean((1, 3)); al = m[:H * u, :W * u].reshape(H, u, W, u).mean((1, 3)); return np.clip(pm / np.maximum(al, 1e-3)[..., None], 0, 1), al
        if split: return (*dn(c, f), *dn(ic, L))
        return dn(c * (1 - L[..., None]) + ic * L[..., None], f)
