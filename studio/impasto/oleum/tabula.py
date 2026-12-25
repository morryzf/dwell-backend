"""一整幅的景：先拼一张底稿 (每一点什么颜色、笔往哪边走)，再一层一层落笔，大的先，小的后。

    T, TH = np.zeros((H, W, 3)), np.zeros((H, W))        # 颜色 0–255，走向弧度
    S = pictura(T, TH, mask, R=17, L=150, z=-900)         # 照底稿落笔；R L 可以是一张图 (近大远小)
    al, C, th = nubes(puffs, base)                        # 一堆云：透明、颜色、走向
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from massa import *

YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)
rgb = lambda c: np.array([int(c[i:i + 2], 16) for i in (0, 2, 4)], np.float32)


def grada(stops, t):
    """一串 (位置, 颜色)，t 在哪儿取哪儿的颜色。也可以只写 "暗 … 亮" 一串，匀着分。"""
    if isinstance(stops, str): q = stops.split(); stops = [(i / max(1, len(q) - 1), c) for i, c in enumerate(q)]
    a = np.array([s[0] for s in stops], np.float32); C = np.stack([rgb(s[1]) for s in stops]); return np.stack([np.interp(t, a, C[:, k]) for k in range(3)], -1).astype(np.float32)


def strepitus(sx, sy, seed):
    """一张软软的噪，横着 sx 竖着 sy 那么大一团，标准差 1。"""
    q = max(1, int(min(sx, sy) / 2.5)); g = np.random.default_rng(seed); a = ndi.gaussian_filter(g.standard_normal((H // q + 3, W // q + 3)).astype(np.float32), (sy / q, sx / q)); a = np.asarray(Image.fromarray(a).resize(((W // q + 3) * q, (H // q + 3) * q), Image.BICUBIC))[:H, :W]; return (a - a.mean()) / a.std()


def misce(T, C, al): return T * (1 - al[..., None]) + C * al[..., None]


def cumulus(big, g, n=8, k=(.34, .56), dep=2, up=(-165, -15)):
    """几个大圆，边上长出小圆，小圆再长小圆：一堆云的形。big [(x, y, r)]。"""
    out = [(*b, 0.0) for b in big]; cur = list(big)
    for d in range(dep):
        nx = []
        for x, y, r in cur:
            for a in np.radians(np.linspace(*up, n) + g.normal(0, 9, n)):
                r2 = r * g.uniform(*k); nx.append((x + math.cos(a) * r * g.uniform(.72, .98), y + math.sin(a) * r * g.uniform(.66, .92), r2)); out.append((*nx[-1], r * .30 * g.uniform(.4, 1)))
        cur = [nx[i] for i in g.permutation(len(nx))[: int(len(nx) * .55)]]; n = max(4, n - 2)
    return np.array(out)


def nubes(P, base, ramp, fade=70, q=2, L=(-.62, -.62, .48), hz=0.0):
    """P (n, 4) 圆的 x y r 垫高。光从左上来；base 这一堆底下化进雾里的地方。"""
    h, w = H // q, W // q; E_ = np.zeros((h, w), np.float32); kk = 9.0; yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) * q; dn = lambda a: a[: h * q, : w * q][::q, ::q]; xo, yo = xx, yy; xx = xx + 9 * dn(strepitus(34, 30, 71)) + 4 * dn(strepitus(10, 9, 72)); yy = yy + 7 * dn(strepitus(34, 30, 73)) + 3.5 * dn(strepitus(10, 9, 74))
    for x, y, r, o in P:
        a, b, c, d = max(0, int((y - r - 34) / q)), min(h, int((y + r + 34) / q) + 2), max(0, int((x - r - 44) / q)), min(w, int((x + r + 44) / q) + 2)
        if a >= b or c >= d: continue
        s = r * r - (xx[a:b, c:d] - x) ** 2 - (yy[a:b, c:d] - y) ** 2; z = np.where(s > 0, np.sqrt(np.clip(s, 0, None)) + o, -1e3); E_[a:b, c:d] += np.where(s > 0, np.exp(np.clip(z, 0, 400) / kk - 20), 0)
    yy = yo; Z = np.where(E_ > 0, kk * (np.log(np.maximum(E_, 1e-30)) + 20), -1e3); m = Z > -1e2; f = m.astype(np.float32); G_ = ndi.gaussian_filter; Zf = np.where(m, Z, 0); Zs = G_(Zf, 3.0) / np.maximum(G_(f, 3.0), .05); gy, gx = np.gradient(Zs, q); n = np.stack([-gx, -gy, np.ones_like(gx) * .8], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True); l = np.array(L) / np.linalg.norm(L); x = np.clip(n @ l, 0, 1); zb = G_(Zf, 14) / np.maximum(G_(f, 14), .05); x = x * .82 + .10 + .30 * np.clip((Zs - zb) / 40, -.8, .5); x = x - .22 * np.clip((yy - (base - 170)) / 170, 0, 1) + hz; al = G_(f, 1.0) * np.clip((base - yy) / fade, 0, 1); Zw = G_(Zf, 5); ty, tx = np.gradient(Zw); th = np.arctan2(tx, -ty)
    up = lambda a: np.asarray(Image.fromarray(a.astype(np.float32)).resize((W, H), Image.BILINEAR)); c2, s2 = up(np.cos(2 * th)), up(np.sin(2 * th)); x = np.clip(up(x), 0, 1); return np.clip(up(al), 0, 1), grada(ramp, x), .5 * np.arctan2(s2, c2), x


def pictura(T, TH, mask, R, L, cover=1.7, z=0.0, seed=1, hue=4.0, val=.03, thr=70, m=9, w=None, g_=.30, d_=.06, l=.9, a=1.0, twin=.30, stop=True, sway=.0, t_=0.0, ids=None, db=None):
    """照底稿落一层笔。R 半宽，L 一笔多长 (数或一张图)；w 哪儿多落 (0–1 的图)；颜色差过 thr 就停笔。"""
    g = np.random.default_rng(seed); h, w_ = mask.shape; Rm = np.broadcast_to(np.asarray(R, np.float32), (h, w_)); Lm = np.broadcast_to(np.asarray(L, np.float32), (h, w_)); dn = mask / (2 * Rm * Lm) * cover; dn = dn if w is None else dn * w; pk = float(dn.max()); N = int(pk * h * w_); i = np.arange(N); u = np.stack([(.5 + i * .7548776662466927) % 1 * w_, (.5 + i * .5698402909980532) % 1 * h], 1) + g.normal(0, 3, (N, 2)); u = np.clip(u, 0, [w_ - 1, h - 1]); ix = u.astype(int); u = u[g.random(N) < dn[ix[:, 1], ix[:, 0]] / pk]; n = len(u); at_ = lambda A, p: A[np.clip(p[:, 1].astype(int), 0, h - 1), np.clip(p[:, 0].astype(int), 0, w_ - 1)]
    r0 = at_(Rm, u) * g.uniform(.78, 1.22, n)
    if db is not None:                                      # 挨着边的笔收细，别画出去；太细的留给下一层
        d0 = at_(db, u); k_ = d0 * 1.08 + .7; kp = k_ > r0 * .42; u, r0, k_ = u[kp], r0[kp], k_[kp]; r0 = np.minimum(r0, k_); n = len(u)
    hf = (m - 1) // 2; st = (at_(Lm, u) * g.uniform(.65, 1.3, n) / (m - 1))[:, None]; P = np.zeros((n, m, 2)); P[:, hf] = u; c0 = at_(T, u); i0 = None if ids is None else at_(ids, u); ok = np.ones((n, m), bool); C = np.zeros((n, m, 3)); C[:, hf] = c0; off = g.normal(0, sway, n)
    for sg in (1, -1):
        q = u.copy(); pv = None; al = np.ones(n, bool)
        for k in range(1, hf + 1):
            th = at_(TH, q) + off; v = np.stack([np.cos(th), np.sin(th)], 1) * sg; pv = v if pv is None else pv; fl = (v * pv).sum(1) < 0; v[fl] *= -1; pv = v; q = q + v * st; c = at_(T, q); ins = (q[:, 0] > -30) & (q[:, 0] < w_ + 30) & (q[:, 1] > -30) & (q[:, 1] < h + 30)
            if ids is not None: al = al & (at_(ids, q) == i0)
            if db is not None: al = al & (at_(db, q) > r0 * .66 - .5)
            if stop: al = al & ins & (np.abs(c - c0).sum(1) < thr) & (at_(mask, q) > .25)
            P[:, hf + sg * k] = q; ok[:, hf + sg * k] = al; C[:, hf + sg * k] = c
    r = r0; wt = ok * np.exp(-((np.arange(m) - hf) / (hf + .01)) ** 2); c = (C * wt[..., None]).sum(1) / wt.sum(1)[:, None]; c = c * (1 + g.normal(0, val, n))[:, None] + g.normal(0, hue, (n, 3)) * [1, .7, 1.1]; out = []; tw = g.random(n) < twin; e = g.normal(0, hue * 1.3, (n, 3)); zz = z + g.random(n) * .9
    for j in range(n):
        p = P[j][ok[j]]
        if len(p) < 2: d = P[j][hf + 1] - P[j][hf]; p = np.array([P[j][hf] - d * .4, P[j][hf] + d * .4])
        out.append(dict(p=p.round(1).tolist(), r=round(float(r[j]), 2), c=np.clip(c[j], 0, 255).round().tolist(), c2=np.clip(c[j] + e[j], 0, 255).round().tolist() if tw[j] else None, z=float(zz[j]), l=l, m="tab", g=g_, d=d_, a=a, t=t_))
    return out
