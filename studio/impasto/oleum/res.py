"""现成的东西：钥匙花、钥匙、长叶、缎带和蝴蝶结、缎子、珠子、贝壳、莨苕叶、一圈花纹。都画在 Forma 上。

    umbel(F, (x, y, 0), FL, Lf, seed, skip=, buds=)      # 一簇钥匙花，skip 空出来挂别的
    clavis(F, 9, (x, y), 6.0, -60, "gold")                # 钥匙，0 到 10 十一种头
    folium(F, 脊, 半宽, z)                                 # 长叶
    vitta(F, 点, 宽, 每处拧几度, notch=.1)                 # 缎带，边走边拧，梢上剪燕尾
    ansa / nodus                                          # 蝴蝶结的耳朵、中间的结
    lamina(F, 点, 半宽, 层, tw=.6)                         # 芦苇那样的长叶，tw 处拧一下翻出背面；后头要 cuspides(M) 收梢
    M = Manus(5); M(点, 半宽, "颜色", 层)                  # 不靠曲面、另外落的笔；M.S 交给 pinge 的 extra
    arundo(M, 秆, 穗轴, 最长一绺, 层)                      # 一枝让风吹歪的芦苇
    limbus(F, P, 半宽, 层) / aurum(M)                      # 长的直边：金线脚，一段一段接
    facies(M, A, B, 颜色, 层)                              # 切面的一小面，从 A 边到 B 边并排几笔
    lapillus(M, 点, 半径, 颜色, 层)                        # 一颗圆的小石头、小珠子
"""
import json
import os

from forma import *

materia("crease", "3a5560 3a5560 405c67 46626d 4c6973 52707a 587781")


def frame3(a):
    a = np.asarray(a, float); a = a / np.linalg.norm(a); b = np.cross(a, [0, 0, 1.0]); n = np.linalg.norm(b); b = b / n if n > .2 else np.array([1.0, 0, 0]); c = np.cross(a, b); return a, b, c / np.linalg.norm(c)


def cowslip(F, o, a, L, g, open_=1.0, roll=0.0):
    """一朵：淡绿的灯笼筒，里头伸出黄的小盏，五瓣，瓣根一点橙。o 挂的地方，a 朝哪儿垂。"""
    a, b, c = frame3(a); o = np.asarray(o, float); at3 = lambda t, r, th: o + a * (t * L)[..., None] + (b * np.cos(th)[..., None] + c * np.sin(th)[..., None]) * (r * L)[..., None]
    th = np.linspace(0, 2 * np.pi, 81) + roll; s_ = np.linspace(0, 1, 30); S, T = np.meshgrid(s_, th, indexing="ij"); tri = np.abs(((T - roll) * 5 / (2 * np.pi)) % 1 - .5) * 2; tm = .545 + .125 * tri ** 1.2; t = S * tm
    r = np.interp(t, [0, .03, .09, .18, .30, .42, .54, .68], [.030, .075, .128, .168, .184, .176, .160, .172]); rb = np.exp(-((1 - tri) / .24) ** 2); r = r * (1 + .10 * rb - .05 * (1 - rb))
    r = r * (1 + .05 * rb); F.patch(at3(t, r, T), "calyx", "rib", q=.95 * rb + .5 * np.clip(1 - S * 4, 0, 1), tone=-.12 * np.clip(1 - S * 5, 0, 1) - .24 * rb - .07 + .06 * S, grain=(2.0, 40), ga=.03)
    # 筒
    t = np.linspace(.50, .74, 8); T2, TH = np.meshgrid(t, np.linspace(0, 2 * np.pi, 33), indexing="ij"); F.patch(at3(T2, np.interp(T2, [.5, .74], [.105, .125]), TH), "petal", tone=np.full(T2.shape, -.12))
    R = .345 + .075 * open_; r0 = .115; dl = math.radians(37); s_ = np.linspace(0, 1, 26); v = np.linspace(-1, 1, 23); S, V = np.meshgrid(s_, v, indexing="ij")
    for i in range(5):
        jr, jt = g.uniform(.93, 1.07), g.uniform(-.02, .02); tip = 1 - .15 * np.exp(-(V / .20) ** 2) - .24 * np.abs(V) ** 2.8; r = r0 + (R * jr - r0) * S * tip
        ang = roll + 2 * np.pi * (i + .5) / 5 + V * dl * (.70 + .32 * np.minimum(1, S * 1.6)); t = .70 + jt * S + (.235 - .075 * open_) * S ** .85 + .045 * V ** 2 * S - .02 * S ** 3 + .012 * np.sin(V * 7 + i) * S
        sp = np.exp(-((S - .20) / .17) ** 2 - (V / .42) ** 2); P = at3(t, r, ang); P[..., 2] += .35 * (i % 2)
        F.patch(P, "petal", "spot", q=np.clip(1.15 * sp, 0, 1), tone=.10 * S - .14 * np.exp(-(V / .07) ** 2) * (1 - S) - .10 * np.clip(1 - S * 3, 0, 1), grain=(2.2, 34), ga=.05, rim=((1.0, .965, .76), .42, 4.8))
    q = np.linspace(0, 1, 6); Q, TH = np.meshgrid(q, np.linspace(0, 2 * np.pi, 25), indexing="ij"); F.patch(at3(np.full(Q.shape, .705), Q * r0 * 1.05, TH), "spot", tone=np.full(Q.shape, -.06))


def bend3(p, d0, d1, L, n=26):
    """一根细梗：起头朝 d0，末了朝 d1。"""
    t = np.linspace(0, 1, n)[:, None]; w = t * t * (3 - 2 * t); d = np.asarray(d0, float) / np.linalg.norm(d0) * (1 - w) + np.asarray(d1, float) / np.linalg.norm(d1) * w; d /= np.linalg.norm(d, axis=1, keepdims=True); return np.asarray(p, float) + np.vstack([[0, 0, 0], np.cumsum((d[1:] + d[:-1]) / 2, 0) * L / (n - 1)])


