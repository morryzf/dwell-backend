"""钢笔、水彩、彩铅：故事书版头的笔。

坐标按 2400×960 的横条记，下笔按 1200 宽的纸算 (Z = 2)：笔尖、水痕、纸纹都比坐标粗一倍，缩进书里才看得见。
从前往后画：item(外形) 开始画一样东西，done() 把它的地方占住，后头的自然让开。所以最前面的先画。
纸是透明的。save(base) 出 base.png (透明底) 和 base-paper.png (垫着书里的纸色，自己看用)。

    P = Page(K=1, seed=5)              # K=1 试画，K=2 成稿 (4800×1920)
    o = spl([(100, 100), (300, 60), (320, 240)], True)
    P.item(o)
    P.wash(o, hx("f9c3cc"), .9, hx("f08ba0"), ((100, 60), (320, 240)))
    P.pen(o, 1.8, closed=True)
    P.done()
    P.save("/tmp/x")
"""
import math
from contextlib import contextmanager

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi


def hx(s):
    return np.array([int(s[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255


def ss(a, b, x):
    t = np.clip((np.asarray(x, np.float32) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


PAPER = hx("fbf7ee")
# 墨：褐的，跟书里的字一家。ROSEINK 画细处，SOFT 画远的、轻的
INK, SEPIA, ROSEINK, SOFT = hx("5e4540"), hx("8a5f4e"), hx("ad6470"), hx("998584")


# ── 形：都是一串点 (n, 2)，y 朝下 ──
def A(P):
    return np.asarray(P, float)


def alen(P):
    """走到每个点有多长。"""
    return np.r_[0, np.cumsum(np.hypot(*np.diff(A(P), axis=0).T))]


def resample(P, step=2.0):
    P = A(P)
    d = alen(P)
    keep = np.r_[True, np.diff(d) > 1e-9]
    P, d = P[keep], d[keep]
    t = np.linspace(0, d[-1], max(2, int(d[-1] / step) + 1))
    return np.stack([np.interp(t, d, P[:, 0]), np.interp(t, d, P[:, 1])], 1)


def _catmull(P, closed, step):
    ends = [P[-1], P, P[0], P[1]] if closed else [2 * P[0] - P[1], P, 2 * P[-1] - P[-2]]
    ex, out = np.vstack(ends), []
    gap = lambda a, b: max(np.linalg.norm(b - a), 1e-6) ** .5
    for i in range(1, len(ex) - 2):
        p0, p1, p2, p3 = ex[i - 1:i + 3]
        t0, t1 = 0, gap(p0, p1)
        t2 = t1 + gap(p1, p2)
        t3 = t2 + gap(p2, p3)
        t = np.linspace(t1, t2, max(4, int(np.linalg.norm(p2 - p1) / step) + 2))[:-1, None]
        mix = lambda a, b, ta, tb: (tb - t) / (tb - ta) * a + (t - ta) / (tb - ta) * b
        a1, a2, a3 = mix(p0, p1, t0, t1), mix(p1, p2, t1, t2), mix(p2, p3, t2, t3)
        out.append(mix(mix(a1, a2, t0, t2), mix(a2, a3, t1, t3), t1, t2))
    out.append(P[:1] if closed else ex[-2:-1])
    return resample(np.vstack(out), step)


def spl(pts, closed=False, step=2.0):
    """过每一个点的顺滑曲线。点写 (x, y)；要一个尖角写 (x, y, 1)。"""
    c = [i for i, p in enumerate(pts) if len(p) > 2 and p[2]]
    if c and closed:
        return spl(list(pts[c[0]:]) + list(pts[:c[0]]) + [pts[c[0]]], False, step)
    if c:
        cut = [0] + [i for i in c if 0 < i < len(pts) - 1] + [len(pts) - 1]
        seg = [spl([q[:2] for q in pts[a:b + 1]], False, step) for a, b in zip(cut, cut[1:])]
        return np.vstack([s[(1 if k else 0):] for k, s in enumerate(seg)])
    P = A([q[:2] for q in pts])
    return resample(P, step) if len(P) == 2 and not closed else _catmull(P, closed, step)


def ell(cx, cy, rx, ry=None, rot=0, a0=0, a1=360, step=2.0):
    """椭圆或一段弧。角度从右边起、顺时针；a0=180, a1=360 是上半边。"""
    ry = rx if ry is None else ry
    n = max(10, int((rx + ry) * math.pi * abs(a1 - a0) / 360 / step) + 2)
    t, r = np.radians(np.linspace(a0, a1, n)), math.radians(rot)
    x, y = rx * np.cos(t), ry * np.sin(t)
    return np.stack([cx + x * math.cos(r) - y * math.sin(r), cy + x * math.sin(r) + y * math.cos(r)], 1)


def tf(P, s=1.0, rot=0, at=(0, 0), flip=False, sy=None):
    """缩、转、挪。"""
    P, r = A(P).copy(), math.radians(rot)
    P[:, 0] *= -s if flip else s
    P[:, 1] *= s if sy is None else sy
    x, y = P[:, 0], P[:, 1]
    return np.stack([x * math.cos(r) - y * math.sin(r) + at[0], x * math.sin(r) + y * math.cos(r) + at[1]], 1)


def nrm(P):
    """每一点的走向 T 和左手边 N (往右走的线，N 朝下)。"""
    T = np.gradient(A(P), axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-9
    return T, np.stack([-T[:, 1], T[:, 0]], 1)


def off(P, d):
    """往左手边平移 d (可以一点一个数)。"""
    N = nrm(P)[1]
    return A(P) + N * (np.asarray(d, float).reshape(-1, 1) if np.ndim(d) else d)


def at(P, f):
    """走到几成的那个点。"""
    d = alen(P)
    return np.array([np.interp(f * d[-1], d, P[:, 0]), np.interp(f * d[-1], d, P[:, 1])])


def sub(P, a, b):
    d = alen(P)
    m = (d >= a * d[-1]) & (d <= b * d[-1])
    return np.vstack([at(P, a), P[m], at(P, b)])


def band(P, w0, w1=None):
    """一条带子的外轮廓：左边走过去，右边走回来。w0 可以一点一个数 (收尖)。"""
    w1 = w0 if w1 is None else w1
    return np.vstack([off(P, w0), off(P, -np.asarray(w1))[::-1]])


def lobes(P, n, d, side=1, sharp=.85):
    """沿着一条线走 n 瓣荷叶边：每一瓣是圆的，瓣和瓣之间收一个尖。蕾丝、奶油、贝壳边都用它。"""
    P = resample(P, max(.4, alen(P)[-1] / n / 14))
    q = alen(P)
    h = d * (1 - np.abs(2 * ((q / q[-1] * n) % 1) - 1) ** 2.2) ** sharp
    h[-1] = 0
    return P + nrm(P)[1] * (side * h)[:, None]


class Page:
    Z = 2.0         # 坐标比纸大几倍
    LW = .92        # 线的总粗细
    PIG = .84       # 水彩的总浓淡
    M = (1.0, 0.0, 0.0)     # 此刻画的东西缩多少、挪多少，用 place 改

    def __init__(s, W=2400, H=960, K=1, seed=1):
        s.W, s.H, s.k = int(W / s.Z), int(H / s.Z), int(K * s.Z)
        s.w, s.h = s.W * s.k, s.H * s.k
        s.r = np.random.default_rng(seed)
        s.D = np.zeros((s.h, s.w, 3), np.float32)       # 水彩和彩铅，一层一层乘上去
        s.L = np.zeros((s.h, s.w, 3), np.float32)       # 线
        s.G = np.zeros((s.h, s.w), np.float32)          # 白墨
        s.occ = np.zeros((s.h, s.w), np.float32)        # 已经被前头的东西占住的地方
        s.stack, s.cm = [], None
        g = np.random.default_rng(77)
        nm = lambda z: ((z - z.mean()) / z.std()).astype(np.float32)

        def f(sx, sy=None):     # 大的水纹先在小图上算，再放大
            sy = sx if sy is None else sy
            d = max(1, int(min(sx, sy) * s.k / 3))
            z = g.standard_normal((s.h // d + 8, s.w // d + 8)).astype(np.float32)
            z = ndi.gaussian_filter(z, (sy * s.k / d, sx * s.k / d), mode="wrap")
            return nm((ndi.zoom(z, d, order=1) if d > 1 else z)[:s.h, :s.w])

        s.n1, s.n2, s.n3, s.n0 = f(46), f(15), f(5), f(1.7)
        s.fine = nm(f(.42) * .8 + f(1.0) * .5)
        s.up, s.across = nm(f(2.2, 60) + .6 * f(1.0, 26)), nm(f(70, 2.2) + .6 * f(30, 1.0))
        s.tooth = nm(-np.abs(f(1.9)) - .7 * np.abs(f(1.0)) + .35 * s.fine)
        lo = np.random.default_rng(31)
        gh, gw = int(s.H / 10) + 12, int(s.W / 10) + 12
        q = lambda sig: nm(ndi.gaussian_filter(lo.standard_normal((gh, gw)), sig / 10))
        s.wg = [(1.9 * q(60) + .7 * q(18)) for _ in range(2)]

    # ── 地方 ──
    def hand(s, P):
        """手不稳：整张纸上的线都跟着轻轻歪一点，直的不直，圆的不圆。"""
        c = np.stack([P[:, 1] / 10 + 5, P[:, 0] / 10 + 5])
        return P + np.stack([ndi.map_coordinates(g, c, order=1, mode="nearest") for g in s.wg], 1)

    @contextmanager
    def place(s, k=1.0, frm=(0, 0), to=(0, 0)):
        """缩一缩、挪个地方画：里头照原来的坐标写，frm 那一点落到 to，大小乘 k。远的东西用它，线跟着细一点。"""
        old, lw = s.M, s.LW
        s.M = (old[0] * k, old[1] + old[0] * (to[0] - k * frm[0]), old[2] + old[0] * (to[1] - k * frm[1]))
        s.LW = lw * k ** .5
        yield s
        s.M, s.LW = old, lw

    def _ls(s, P):
        """坐标换成纸上的大小，再过一遍手抖。"""
        out = []
        for p in [P] if isinstance(P, np.ndarray) else list(P):
            q = (A(p) * s.M[0] + s.M[1:]) / s.Z
            if len(q) > 1:
                out.append(s.hand(resample(q, min(4.0, max(.10, alen(q)[-1] / 30))) if len(q) < 12 else q))
        return out

    def _box(s, P, pad):
        P = np.vstack(P)
        x0, y0 = np.floor((P.min(0) - pad) * s.k).astype(int)
        x1, y1 = np.ceil((P.max(0) + pad) * s.k).astype(int)
        return max(0, x0), max(0, y0), min(s.w, x1), min(s.h, y1)

    def _fill(s, paths, b, n=3):
        x0, y0, x1, y1 = b
        im = Image.new("L", ((x1 - x0) * n, (y1 - y0) * n))
        d = ImageDraw.Draw(im)
        for P in paths:
            if len(P) > 2:
                d.polygon([((x * s.k - x0) * n, (y * s.k - y0) * n) for x, y in P], fill=255)
        return np.asarray(im, np.float32).reshape(y1 - y0, n, x1 - x0, n).mean((1, 3)) / 255

    def item(s, sil, halo=2.6, keep=True):
        """一样东西开始画。sil 是外形 (一条或几条)；halo 是离前头的东西偶尔漏多宽一条白。"""
        s.stack.append((s._ls(sil), halo, keep))
        return s

    def done(s):
        sil, _, keep = s.stack.pop()
        if keep:
            b = s._box(sil, 2)
            q = s.occ[b[1]:b[3], b[0]:b[2]]
            np.maximum(q, s._fill(sil, b), out=q)

    def within(s, path=None):
        """只在这个形状里头落笔；不给就放开。"""
        s.cm = None
        if path is not None:
            path = s._ls(path)
            b = s._box(path, 2)
            s.cm = np.zeros((s.h, s.w), np.float32)
            s.cm[b[1]:b[3], b[0]:b[2]] = s._fill(path, b)
        return s

    def _free(s, b, halo=0.0):
        """还空着的地方。漏的那条白宽窄不匀，多数地方贴着。"""
        x0, y0, x1, y1 = b
        o = s.occ[y0:y1, x0:x1]
        f = 1 - o
        if halo > 0:
            p = int(halo * s.k * 3) + 2
            X0, Y0, X1, Y1 = max(0, x0 - p), max(0, y0 - p), min(s.w, x1 + p), min(s.h, y1 + p)
            O = s.occ[Y0:Y1, X0:X1]
            if O.max() >= .01:
                d = ndi.distance_transform_edt(O < .5).astype(np.float32)
                d = d[y0 - Y0:y1 - Y0, x0 - X0:x1 - X0] / s.k
                n1, n2 = s.n1[y0:y1, x0:x1], s.n2[y0:y1, x0:x1]
                f = np.clip((d - halo * np.clip(.10 + .62 * n2 + .30 * n1, 0, 1.5)) * s.k + .5, 0, 1) * (1 - o)
        return f if s.cm is None else f * s.cm[y0:y1, x0:x1]

    def _n1(s, L, scale):
        """一条线上慢慢变的随机数。"""
        n = max(4, int(L / scale) + 4)
        v = np.convolve(np.pad(s.r.standard_normal(n), 1, mode="edge"), [.25, .5, .25], "valid")
        return lambda d: np.interp(d / scale + 1.0, np.arange(n), v)

    def _at(s, F, b):
        """同一张水纹，每次从别处取一块；不跨边，跨了会切出一道直的。"""
        h, w = b[3] - b[1], b[2] - b[0]
        oy, ox = int(s.r.integers(max(1, s.h - h + 1))), int(s.r.integers(max(1, s.w - w + 1)))
        return F[oy:oy + h, ox:ox + w]

    def _along(s, ab, X, Y):
        """从 a 走到 b 走了几成 (0→1)。"""
        (ax, ay), (bx, by) = [((p[0] * s.M[0] + s.M[1]) / s.Z, (p[1] * s.M[0] + s.M[2]) / s.Z) for p in ab]
        return np.clip(((X - ax) * (bx - ax) + (Y - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2 + 1e-6), 0, 1)

    # ── 笔 ──
    def pen(s, paths, w=1.6, col=INK, a=.86, wob=.95, closed=False, twice=0.0, taper=8.0, press=.5, free=True):
        """手里一支细笔：有轻有重，轻的地方会断；长的线常常描第二遍，两遍对不齐。
        w 粗细，wob 抖多少，twice 描第二遍的机会，taper 两头收多长。
        press 是轻重差多少：眼睛、嘴这种要紧的几笔给 .14，就不会虚。"""
        w, todo = w * s.LW, []
        for P in s._ls(paths):
            P = resample(P, min(1.5, max(.12, alen(P)[-1] / 30)))       # 小东西也要走得圆
            if len(P) < 3:
                continue
            L = alen(P)[-1]
            if closed:      # 起笔随便挑一处，收笔多走一点，接不严
                i = int(s.r.integers(len(P)))
                P = np.vstack([P[i:-1], P[:i + 1]])
                e = min(len(P) - 1, int(s.r.uniform(2, 9)))
                P = np.vstack([P, P[1:e] + s.r.normal(0, .8, 2)])
            todo.append((P, w, 1.0, wob))
            if L > 60 and s.r.random() < .35 + .5 * twice:
                for _ in range(1 + (L > 420)):
                    f0 = s.r.uniform(0, .7)
                    Q = sub(P, f0, min(1, f0 + s.r.uniform(.15, .45)))
                    todo.append((Q + s.r.normal(0, .7, 2), w * .66, .72, wob * 1.5))
        if not todo:
            return s
        b = s._box([q[0] for q in todo], w + 5)
        x0, y0, x1, y1 = b
        if x1 <= x0 or y1 <= y0:
            return s
        n, kk = 3, s.k * 3
        im = Image.new("L", ((x1 - x0) * n, (y1 - y0) * n))
        d = ImageDraw.Draw(im)
        for P, w_, o, wb in todo:
            q = alen(P)
            L = q[-1]
            big, small, pr, dk = s._n1(L, 64), s._n1(L, 13), s._n1(L, 30), s._n1(L, 85)
            P = P + nrm(P)[1] * ((wb * big(q) + wb * .36 * small(q)) * min(1.0, L / 60))[:, None]
            tp = np.minimum(1, np.minimum(q, L - q) / max(taper, .1)) if taper else np.ones(len(q))
            p_ = pr(q) * .8 + dk(q) * .7
            half = w_ * np.clip(1 + press * p_, .40, 1.62) * (.30 + .70 * np.sqrt(tp)) * .5
            al = np.clip((.80 + .26 * p_) if press > .3 else (.97 + .05 * p_), .22, 1.0) * o
            cut = (p_ < -1.62) & (L > 34)
            N, o_ = nrm(P)[1], np.array([x0, y0]) * n
            l, r = (P + N * half[:, None]) * kk - o_, (P - N * half[:, None]) * kk - o_
            for i in range(0, len(P) - 1, 4):
                j = min(len(P), i + 5)
                if not cut[i:j].all():
                    f = int(255 * al[i:j].mean())
                    d.polygon([tuple(v) for v in l[i:j]] + [tuple(v) for v in r[i:j][::-1]], fill=f, outline=f)
        m = np.asarray(im, np.float32).reshape(y1 - y0, n, x1 - x0, n).mean((1, 3)) / 255
        if free:
            m = m * s._free(b)
        u = np.clip(m / .9, 0, 1)       # 使劲的地方是实的，轻的地方才沙
        m = m * a * ss(-3.6 + 1.9 * (1 - u), -1.9 + 2.3 * (1 - u), s.fine[y0:y1, x0:x1])
        q = s.L[y0:y1, x0:x1]
        np.maximum(q, m[..., None] * -np.log(col), out=q)
        return s

    # ── 水彩 ──
    def wash(s, paths, col, a=1.0, col2=None, to=None, edge=.46, var=.34, grain=.07, rough=1.0, slip=1.0,
             halo=None, fade=None, inset=0.0, dry=0.0, soft=0.0, brush=None, bleed=None, drift=.30, bloom=None):
        """一片水。颜色不照着线填：整片会错开一点，有的边齐、有的边洇出去，边上积一道深的，里头冷暖自己会变。
        col2 是湿着混进去的第二个颜色，to=(从哪儿, 到哪儿)；不给 to 就随水走 (小东西会整块偏到一边)。
        slip 错开多少，rough 边多毛，bleed 洇多远，inset 往里缩一点露白，edge 边上那道深的，var 深浅变多少，
        drift 冷暖变多少，bloom 返几处水，fade=(从哪儿, 淡到哪儿)，brush="up"/"across" 看得见刷子的丝，
        dry 干笔飞白，soft 整片化开 (像喷枪，少用)。"""
        P0 = s._ls(paths)
        if not P0:
            return s
        ext = np.vstack(P0)
        size = float(np.ptp(ext, axis=0).max())
        sm = min(1.0, size / 70)        # 小东西什么都轻一点
        bl = 0 if soft else 3.6 * sm ** 1.4 if bleed is None else bleed
        sh = s.r.normal(0, 1, 2) * slip * 1.7 * sm
        out = []
        for P in P0:
            P = resample(P, 3.0 if size > 30 else max(.12, min(1.0, size / 14)))
            q = alen(P)
            f, g = s._n1(q[-1], 58), s._n1(q[-1], 14)
            out.append(P + nrm(P)[1] * (rough * sm * (1.5 * f(q) + .55 * g(q)))[:, None] + sh)
        b = s._box(out, 5 + bl * 2.2 + soft * 3)
        x0, y0, x1, y1 = b
        if x1 <= x0 or y1 <= y0:
            return s
        m0 = s._fill(out, b, 2)
        n1, n2, n3, t = [z[y0:y1, x0:x1] for z in (s.n1, s.n2, s.n3, s.tooth)]
        hard = np.pad(m0 > .5, 1)       # d：离边多远，里头是正的
        d = (ndi.distance_transform_edt(hard) - ndi.distance_transform_edt(~hard))[1:-1, 1:-1].astype(np.float32)
        d = (d + (m0 - .5)) / s.k - inset * np.clip(.6 + .8 * s._at(s.n2, b), 0, 2.4)
        if soft:
            m, run = ndi.gaussian_filter(m0, soft * s.k), np.zeros_like(m0)
        else:                           # run：这一带洇不洇；好几遍错开的边叠在一起，就是洇开的样子
            run = bl * ss(.35, 1.7, s._at(s.n2, b) * .7 + s._at(s.n1, b) * .6)
            m, k = np.zeros_like(m0), max(3, int(3 + 7 * sm))
            for _ in range(k):
                e = run * (.9 * s._at(s.n3, b) + .35) + (.35 * sm + .15) * s._at(s.n0, b)
                m += np.clip((d + e) * s.k + .5, 0, 1)
            m /= k
        dd, crisp = np.maximum(d, 0), 1 - ss(.4, 2.6, run)
        v = np.exp(var * (.86 * n1 + .24 * s._at(s.n2, b)))
        v = v * (1 + (0 if soft else edge * 1.25) * np.exp(-dd / 1.15) * crisp
                 - .13 * np.exp(-((dd - 6) / 4.5) ** 2) * sm)
        Y, X = np.mgrid[y0:y1, x0:x1].astype(np.float32) / s.k
        v = v * (1 + .16 * sm * np.clip((Y - ext[:, 1].mean()) / (np.ptp(ext[:, 1]) + 1), -.6, .6))     # 水往下沉
        if brush:
            v = v * np.exp(.24 * (s.up if brush == "up" else s.across)[y0:y1, x0:x1])
        if (bloom is None and size > 90 and not soft) or bloom:
            for _ in range(int(s.r.integers(0, 3)) if bloom is None else bloom):    # 返水：水推开颜料，外头一圈毛边
                for _t in range(12):
                    cx, cy = s.r.uniform(x0, x1) / s.k, s.r.uniform(y0, y1) / s.k
                    iy, ix = max(0, int(cy * s.k - y0)), max(0, int(cx * s.k - x0))
                    if m0[min(m0.shape[0] - 1, iy), min(m0.shape[1] - 1, ix)] > .5:
                        break
                R = s.r.uniform(.10, .24) * min(size, 260)
                rr = np.hypot(X - cx, Y - cy) * (1 + .20 * s._at(s.n2, b) + .10 * s._at(s.n3, b))
                ring = np.exp(-((rr - R) / (1.5 + .010 * R)) ** 2) * ss(-.9, .5, n2)
                v = v * (1 - .34 * ss(R, R * .72, rr)) * (1 + .42 * ring)
        v = v * np.clip(1 + grain * t * (1.3 - .5 * crisp), .35, 1.7)
        if dry:
            m = m * ss(-.2, .5, t * .5 + n3 * .35 + (1 - dry) * 1.6 - .4)
        if fade is not None:
            v = v * (1 - ss(.05, 1, s._along(fade, X, Y) + .12 * n2))
        L_ = lambda c: -np.log(np.clip(c, .02, 1))[None, None]
        ln = L_(col) * np.ones((1, 1, 1), np.float32)
        if col2 is not None:
            u = ss(.1, .9, s._along(to, X, Y) + .26 * n1 + .14 * n2) if to is not None else ss(-.9, .9, n1 * .8 + n2 * .5)
            ln = ln * (1 - u[..., None]) + L_(col2) * u[..., None]
        if drift and size > 24:
            w1, w2 = s._at(s.n1, b), s._at(s.n2, b)
            mean = ln.mean(-1, keepdims=True)
            warm, cool = np.array([.35, 1.05, 1.60], np.float32), np.array([1.15, 1.35, .50], np.float32)
            q = (drift * np.clip(.5 * w1 + .6 * w2, -1.4, 1.4))[..., None]
            ln = ln * (1 - np.abs(q) * .6) + mean * (np.maximum(q, 0) * warm + np.maximum(-q, 0) * cool) * .6
        h = s.stack[-1][1] if halo is None and s.stack else (halo or 0)
        s.D[y0:y1, x0:x1] += (m * s._free(b, h) * v * a * s.PIG)[..., None] * ln
        return s

    # ── 彩铅 ──
    def pencil(s, paths, col, ang=60, gap=3.3, wid=2.0, a=.7, ln=(26, 70), curve=.06, fade=None, jit=6,
               halo=None, tooth=1.0, inset=1.0):
        """顺着一个方向排的彩铅，压在水彩上头，暗的那一边用。ang 是线走的方向 (度，0 往右)；ln 每一笔多长。"""
        paths = s._ls(paths)
        b = s._box(paths, 2)
        x0, y0, x1, y1 = b
        if x1 <= x0 or y1 <= y0:
            return s
        m, n = s._fill(paths, b, 2), 2
        ims = [Image.new("L", ((x1 - x0) * n, (y1 - y0) * n)) for _ in range(2)]
        ds = [ImageDraw.Draw(im) for im in ims]
        t = math.radians(ang)
        u, v = np.array([math.cos(t), math.sin(t)]), np.array([-math.sin(t), math.cos(t)])
        c = np.array([(x0 + x1) / 2, (y0 + y1) / 2]) / s.k
        R, k, o = math.hypot(x1 - x0, y1 - y0) / 2 / s.k, s.k * n, np.array([x0, y0]) * n
        i, q, g = 0, -R, np.linspace(0, 1, 7)
        while q < R:
            p = -R + s.r.uniform(-30, 0)
            while p < R:
                L = s.r.uniform(*ln)
                bow = curve * L * (g * (1 - g) * 4) * s.r.uniform(.4, 1.2)
                Q = c + np.outer(p + g * L, u) + np.outer(q + s.r.normal(0, gap * .22) + bow + g * s.r.normal(0, 1.2), v)
                w = np.outer(wid * .5 * s.r.uniform(.7, 1.25) * np.array([.5, .9, 1, 1, .95, .8, .35]), v)
                l, r = (Q + w) * k - o, (Q - w) * k - o
                ds[i % 2].polygon([tuple(z) for z in l] + [tuple(z) for z in r[::-1]], fill=int(255 * s.r.uniform(.62, 1)))
                i += 1
                p += L * s.r.uniform(.86, 1.04) + s.r.uniform(-jit, jit) * .5
            q += gap * s.r.uniform(.8, 1.2)
        z = sum(np.asarray(j, np.float32).reshape(y1 - y0, n, x1 - x0, n).mean((1, 3)) / 255 for j in ims)
        z = np.minimum(z, 1.25) * ss(-1.25, .95, s.fine[y0:y1, x0:x1] * tooth + .18)
        h = s.stack[-1][1] if halo is None and s.stack else (halo or 0)
        if inset:
            d = ndi.distance_transform_edt(np.pad(m > .5, 1))[1:-1, 1:-1].astype(np.float32) / s.k
            m = m * np.clip((d - inset * np.clip(.6 + .9 * s.n3[y0:y1, x0:x1], 0, 2.4)) * s.k + .5, 0, 1)
        if fade is not None:
            Y, X = np.mgrid[y0:y1, x0:x1].astype(np.float32) / s.k
            m = m * (1 - ss(0, 1, s._along(fade, X, Y) + .12 * s.n2[y0:y1, x0:x1]))
        s.D[y0:y1, x0:x1] += (z * m * s._free(b, h * .7) * a)[..., None] * -np.log(np.clip(col, .02, 1))
        return s

    def white(s, paths, a=.95, over=False):
        """白墨点的亮：奶油上的一点、身上的斑。over 是点在已经画好的东西上头。"""
        paths = s._ls(paths)
        b = s._box(paths, 2)
        if b[2] > b[0] and b[3] > b[1]:
            q = s.G[b[1]:b[3], b[0]:b[2]]
            np.maximum(q, s._fill(paths, b) * a * (1 if over else s._free(b)), out=q)
        return s

    # ── 出图 ──
    def render(s):
        g = s.G[..., None]
        return np.exp(-(s.D + s.L)) * (1 - g) + np.array([1, .995, .985], np.float32) * g

    def save(s, base):
        T = s.render()
        im = PAPER * T
        Image.fromarray((np.clip(im, 0, 1) * 255 + .5).astype(np.uint8)).save(base + "-paper.png")
        al = np.maximum(np.clip(1 - T.min(-1, keepdims=True), 0, 1), s.G[..., None])
        c = np.clip((im - PAPER * (1 - al)) / np.maximum(al, 2e-3), 0, 1)
        Image.fromarray((np.clip(np.concatenate([c, al], 2), 0, 1) * 255 + .5).astype(np.uint8), "RGBA").save(base + ".png")
        return im