def umbel(F, hub, fl, Lf=100, seed=0, r=2.3, skip=(), buds=()):
    """一簇。fl 每朵 (梗起头几度, 梗多长, 垂向几度, 朝人几分, z)；度数 0 朝右，90 朝下。skip 里的只画梗，留着挂钥匙，回它们的梗头。"""
    g = np.random.default_rng(seed); ends = {}
    hub = np.asarray(hub, float)
    for i, (a0, ln, a1, toward, z) in sorted(enumerate(fl), key=lambda q: q[1][4]):
        d0 = np.array([math.cos(math.radians(a0)), math.sin(math.radians(a0)), z / 60]); d1 = np.array([math.cos(math.radians(a1)), math.sin(math.radians(a1)), toward]); p = hub + [0, 0, 0]; C = bend3(p, d0, d1, ln)
        F.tube(C, [r * 1.15, r, r * .95, r * 1.05], "stem", tone=np.full((len(C), 9), .04)); e = C[-1]
        if i in skip: ends[i] = (e, d1); continue
        (gemma(F, e, d1, Lf * .78, g) if i in buds else cowslip(F, e, d1, Lf * g.uniform(.94, 1.06), g, open_=g.uniform(.55, 1.15), roll=g.uniform(0, 1.2)))
    return ends


def gemma(F, o, a, L, g):
    """没开的苞：只有绿筒，尖上露一点黄。"""
    a, b, c = frame3(a); o = np.asarray(o, float); th = np.linspace(0, 2 * np.pi, 61); s_ = np.linspace(0, 1, 26); S, T = np.meshgrid(s_, th, indexing="ij"); r = np.interp(S, [0, .06, .2, .45, .7, .88, 1], [.03, .09, .15, .165, .12, .06, .005]); rb = np.exp(-((1 - np.abs(((T * 5 / (2 * np.pi)) % 1) - .5) * 2) / .26) ** 2); r = r * (1 + .10 * rb)
    P = o + a * (S * .72 * L)[..., None] + (b * np.cos(T)[..., None] + c * np.sin(T)[..., None]) * (r * L)[..., None]; F.patch(P, "calyx", "rib", q=.9 * rb + .5 * np.clip(1 - S * 4, 0, 1), tone=.04 * S - .22 * rb - .06, grain=(2, 40), ga=.045)
    P = o + a * ((.52 + .30 * S) * L)[..., None] + (b * np.cos(T)[..., None] + c * np.sin(T)[..., None]) * (np.interp(S, [0, .3, .7, 1], [.03, .075, .055, .002]) * L)[..., None]; F.patch(P, "petal", tone=np.full(S.shape, -.04))



KEYS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "claves.json")))["keys"]


def clavis(F, kind, o, sc=1.0, rot=0.0, mat="gold", z=30, th=1.25, squash=1.0):
    """一把钥匙，头挂在 o。rot 转几度。"""
    J = KEYS[kind]; a = math.radians(rot); R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]]); X = lambda p: (np.asarray(p, float) * [squash, 1]) @ R.T * sc + np.asarray(o, float)[:2]
    for c, w in J["parts"]:
        if w is None: F.plate(X(c), z - 1, 1.1 * sc, mat, tone=-.20)
    for c, w in J["parts"]:
        if w is not None:
            p = resample(X(c), 1.2); F.tube(p, np.asarray(w, float) * sc * th, mat, z=z, grain=(5, 2))
    for y, q in J["knobs"]:
        t = np.linspace(-1, 1, 11); F.tube(X([(q * v * .85, y) for v in t]), [sc * q * th * f for f in (.7, 1.45, 1.75, 1.45, .7)], mat, z=z + 1)


def folium(F, spine, wd, z=0, seed=0, curl=.5, mat="leaf", mat2="vein", nv=11, bend=0.0):
    """一片长叶：脊顺着 spine，半宽 wd，边上细细的波，两边的筋斜着走，叶面皱。"""
    P = resample(spine, 3.0); n = len(P); t = np.linspace(0, 1, n); w = np.interp(t, np.linspace(0, 1, len(wd)), wd); w = ndi.gaussian_filter1d(w, 3); N = nrm(P)[1]; v = np.linspace(-1, 1, 41); T, V = np.meshgrid(t, v, indexing="ij"); g = np.random.default_rng(seed)
    al = np.abs(V); ph = (T * nv - al * .85) * 2 * np.pi; w2 = w[:, None] * (1 + .022 * np.sin(ph * 1.0 + .8) * al ** 2 + .010 * np.sin(ph * 3 + seed) * al ** 3); O = np.zeros((n, 41, 3)); O[..., :2] = P[:, None] + N[:, None] * (V * w2)[..., None]
    O[..., 2] = z - curl * w[:, None] * al ** 1.7 * (1 + bend * V) + w[:, None] * (.055 * np.sin(ph) * np.sin(np.pi * np.clip(al, 0, 1)) ** .7 + .10 * np.exp(-(al / .10) ** 2)) + 6 * np.sin(T * 7 + seed)
    ve = np.exp(-(((T * nv - al * .85) % 1 - .5) / .085) ** 2) * (1 - al ** 3); mid = np.exp(-(al / (.055 * (1.25 - T))) ** 2)
    F.patch(O, mat, mat2, q=np.clip(.75 * mid + .55 * ve, 0, 1), tone=.10 * mid + .05 * ve - .05 * (al > .97), grain=(3, 16), ga=.05)


def pleat(ph):
    """一道一道的褶：慢慢起来，快快落下。"""
    f = ph % 1.0; return np.where(f < .64, .5 - .5 * np.cos(np.pi * f / .64), .5 + .5 * np.cos(np.pi * (f - .64) / .36))


def pannus(F, top, bot, n=(4.2, 4.2), amp=20, z=0, seed=0, mat="rose", twist=(0,), hem="b", turn=None, ink=True, broc=0, lift=0.0):
    """一匹缎子，从一头走到另一头。top bot 两条边 (点数随便)，n 几道褶 (顺着走几个数)，turn [(s0, s1, 几成)] 上边翻过来露出里子。"""
    m = 900; A = lambda P: resample(P, alen(P)[-1] / (m - 1) * .99999)[:m]; T_, B_ = A(top), A(bot); m = min(len(T_), len(B_)); T_, B_ = T_[:m], B_[:m]; s = np.linspace(0, 1, m); v = np.linspace(0, 1, 121); S, V = np.meshgrid(s, v, indexing="ij"); g = np.random.default_rng(seed); W = np.linalg.norm(B_ - T_, axis=1)[:, None]
    vw = V + .055 * np.sin(2 * np.pi * (V * 1.2 + S * 1.3 + g.random())) * np.sin(np.pi * V) + .035 * np.sin(2 * np.pi * (V * 2.3 - S * 2.9 + g.random())) * np.sin(np.pi * V); nf = np.interp(s, np.linspace(0, 1, len(n)), n)[:, None]
    dr = np.interp(s, np.linspace(0, 1, 7), np.cumsum(g.normal(0, .16, 7)))[:, None]; ph = nf * vw + dr; hh = pleat(ph); am = .55 + .45 * np.sin(2 * np.pi * (np.floor(ph) * .37 + S * 1.7 + g.random())); h2 = pleat(ph * 2.3 + .4) * .16
    tw = np.interp(s, np.linspace(0, 1, len(twist)), twist)[:, None]; k = np.clip(W / nf / 40, .40, 2.3); Z = z + amp * k * (hh * am + h2) + tw * W * (V - .5)
    O = np.zeros((m, 121, 3)); O[..., :2] = T_[:, None] * (1 - V[..., None]) + B_[:, None] * V[..., None]; Nn = nrm((T_ + B_) / 2)[1]; ed = 5.0 * np.sin(ph * 2 * np.pi)[..., None] * (np.abs(V - .5) * 2)[..., None] ** 6; O[..., :2] += Nn[:, None] * ed; O[..., 2] = Z
    q = np.zeros_like(V); L = alen((T_ + B_) / 2)[:, None]
    if hem:
        e = (1 - V if hem == "b" else V) * W; q = np.maximum(ss(5.5, 6.5, e) * (1 - ss(8.6, 9.6, e)), ss(27, 28, e) * (1 - ss(29.4, 30.4, e))); c = (L / 24) % 1 - .5; ey = (e - 18) / 24; rr = np.hypot(c, ey); th = np.arctan2(ey, c); q = np.maximum(q, (rr < .26 * (.70 + .30 * np.cos(5 * th))) * .9 * (W > 60))
    if broc:
        cx, cy = L / broc, V * W / (broc * .82); ro = np.floor(cy); cx = cx + .5 * (ro % 2); a_, b_ = (cx % 1) - .5, (cy % 1) - .5; r_ = np.hypot(a_, b_); t_ = np.arctan2(b_, a_); ma = r_ < .17 * (.66 + .34 * np.cos(5 * t_)); ma = ma | ((np.hypot(np.abs(a_) - .34, b_ - .02) < .032)); q = np.maximum(q, ma * .72)
    fr = ph % 1.0; cr = np.exp(-(np.minimum(fr, 1 - fr) / .045) ** 2) * am; tone = lift - .09 * cr - .05 * ss(.0, .06, .06 - np.minimum(V, 1 - V))
    F.patch(O, mat, "gold", q=q, tone=tone, grain=(9, 15), ga=.032)
    if ink:                                   # 褶缝里走几笔细线，两头收
        for i in range(int(np.floor(ph.min())), int(np.ceil(ph.max())) + 1):
            d = np.abs(ph - i); j = d.argmin(1); ok = (d[np.arange(m), j] < .06) & (j > 4) & (j < 116); lab, c = ndi.label(ok)
            for l in range(1, c + 1):
                I = np.nonzero(lab == l)[0]
                if len(I) < 60: continue
                a, b = sorted(g.uniform(0, 1, 2)); a, b = a * .35, .62 + b * .38; I = I[int(a * len(I)):int(b * len(I))]
                if len(I) > 30: F.tube(O[I[::3], j[I[::3]]] + [0, 0, .8], .9, "crease", tip=(.4, .5))
    for t0, t1, fr_ in (turn or []):          # 上边卷下来的一条里子：宽窄不匀，褶是斜的
        a, b = int(t0 * m), int(t1 * m); u = np.linspace(0, 1, b - a); f = fr_ * np.sin(np.pi * u ** .9) ** .7 * (1 + .30 * np.sin(2 * np.pi * (1.6 * u + .15)) + .16 * np.sin(2 * np.pi * (3.4 * u + .6))); v = np.linspace(0, 1, 81); U, V2 = np.meshgrid(u, v, indexing="ij"); Tt, Bt = T_[a:b], B_[a:b]; M = Tt + (Bt - Tt) * f[:, None]; nn = Nn[a:b]; sg = np.sign(((Bt - Tt) * nn).sum(1).mean())
        T3 = Tt - nn * sg * (5 * np.sin(np.pi * u))[:, None]; w = np.linalg.norm(M - T3, axis=1)[:, None]; dg = U * (b - a) / m * 17 + V2 * .85 + .16 * np.sin(U * 17) + .10 * np.sin(U * 41); hm = 3.2 * np.sin(dg * 2 * np.pi) * V2 ** 2; Q = np.zeros((b - a, 81, 3)); Q[..., :2] = T3[:, None] * (1 - V2[..., None]) + M[:, None] * V2[..., None] + nn[:, None] * (sg * hm)[..., None]
        Q[..., 2] = z + amp * 1.3 + w * .42 * np.sqrt(np.clip(1 - V2 ** 2, 0, 1)) + 15 * pleat(dg) * V2 ** .5 * np.clip(w / 45, .15, 1.2); e = (1 - V2) * w; F.patch(Q, "lining", "gold", q=np.maximum(ss(2.5, 3.3, e) * (1 - ss(5.0, 5.8, e)), 0), tone=-.07 * V2 + .03, grain=(7, 9), ga=.032)


def margaritae(F, P, r=4.2, gap=2.7, z=8, mat="pearl"):
    """一颗一颗的小珠子。"""
    L = alen(P); n = max(1, int(L[-1] / (r * gap))); th = np.linspace(0, np.pi / 2, 7); ph = np.linspace(0, 2 * np.pi, 17); A, B = np.meshgrid(th, ph, indexing="ij"); bx = F.box
    for i in range(n):
        c = at(P, (i + .5) / n)
        if not (bx[0] - 9 < c[0] < bx[2] + 9 and bx[1] - 9 < c[1] < bx[3] + 9): continue
        F.patch(np.stack([c[0] + np.sin(A) * np.cos(B) * r, c[1] + np.sin(A) * np.sin(B) * r, z + np.cos(A) * r], -1), mat, ga=.02)


def concha(F, c, R, a0, a1, n=9, z=10, mat="gold", r0=.14):
    """一只贝壳，扇子一样张开。"""
    u = np.linspace(0, 1, 181); v = np.linspace(0, 1, 40); U, V = np.meshgrid(u, v, indexing="ij"); a = np.radians(a0 + (a1 - a0) * U); rb = np.abs(np.sin(np.pi * n * U)) ** .8; rr = R * (.80 + .20 * np.sin(np.pi * U)) * (1 + .07 * (rb - .5)); rad = rr * (r0 + (1 - r0) * V); P = np.stack([c[0] + np.cos(a) * rad, c[1] + np.sin(a) * rad, z + R * (.13 * rb * V ** .8 + .20 * np.sin(V * np.pi * .85))], -1); F.patch(P, mat, tone=-.10 * (1 - rb) * V, grain=(9, 6))


def acanthus(F, sp, w, n=5, z=8, mat="gold", side=0):
    """莨苕叶：顺着脊往外裂瓣。"""
    P = resample(sp, 1.5); m = len(P); t = np.linspace(0, 1, m); N = nrm(P)[1]; wd = w * np.interp(t, [0, .10, .30, .55, .80, 1], [.30, .85, 1, .84, .46, .02]); f = (n * t ** .85) % 1; lo = .46 + .54 * np.where(f < .7, np.clip(np.sin(np.pi / 2 * f / .7), 0, 1) ** 1.2, np.clip(np.cos(np.pi / 2 * (f - .7) / .3), 0, 1) ** .8); v = np.linspace(-1, 1, 33); T, V = np.meshgrid(t, v, indexing="ij"); sc = np.where(V * side < 0, .30, 1.0) if side else 1.0; O = np.zeros((m, 33, 3)); O[..., :2] = P[:, None] + N[:, None] * (V * sc * (wd * lo)[:, None])[..., None]; al = np.abs(V); q = (n * T ** .85 - al * .35) % 1; O[..., 2] = z + wd[:, None] * (.42 * (1 - al ** 2) * (.55 + .55 * np.sin(np.pi * q)) - .20 * np.exp(-(al / .10) ** 2)); F.patch(O, mat, tone=-.06 * np.exp(-(al / .1) ** 2), grain=(5, 8))


def taenia(F, inn, out, z=0, cell=None, mat="ice", mat2="gold"):
    """框上一圈花纹：一格一个圆，圆里一朵五瓣的小花。"""
    m = max(len(inn), len(out)); L = alen(inn)[-1]; w = np.linalg.norm(np.asarray(inn) - np.asarray(out), axis=1).mean(); n = max(1, round(L / (cell or w * .92))); s = np.linspace(0, 1, m); v = np.linspace(0, 1, 61); idx = np.linspace(0, len(inn) - 1, max(m, n * 48)).astype(float)
    I = np.stack([np.interp(idx, np.arange(len(inn)), np.asarray(inn)[:, c]) for c in (0, 1)], 1); O_ = np.stack([np.interp(idx, np.arange(len(out)), np.asarray(out)[:, c]) for c in (0, 1)], 1); d = alen(I) / alen(I)[-1] * n; S, V = np.meshgrid(d, v, indexing="ij"); P = np.zeros((*S.shape, 3)); P[..., :2] = I[:, None] * (1 - V[..., None]) + O_[:, None] * V[..., None]; P[..., 2] = z - 3 * (2 * V - 1) ** 2
    x, y = (S % 1) - .5, (V - .5) * .92; r = np.hypot(x, y); t = np.arctan2(y, x); q = np.maximum(ss(.05, .02, np.abs(r - .37)), r < .20 * (.72 + .28 * np.cos(5 * t))); x2 = np.abs(x) - .5; q = np.maximum(q, np.hypot(x2, np.abs(y) - .40) < .075)
    F.patch(P, mat, mat2, q=q.astype(float), tone=.06 - .10 * ss(.35, .5, np.abs(V - .5)) + .10 * (r < .06), grain=(20, 8), ga=.05)


def vitta(F, C, w, phi, z=0, mat="rose", back="lining", taper=(0, 0), notch=0.0, seed=0):
    """一条缎带：顺着 C 走，边走边拧。phi 每处拧几度 (0 正面朝人，90 侧着，180 背面)。notch 梢上剪一个燕尾。"""
    P = resample(spl(C, False, 3) if len(C) < 40 else C, 2.5); n = len(P); t = np.linspace(0, 1, n); f = np.radians(ndi.gaussian_filter1d(np.interp(t, np.linspace(0, 1, len(phi)), phi), n / 34)); wd = np.interp(t, np.linspace(0, 1, len(w)), w) if np.ndim(w) else np.full(n, float(w)); wd = ndi.gaussian_filter1d(wd, 4); g = np.random.default_rng(seed + 3)
    if taper[0]: wd = wd * np.clip(t / taper[0], .1, 1) ** .6
    if taper[1]: wd = wd * np.clip((1 - t) / taper[1], .1, 1) ** .6
    N = ndi.gaussian_filter1d(nrm(P)[1], 5, axis=0); v = np.linspace(-1, 1, 41); T, V = np.meshgrid(t, v, indexing="ij"); Te = T * (1 - notch * (1 - np.abs(V))); at_ = lambda a: np.interp(Te, t, a); X, Y, Nx, Ny, W_e, Fe = at_(P[:, 0]), at_(P[:, 1]), at_(N[:, 0]), at_(N[:, 1]), at_(wd), at_(f)
    O = np.stack([X + Nx * V * W_e * np.cos(Fe), Y + Ny * V * W_e * np.cos(Fe), z + V * W_e * np.sin(Fe) * .9 + 6.5 * np.sin(V * 5.2 + Te * 11 + g.uniform(0, 6)) * (.4 + .6 * np.abs(np.sin(Te * 6))) + 9 * (1 - V ** 2)], -1)
    bk = (np.cos(Fe) < 0).astype(float); e = (1 - np.abs(V)) * W_e; crease = np.exp(-((V - .35 * np.sin(Te * 7 + 1)) / .10) ** 2) + .8 * np.exp(-((V + .45 * np.cos(Te * 5)) / .09) ** 2); F.patch(O, mat, back, q=bk, tone=-.10 * (e < 4) - .10 * crease - .16 * np.exp(-(np.cos(Fe) / .34) ** 2) - .03, grain=(6, 9)); return P[-1]


def ansa(F, o, ang, L, wd, z=0, up=1, mat="rose"):
    """蝴蝶结的一只耳朵：从结里鼓出来，折回去，看得见一点里头。"""
    a = math.radians(ang); d, n = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)]) * up; s, v = np.linspace(0, 1, 60), np.linspace(-1, 1, 41); S, V = np.meshgrid(s, v, indexing="ij"); w = wd * (.16 + .84 * np.sin(np.pi * np.clip(S, 0, 1) ** .72 * .80) ** .9); cy = .10 * L * np.sin(np.pi * S)
    P = np.zeros((60, 41, 3)); P[..., :2] = np.array(o) + d * (S * L * (1 - .10 * V ** 2))[..., None] + n * (cy + V * w)[..., None]; P[..., 2] = z + 62 * np.sin(np.pi * np.clip(S * .92, 0, 1)) * (1 - .55 * V ** 2) + 15 * np.cos(V * 7.5 + 1.0) * (1 - S) ** .8 + 6 * np.cos(V * 4 + S * 5); F.patch(P, mat, "lining", tone=-.10 * (1 - S) ** 3 - .16 * ss(.88, 1, S), grain=(5, 12))
    S2 = S * .62 + .30; w2 = wd * .30 * np.sin(np.pi * S) ** .7; Q = np.zeros((60, 41, 3)); Q[..., :2] = np.array(o) + d * (S2 * L)[..., None] + n * (cy * 0 + .10 * L * np.sin(np.pi * S2) - wd * .60 * np.sin(np.pi * S2 ** .72 * .8) + V * w2)[..., None]; Q[..., 2] = z + 68 - 16 * (1 - V ** 2); F.patch(Q, "silk", tone=-.22 * (1 - V ** 2) - .05, grain=(5, 9))


def nodus(F, o, r, z=0, mat="rose", rot=0):
    """结：中间勒紧的那一小块，两头宽、腰细，几道褶往里收。"""
    a = math.radians(rot); s, v = np.linspace(0, 1, 40), np.linspace(-1, 1, 41); S, V = np.meshgrid(s, v, indexing="ij"); x = V * r * .74 * (1 - .20 * np.sin(np.pi * S)) , (S - .5) * 2.1 * r * (1 - .10 * V ** 2); P = np.stack([o[0] + x[0] * math.cos(a) - x[1] * math.sin(a), o[1] + x[0] * math.sin(a) + x[1] * math.cos(a), z + 30 * np.sqrt(np.clip(1 - V ** 2, 0, 1)) + 20 * np.sin(np.pi * S) + 6 * np.cos(V * 9 + .6)], -1); F.patch(P, mat, tone=-.12 * np.exp(-((V - .25) / .12) ** 2) - .10 * np.exp(-((V + .4) / .1) ** 2) - .05, grain=(4, 9))


def tornus(F, cx, prof, mat, mat2=None, q=None, tilt=.16, z=0, a=(-90, 90), hoop=False, n=(60, 41), **kw):
    """车出来的一样东西 (灯座、杯子、瓶子)：prof 从上到下一串 (y, 半径)。从略高的地方看，圈是扁的。hoop 笔横着绕。"""
    Y, R = np.array(prof, float).T; s = np.linspace(0, 1, n[0]); d = np.r_[0, np.cumsum(np.hypot(np.diff(Y), np.diff(R)))]; d /= d[-1]; y, r = np.interp(s, d, Y), np.interp(s, d, R); r = ndi.gaussian_filter1d(r, 1.0, mode="nearest"); t = np.radians(np.linspace(*a, n[1])); P = np.stack([cx + r[:, None] * np.sin(t), y[:, None] + tilt * r[:, None] * np.cos(t), z + r[:, None] * np.cos(t)], -1)
    if hoop: P = P.transpose(1, 0, 2)
    return F.patch(P, mat, mat2, q=q, **kw)


def frons(F, p, q, w=40, z=0, n=2, mat="leaf", seed=0):
    """玫瑰的一枝叶：柄从 p 到 q，梢上一片，两边各 n 片。"""
    p, q = np.array(p, float), np.array(q, float); d = q - p; L = np.linalg.norm(d); d /= L; m = np.array([-d[1], d[0]]); g = np.random.default_rng(seed); F.tube([p, (p + q) / 2 + m * L * .06, q], [5.5, 4.5, 3.5], "stem", z=z)
    for b, a, k in [(q, 0, 1.15)] + [(p + d * L * (.42 + .42 * i / max(1, n - 1)), sg * 62, .92 - .08 * i) for i in range(n) for sg in (-1, 1)]:
        t = math.radians(a); e = d * math.cos(t) + m * math.sin(t); f = np.array([-e[1], e[0]]); l = w * 2.9 * k * g.uniform(.92, 1.08); bow = g.uniform(-.10, .10) * l; folium(F, spl([tuple(b), tuple(b + e * l * .5 + f * bow), tuple(b + e * l)], False, 2.5), [w * k * u for u in (.12, .72, 1, .96, .70, .36, .03)], z + g.uniform(-6, 6), int(g.integers(99)), nv=6, mat=mat)


def rosa(F, o, a, R, g, mat="rosa", rings=((5, 94, 1.0, 46), (5, 76, .95, 48), (5, 58, .86, 50), (5, 41, .75, 54), (4, 25, .64, 62), (3, 10, .54, 78)), rim=((.98, .66, .60), .36, 5.0), spin=0.0):
    """一朵开着的玫瑰。a 朝哪边开。rings 从外往里：几瓣、张开几度、多长、半宽几度；瓣梢往外翻。"""
    a, b, c = frame3(a); o = np.asarray(o, float); s = np.linspace(0, 1, 26); v = np.linspace(-1, 1, 23); S, V = np.meshgrid(s, v, indexing="ij")
    for k, (n, op, L, hw) in enumerate(rings):
        for i in range(n):
            ph = spin + 2 * math.pi * (i + .5 * (k % 2) + .13 * k) / n + g.normal(0, .06); o_ = op + g.normal(0, 4); l = L * R * g.uniform(.94, 1.06); an = np.radians(o_ * (.30 + .85 * s) + (34 + op * .35) * np.clip((s - .74) / .26, 0, 1) ** 1.5); ds = 1 / 25; rho = np.r_[0, np.cumsum(np.sin((an[1:] + an[:-1]) / 2)) * ds] * l + R * .05; h = np.r_[0, np.cumsum(np.cos((an[1:] + an[:-1]) / 2)) * ds] * l
            w = np.radians(hw) * (.62 + .38 * np.sin(np.pi * np.clip(s, 0, 1) ** .8 * .62)); tip = 1 - .10 * V ** 4 + .035 * np.cos(V * 3.1 + i) * S; th = ph + V * w[:, None]; Rh = rho[:, None] * tip * (1 - .05 * V ** 2); H = h[:, None] * tip - R * .10 * k * 0 + R * .02 * np.sin(V * 5 + i * 2) * S
            P = o + a * H[..., None] + (b * np.cos(th)[..., None] + c * np.sin(th)[..., None]) * Rh[..., None]; F.patch(P, mat, tone=-.20 * np.clip(1 - S * 2.2, 0, 1) - .05 * np.exp(-(V / .08) ** 2) * (1 - S) + .05 * S, grain=(2.4, 22), ga=.04, rim=rim)


# ── 另外落的笔 ──
hex_ = lambda c: np.array([int(c[i:i + 2], 16) for i in (0, 2, 4)], float)


class Manus:
    """另外落的笔。p 画布坐标。"""
    def __init__(s, seed=1): s.S = []; s.g = np.random.default_rng(seed)

    def __call__(s, P, r, c, z, c2=None, neat=True, **k):
        q = np.asarray(P, float); q = q[:, :2]; m = float(np.clip(round(r * .95), 3, 24)); r = 2 * r / (1.84 + 3.5 / m); h = lambda c: hex_(c) if isinstance(c, str) else np.asarray(c, float)
        if neat and len(q) > 1: e = lambda a, b: a + (b - a) * min(.45, 1.6 / (np.linalg.norm(b - a) + 1e-6)); q = np.vstack([q[:1], e(q[0], q[1])[None], q[1:-1], e(q[-1], q[-2])[None], q[-1:]])
        s.S.append(dict(p=np.round(q, 1).tolist(), r=round(float(r), 2), c=np.clip(h(c), 0, 255).round().tolist(), c2=None if c2 is None else np.clip(h(c2), 0, 255).round().tolist(), z=float(z), m="manus", **{**dict(g=.05, d=0, l=1.1), **k}))


def lev(F, z):
    """刚铺的那一片，落笔时排在第几层。"""
    me, P, mat, rim = F.rec[-1]; P = P.copy(); P[..., 2] = z; F.rec[-1] = (me, P, mat, rim)


def facies(M, A, B, c, z, r=None, jit=5, **k):
    """一小面 (切面的水晶、宝石)：从 A 边到 B 边并排几笔。A、B 各是两个端点。"""
    A, B = np.asarray(A, float), np.asarray(B, float); wd = (np.linalg.norm(A[1] - A[0]) + np.linalg.norm(B[1] - B[0])) / 2; n = max(1, int(round(wd / (2 * (r or 3.4))))); f = (np.arange(n) + .5) / n
    for t in f: p, q = A[0] + (A[1] - A[0]) * t, B[0] + (B[1] - B[0]) * t; M([p, (p + q) / 2, q], max(1.2, wd / n * .62), (hex_(c) if isinstance(c, str) else c) + M.g.normal(0, jit, 3), z, **k)


def lapillus(M, p, r, c, z, li=1.0, hi=.9, base="3e2a10"):
    """一颗圆的小石头、小珠子：底下一圈暗的，石头，迎光那边亮，一点白。li 那儿朝光几分。"""
    p = np.asarray(p, float); c = hex_(c) if isinstance(c, str) else np.asarray(c, float); k = .50 + .62 * li; d = np.array([r * .16, 0]); M([p - d + [.5, .7], p + d + [.5, .7]], r * 1.22, base, z); M([p - d, p + d], r, c * k, z + .1, c2=c * k * .86); q = p + np.array([-.24, -.28]) * r; M([q - d, q + d * .6], r * .56, c * k + (255 - c * k) * .30, z + .2)
    if r > 3.2: q = p + np.array([-.34, -.40]) * r; M([q - [.3, 0], q + [.3, 0]], max(.9, r * .24), c * .2 + 255 * .8 * min(1, .35 + li), z + .3, a=hi, l=1.4)


LIMBI = []


def limbus(F, P, r, z, br=1.0):
    """长的直边 (金线脚)：形照旧铺在 F 上，笔留给 aurum 落。P (n,3)。"""
    F.tube(P, r, "gold", z=3, grain=(26, 2)); F.rec.pop(); LIMBI.append((np.asarray(P, float)[:, :2], r, z, br))


def aurum(M):
    """金线脚：深的垫着，金的一段一段接，亮的断断续续。"""
    g = M.g
    for P, r, z, br in LIMBI:
        P = resample(P, 4.0); L = 4.0 * len(P); n = max(1, int(round(L / 170))); e = np.linspace(0, len(P) - 1, n + 1).astype(int); d = np.array([0, 1.0]) if abs(P[-1, 0] - P[0, 0]) > abs(P[-1, 1] - P[0, 1]) else np.array([1.0, 0])
        for i in range(n):
            J = np.arange(max(0, e[i] - 2), min(len(P), e[i + 1] + 3)); J = J[np.unique(np.linspace(0, len(J) - 1, min(12, max(2, len(J) // 3))).astype(int))]; k = br * g.uniform(.93, 1.06); q = P[J]
            if len(q) < 2: continue
            M(q + d * r * .35, r * 1.18, np.array([122, 66, 22]) * k, z, c2=np.array([92, 44, 14])); M(q, r * .92, np.array([218, 158, 66]) * k, z + .3, c2=np.array([238, 190, 104]) * k); M(q - d * r * .30, r * .42, np.array([250, 220, 146]) * min(1.0, k + .06), z + .6, l=1.3)
            if g.random() < .7: a, b = sorted(g.integers(0, len(q), 2)); b = max(b, a + 1); M(q[a:b + 1] - d * r * .36, r * .30, "fffbe6", z + .8, l=1.5) if b < len(q) else None


# ── 芦苇 ──
materia("viride", "183028 2c4f42 4a7258 729870 9aba8a bfd2a4 dde6c2", ink="20382e", gloss=.03, lift=.0, soft=.35); materia("aversum", "3a5846 587a60 7e9f7c a2bd94 c2d3ab dae4c4 ebf0dc", ink="2c4638", gloss=.03, lift=.0, soft=.35); materia("aridum", "5a3814 885c24 b5863e d2a85e e4c684 f0dca8 f8ecca", ink="4e3010", gloss=.03, lift=.0, soft=.35)
CUSPIDES = []                                              # 长叶的梢


def lamina(F, C, w, z, tw=None, dry=(.50, .95), turn=70, seed=0):
    """一片长叶：中间一条脉，两边一明一暗，往梢上慢慢干黄。tw 在几成的地方拧一下，翻出背面。"""
    P = resample(spl(C, False, 3), 2.5); n = len(P); t = np.linspace(0, 1, n); N = ndi.gaussian_filter1d(nrm(P)[1], 5, axis=0); wd = w * np.interp(t, [0, .10, .38, .70, .90, 1], [.60, .90, 1.0, .66, .30, .02]); g = np.random.default_rng(seed); f = np.radians(18 + 14 * np.sin(t * 5 + seed)) if tw is None else np.radians(np.interp(t, [0, tw - .16, tw, tw + .16, 1], [16, 34, 90, 180 - 34, 180 - 14])); v = np.linspace(-1, 1, 25); T, V = np.meshgrid(t, v, indexing="ij"); W_, Fe = wd[:, None], f[:, None]; O = np.zeros((n, 25, 3)); O[..., :2] = P[:, None] + N[:, None] * (V * W_ * np.cos(Fe) * (1 + .02 * np.sin(T * 60)))[..., None]; O[..., 2] = V * W_ * np.sin(Fe) + .55 * W_ * np.abs(V) * np.sign(np.cos(Fe) + 1e-6); q = np.clip((T - dry[0]) / (dry[1] - dry[0]), 0, 1) ** 1.2; q = np.clip(q + .10 * np.sin(V * 9 + T * 14) * q * (1 - q) * 4, 0, 1); tone = -.06 - .10 * np.exp(-(V / .09) ** 2); cut = [(0, n, "viride")] if tw is None else [(0, int(tw * n) + 1, "viride"), (int(tw * n), n, "aversum")]
    e = int(.74 * n)                                       # 面一直铺到梢，笔只落到这儿，后头另外收
    for a, b, m in cut:
        Q = O[a:b].copy(); Q[..., 2] += z; F.patch(Q, m, "aridum", q=q[a:b], tone=tone[a:b], grain=(5, 6), ga=.05); lev(F, z + (0 if m == "viride" else 1)); me, P_, mt, rm = F.rec[-1]; F.rec[-1] = (me, P_[:max(3, e - a)], mt, rm)
    CUSPIDES.append((O[..., :2], tw is not None, z + 2))


def cuspides(M):
    """长叶的梢：从叶子里一笔一笔收出去，先绿后黄。"""
    g = M.g; mix = lambda a, b, t: hex_(a) * (1 - t) + hex_(b) * t
    for O, tw, z in CUSPIDES:
        n = len(O); up = O[int(.6 * n), 0, 1] < O[int(.6 * n), -1, 1]; gr = (("a5bf98", "c4d4ac") if tw else ("55805f", "a6c490")); dr = ("ac8542", "e2c682")
        def line(q, t0, r, c, dz, t1=1.0, **k): I = np.unique(np.linspace(int(t0 * (n - 1)), int(t1 * (n - 1)), 14).astype(int)); M(O[I, q], r, c, z + dz, t=.95, **k)
        for q in g.permutation([1, 4, 8, 12, 16, 20, 23]): sd = int((q > 12) == up); t0 = g.uniform(.44, .62); W_ = np.linalg.norm(O[int(t0 * n), 0] - O[int(t0 * n), -1]); line(q, t0, W_ * .150, mix(gr[sd], dr[sd], .10 + .55 * (t0 - .44) / .18), 0, c2=mix(gr[sd], dr[sd], .7), g=.12)
        for q in g.permutation([2, 6, 10, 14, 18, 22]): sd = int((q > 12) == up); t0 = g.uniform(.66, .82); W_ = np.linalg.norm(O[int(t0 * n), 0] - O[int(t0 * n), -1]); line(q, t0, max(1.6, W_ * .14), mix(gr[sd], dr[sd], .92), .4, l=1.15)
        line(12, .60, 1.7, "efe0b0", .8, l=1.3)


def arundo(M, stem, axis, L, z, seed=0, k=1.0):
    """一枝芦苇：秆，穗子顺着风全倒向一边。先铺一团深的，再一绺一绺地拖，亮的压在上头，最后几根飘出去。"""
    g = np.random.default_rng(seed); st = np.array(spl(stem, False, 3)); I = np.linspace(0, len(st) - 1, 16).astype(int); N = nrm(st)[1]; N = N * np.where(N[:, :1] < 0, 1, -1); M(st[I], 7.4 * k, "6a5a30", z, t=.35); M(st[I] + N[I] * 1.0, 5.6 * k, "b7a45e", z + .1, c2="d3c484", t=.35); M(st[I] + N[I] * 2.6 * k, 2.0 * k, "f3e8b8", z + .2, t=.35)
    for f in (.30, .62): j = int(f * len(st)); M([st[j] - N[j] * 6.4 * k, st[j] + N[j] * 6.4 * k], 2.4 * k, "7a5a30", z + .3)
    ax = np.array(spl(axis, False, 3)); T, _ = nrm(ax); m = 30; s_ = np.linspace(0, 1, m)
    def ramus(t, op=1.0, ln=1.0, cu=.5, dr=1.0):
        """从主轴上 t 处出去的一绺：先顺着轴走，再让风和自己的分量带弯。"""
        j = t * (len(ax) - 1); i = min(int(j), len(ax) - 2); a0 = math.atan2(T[i, 1], T[i, 0]); a0 = a0 + 2 * np.pi if a0 < 0 else a0; l = L * ln * np.interp(t, [0, .06, .22, .50, .80, 1], [.50, .80, 1.0, .88, .60, .36]); o = op * np.interp(t, [0, .3, .7, 1], [.80, .62, .42, .16]); an = a0 - o * (1 - .35 * s_) - dr * .50 * s_ ** 1.3 - cu * np.clip((s_ - .60) / .40, 0, 1) ** 1.7; return ax[i] + np.vstack([[0, 0], np.cumsum(np.stack([np.cos(an[1:]), np.sin(an[1:])], 1) * l / (m - 1), 0)])
    cut = lambda P, a, b, q=9: P[np.linspace(a * 29, b * 29, q).astype(int)]; lo, md, hi = ("8a475a", "9c596a", "94525e", "a96a74"), ("c07c88", "cf9098", "daa4a6", "c8887e"), ("eabab4", "f4d0c6", "fbe4d8", "fff5ec")
    for t in np.linspace(.0, .98, 46): M(cut(ramus(t, g.uniform(.80, 1.0), g.uniform(.72, .88), .30), 0 if t < .22 else .13, .97), 8.2 * k * np.interp(t, [0, .14, .30, .8, 1], [.42, .72, 1, .8, .5]), lo[int(g.integers(4))], z + 1, c2=lo[int(g.integers(4))], t=.88, g=.25, d=.04)              # 底下一团
    for i in range(120):                                                      # 一绺一绺
        t, op = g.uniform(0, .98), g.uniform(.05, 1.05); P = ramus(t, op, g.uniform(.72, 1.02), g.uniform(-.2, .9), g.uniform(.6, 1.2)); a = g.uniform(0, .50) * min(1, t / .18); b = min(.99, a + g.uniform(.30, .52)); up = 1 - op; u = up + g.normal(0, .22) - .25 * a; c = (lo if u < .12 else md if u < .62 else hi)[int(g.integers(4))]; M(cut(P, a, b), g.uniform(3.2, 5.4) * k * min(1, .55 + t * 2), c, z + 2 + 3 * up + g.uniform(0, 1), c2=(md if u < .62 else hi)[int(g.integers(4))], t=.78, g=.18, d=.03, l=1.0 + .25 * up)
    for i in range(54): t, op = g.uniform(0, .95), g.uniform(-.06, .55); P = ramus(t, op, g.uniform(.7, 1.0), g.uniform(-.3, .5)); a = g.uniform(0, .45); M(cut(P, a, min(.98, a + g.uniform(.28, .50))), g.uniform(2.0, 3.3) * k, hi[int(g.integers(4))], z + 6 + g.uniform(0, 1), t=.6, l=1.35)      # 亮的
    for i in range(74): t = g.uniform(.0, .99); P = ramus(t, g.uniform(.25, 1.10), g.uniform(.95, 1.18), g.uniform(.1, 1.3), g.uniform(.8, 1.3)); a = g.uniform(.42, .66); u = g.random(); M(cut(P, a, 1), g.uniform(1.3, 2.2) * k, (md if u < .75 else hi[:2] * 2)[int(g.integers(4))], z + 5 + g.uniform(0, 2), t=.75, l=1.15)      # 飘出去的
    for i in range(84): t = g.uniform(.0, .97); j = int(t * (len(ax) - 1)); a0 = math.atan2(T[j, 1], T[j, 0]) + g.uniform(.10, .42); d = np.array([math.cos(a0), math.sin(a0)]); n_ = np.array([math.cos(a0 - .35), math.sin(a0 - .35)]); l = g.uniform(16, 40) * k * (1.1 - .4 * t); M([ax[j], ax[j] + d * l * .5, ax[j] + d * l * .5 + n_ * l * .5], g.uniform(1.4, 2.6) * k, (md if g.random() < .45 else hi)[int(g.integers(4))], z + 7 + g.uniform(0, 1), t=.7, l=1.25)      # 背上的绒毛
    for i in range(110): t = g.uniform(0, .98); P = ramus(t, g.uniform(.1, 1.1), g.uniform(.8, 1.08)); j = int(g.uniform(.25, .97) * 28); b = math.atan2(*(P[j + 1] - P[j])[::-1]) + g.uniform(-.55, .55); d = np.array([math.cos(b), math.sin(b)]); u = g.random(); M([P[j], P[j] + d * g.uniform(9, 16) * k], g.uniform(1.4, 2.1) * k, (md if u < .5 else hi)[int(g.integers(4))], z + 6 + g.uniform(0, 2), t=.5, l=1.25)      # 小穗
