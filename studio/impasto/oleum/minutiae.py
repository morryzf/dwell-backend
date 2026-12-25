"""画着画着攒下来的小件：枝子、叶子、花瓣、鳞、白毛边、水珠、光、蜜蜂、纸上的影子。

    from minutiae import *                       # massa、ictus、res、visus 一起进来
    q = Oculus(F)                                # F.paint() 以后：q.on(p, id) q.col(p) q.lux(p)
    v = Vermis([(x, y, 半宽), ...])              # 长身子的东西：v.tube(F, 料子)，v.ad(走多远, 绕过去多少) 是皮上的点
    ramus(F, M, 点, 半宽, z)  folium_(F, 三个点, 宽, z)  tepalum(F, 根, 角度, 长, 宽)
    squama(M, f, 大小, z, 颜色)  pellis(M, 一条线, 粗, z)  gutta(M, 点, 大小, z)  glow(M, 点, 多大)  apis(M, 点, 角度, 大小)
    sub=umbra(K, [(x0, x1, y, 高, 深)])          # 落在纸上的影子，交给 pinge

底笔 (曲面、massa) 会往上多出十几层，另外落的细笔要高它二十层以上才盖得住。
"""
from massa import *
from avis import visus

lin = np.linspace
S_ = lambda P, c=False, d=3: np.array(spl([tuple(p) for p in P], c, d))
def rs(P, n):
    """匀成 n 个点。"""
    P = np.asarray(P, float); L = alen(P); return np.stack([np.interp(lin(0, 1, n), L / L[-1], P[:, c]) for c in range(P.shape[1])], 1)
mixr = lambda ramp, f: np.array([np.interp(f, lin(0, 1, len(ramp)), [int(c[k:k + 2], 16) for c in ramp]) for k in (0, 2, 4)])
rot2 = lambda a: np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]])

FOL = ("14301f", "285a3a", "4c8252", "7eac72", "b6d09a", "e6f0d2", "fafdf0"); LIG = ("2c1a14", "52362a", "7c5a46", "a68468", "ceb294", "eedcc4"); AVR = ("5a3010", "9a5e1c", "d29a38", "f0c866", "fbe8ac", "fffbe8")
ROS = ("7a2844", "b0506a", "dc8898", "f2b8bc", "fbdcd8", "fff4ee"); NIX = ("8a86a4", "b4b2c8", "d4d4e2", "eceef4", "fafbfd", "ffffff"); CAE = ("141c4c", "24408c", "3c6cc0", "72a4dc", "b4d4f0", "eef8ff")
CAL = ("a87e6c", "cda892", "e6ccb2", "f3e4ce", "fbf4e6", "fffdf6")

materia("lignum", "2c1c18 543a30 806050 a88a74 cdb49c eadac6 fdf8ee", ink="2c1c18", gloss=.06); materia("lucida", "123522 205634 367a42 589a50 86b86a bcd896 f2f9dc", ink="17341f", gloss=.30, lift=.02, soft=.8); materia("costa", "2c5a30 4a7c40 73a058 a2c37c cde0a8 eaf3d0 fcfff0", ink="17341f", gloss=.20, lift=.03)
materia("niveus", "7c7a98 a6a6be c8cada e2e4ec f2f4f8 fcfdff ffffff", ink="5c5a78", gloss=.12, lift=.05, soft=.6); materia("charta", "a08a78 c4ae98 dccab4 eedfcc f8eee0 fef9f0 ffffff", ink="6a5648", gloss=.02, lift=.08, soft=.6); materia("aurum2", "4a2410 8a4c18 c48630 e6b450 f6d880 fdeeba fffcec", ink="42240e", gloss=.30)
for n_, r_, l_ in (("lignum", 7, 80), ("lucida", 8, 74), ("costa", 6, 70), ("niveus", 8, 60), ("charta", 9, 90), ("aurum2", 5, 44)): RAD[n_] = r_; SEG[n_] = l_; TIP[n_] = dict(g=.08, d=.02)


class Oculus:
    """画过一遍以后，问一问那一点是谁、什么颜色、多亮。"""
    def __init__(q, F): q.F, q.I = F, F.I.reshape(F.h, F.w)
    def ix(q, p): p = np.asarray(p, float); return (int(np.clip((p[1] - q.F.box[1]) * q.F.k, 0, q.F.h - 1)), int(np.clip((p[0] - q.F.box[0]) * q.F.k, 0, q.F.w - 1)))
    def on(q, p, me): v = q.I[q.ix(p)]; return v in me if isinstance(me, (set, tuple, list)) else v == me
    def col(q, p): return q.F.cf[q.ix(p)] * 255
    def lux(q, p): return float(np.clip(q.F.xf[q.ix(p)], 0, 1))


class Vermis:
    """长身子的东西：一条线，每点一个半宽。l 顺着走多远 (像素)，th 绕过去多少 (弧度，0 正对着我们，正的在右手边)。"""
    def __init__(s, VIA, sm=40, n=3000):
        P = S_([p[:2] for p in VIA], d=2); L = alen(P); s.LEN = L[-1]; s.LS = lin(0, s.LEN, n); s.SP = np.stack([np.interp(s.LS, L, P[:, c]) for c in (0, 1)], 1); s.TG = np.gradient(s.SP, axis=0); s.TG /= np.linalg.norm(s.TG, axis=1, keepdims=True); s.NR = np.stack([-s.TG[:, 1], s.TG[:, 0]], 1); s.k = np.array([s.LS[int(np.argmin(((s.SP - p[:2]) ** 2).sum(1)))] for p in VIA]); s.RR = ndi.gaussian_filter1d(np.interp(s.LS, s.k, [p[2] for p in VIA]), sm, mode="nearest")
    def ip(s, l, a): return np.interp(l, s.LS, a)
    def R(s, l): return s.ip(l, s.RR)
    def C(s, l): return np.stack([s.ip(l, s.SP[:, 0]), s.ip(l, s.SP[:, 1])], -1)
    def T(s, l): return np.stack([s.ip(l, s.TG[:, 0]), s.ip(l, s.TG[:, 1])], -1)
    def N(s, l): return np.stack([s.ip(l, s.NR[:, 0]), s.ip(l, s.NR[:, 1])], -1)
    def ad(s, l, th): l, th = np.broadcast_arrays(np.asarray(l, float), np.asarray(th, float)); return s.C(l) + s.N(l) * (s.R(l) * np.sin(th))[..., None]
    def tube(s, F, mat, z=0.0, n=21, st=4, **kw): J = np.arange(0, len(s.LS), st); zz = np.interp(s.LS[J], *z) if isinstance(z, tuple) else np.full(len(J), float(z)); F.tube(np.column_stack([s.SP[J], zz]), s.RR[J], mat, n=n, grain=kw.pop("grain", (16, 6)), **kw); return F.id


def ramus(F, M, P, r, z=0.0, mat="lignum", lv=None, g=None, macula=True):
    """一根枝子，皮上有短短的裂纹。回来的是它走的那条线。"""
    g = g or M.g; C = S_(P); F.tube(C, r, mat, z=z, grain=(max(4, alen(C)[-1] / 90), 3), ga=.09, tone=(.05 * np.sin(lin(0, alen(C)[-1] / 28, len(C))))[:, None] * np.ones((1, 9))); lv is None or lev(F, lv); r = np.atleast_1d(r); N = nrm(C)[1]
    if macula:
        for _ in range(int(alen(C)[-1] / 46)): j = int(g.uniform(.03, .92) * (len(C) - 4)); w = float(np.interp(j / len(C), lin(0, 1, len(r)), r)); c = C[j] + N[j] * g.uniform(-.55, .55) * w; d = (C[min(len(C) - 1, j + 3)] - C[j]); d = d / (np.linalg.norm(d) + 1e-9); M([c - d * g.uniform(4, 10), c + d * g.uniform(4, 10)], max(.8, w * .12), ("2a1610", "dcc4a8")[int(g.integers(2))], (z if lv is None else lv) + 4, a=.7, t=.6)
    return C


def folium_(F, sp, w, z=0.0, seed=0, side=1, mat="lucida", mat2="costa", lv=None, prof=(.10, .30, .78, 1.0, .84, .34, .01), bomb=.5):
    """一片叶：当中一道脉，两半鼓着，一半迎光。sp 三个点：根、中间、梢。bomb 鼓几分，宽叶子小一点才平。"""
    P = resample(spl([tuple(p) for p in sp], False, 3), 3.0); n = len(P); t = lin(0, 1, n); N = ndi.gaussian_filter1d(nrm(P)[1], 5, axis=0); wd = w * np.interp(t, [0, .06, .20, .45, .70, .90, 1], prof); v = lin(-1, 1, 33); T, V = np.meshgrid(t, v, indexing="ij"); al = np.abs(V); W_ = wd[:, None]; O = np.zeros((n, 33, 3)); O[..., :2] = P[:, None] + N[:, None] * (V * W_ * (1 + .04 * np.sin(T * 21 + seed)))[..., None]; O[..., 2] = z + W_ * (bomb * np.sin(np.pi * np.clip(al * .92 + .04, 0, 1)) ** .8 - .32 * bomb * np.exp(-(al / .13) ** 2) + .55 * V * side * .5) + 4 * np.sin(T * 5 + seed)
    F.patch(O, mat, mat2, q=np.clip(.95 * np.exp(-(al / .08) ** 2) + .2 * (al > .94), 0, 1), tone=.03 * np.sin((T * 9 - al * .9) * 6.283) - .05 * (1 - T), grain=(3, 12), ga=.045); lv is None or lev(F, lv); return P


def nervi(M, P, w, z, c="a2c37c", lt="f2f9dc", n=6, r=1.7, sw=.55):
    """叶脉：P 是 folium_ 回来的脊，w 叶子半宽。当中一根，两边斜着出去几根。"""
    P = np.asarray(P, float); m = len(P); N = nrm(P)[1]; T = nrm(P)[0]; I = lin(.03 * m, .94 * m, 9).astype(int); M(P[I], r, c, z, t=.6); M(P[I] - [r * .5, r * .6], r * .42, lt, z + .1, a=.8, t=.6)
    for k in range(n):
        j = int(m * (.14 + .66 * k / max(1, n - 1))); f = j / m; h = w * float(np.interp(f, [0, .2, .45, .7, 1], [.3, .78, 1.0, .84, .05])) * .78
        for sg in (-1, 1): e = np.clip(int(j + h * sw / 3 * 1.6), 0, m - 1); M([P[j], (P[j] + P[e]) / 2 + N[j] * sg * h * .55, P[e] + N[e] * sg * h], r * .50, c, z - .1, a=.75, t=.75)


def tepalum(F, o, ang, L, w, z=0.0, arc=.5, tw=0.0, seed=0, mat="rose", mat2=None, prof=((0, .30), (.06, .52), (.18, .86), (.32, 1.0), (.52, .84), (.74, .48), (.90, .18), (1, .01)), rim=((1, .98, .96), .5, 4.0), base=.4, lv=None):
    """一瓣花：当中一道浅沟，两边鼓起来。ang 度，arc 翘几分，base 根上往 mat2 去几分。"""
    a = math.radians(ang); d, m = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)]); t, v = lin(0, 1, 64), lin(-1, 1, 37); T, V = np.meshgrid(t, v, indexing="ij"); wd = ndi.gaussian_filter1d(w * np.interp(t, *np.array(prof).T), 1.6); s_ = tw * L * np.sin(np.pi * t * .9) * t; O = np.zeros((64, 37, 3)); al = np.abs(V)
    O[..., :2] = np.asarray(o, float)[:2] + d * (L * (t - .08 * arc * t ** 3))[:, None, None] + m * (s_[:, None] + V * wd[:, None] * (1 + .02 * np.sin(T * 11 + seed) * al ** 3))[..., None]; O[..., 2] = z + .3 * L * arc * np.sin(np.pi * T) - .32 * L * arc * T ** 2.4 + wd[:, None] * (.58 * np.sin(np.pi * np.clip(al * .90 + .10, 0, 1)) ** .8 - .20 * np.exp(-(al / .16) ** 2))
    F.patch(O, mat, mat2, q=np.clip(base * 1.2 * np.clip(1 - T * 2.6, 0, 1), 0, 1) if mat2 else None, tone=-.035 * np.exp(-(((al * 3.4) % 1 - .5) / .14) ** 2) - .06 * np.exp(-(V / .08) ** 2) + .05 * T - .10 * np.clip(1 - T * 4.5, 0, 1), grain=(2.6, 20), ga=.04, rim=rim); lv is None or lev(F, lv)


def flosculus(M, c, r, z, g=None, col=("f0a4b4", "f4b4c0", "eb98aa"), dk="a84a68", lt=("f8c4cc", "fde8e6", "fffaf8"), cor="c04868", side=0.0, n=5):
    """一朵小五瓣：梅、樱、梨都照这个换颜色。side 侧过去几分。"""
    g = g or M.g; c = np.array(c, float); a0 = g.uniform(0, 6.283); ky = 1 - .45 * side
    for j in range(n):
        a = a0 + j * 2 * math.pi / n; d = np.array([math.cos(a), math.sin(a) * ky]); p = c + d * r * .60; h = np.array([-math.sin(a), math.cos(a) * ky]) * r * .16; li = -.5 * float(d @ np.array([.5, .7])); M([p - h + [1.2, 1.8], p + h + [1.2, 1.8]], r * .44, dk, z + j * .02, a=.8); M([p - h, p + h], r * .42, col[j % len(col)], z + .2 + j * .02, c2=lt[0]); M([p - h * 1.1 + d * r * .12, p + h * 1.1 + d * r * .14], r * .20, mixr(lt, np.clip(.5 + li, 0, 1)), z + .3 + j * .02, a=.9)
    M([c - [r * .06, 0], c + [r * .06, 0]], r * .17, cor, z + .6)
    for j in range(int(5 + r * .3)): a = g.uniform(0, 6.283); e = c + np.array([math.cos(a), math.sin(a) * ky]) * r * g.uniform(.34, .56); M([c, e], max(.7, r * .045), "fff0e8", z + .8); M([e - [.5, 0], e + [.5, 0]], max(1.2, r * .09), ("f4c450", "d89a2c")[j % 2], z + 1)


def squama(M, f, sz, z, c, fo=1.0):
    """一片鳞。f(a, b) 把鳞自己的坐标 (a 往尾巴，b 横着，都按 sz 算) 变成画布上的点；fo 侧过去几分。"""
    c = np.asarray(c, float); M([f(-.62, 0), f(-.1, 0), f(.34, 0)], max(1.4, sz * .50 * fo), c, z, l=1.0); h = lin(-1.45, 1.45, 7); M([f(.02 + .56 * math.cos(v), .56 * math.sin(v)) for v in h], max(.75, sz * .062), c * .40, z + .012, a=.92, l=.8); M([f(.02 + .44 * math.cos(v), .44 * math.sin(v)) for v in h[1:4]], max(.6, sz * .055), c * .35 + 255 * .65, z + .014, a=.85, l=1.2)
    if sz > 15: M([f(-.30, -.16), f(.08, -.18)], max(.6, sz * .07), c * .62 + 255 * .38, z + .013, a=.7, t=.5)


def pellis(M, P, r, z, st=5.4, dk=("cbb0bc", "bfa6b8", "d8c2c8"), md=("d4c2ce", "e4d6dc"), lt=("f4ecec", "fdf8f6"), hi=("ffffff",)):
    """一溜白毛边：一团灰粉的垫着，一根一根往外拖，最亮的压上头。"""
    g = M.g; C = resample(np.asarray(P, float), st)
    for c in C: M([c - [2, -1.5], c + [2, 1.5]], r * .98, dk[int(g.integers(len(dk)))], z)
    for w, col, a0, n in ((.52, md, 1.0, 4), (.42, lt, .92, 5), (.30, hi, .78, 3)):
        z += .3
        for c in C:
            for _ in range(n): a = g.uniform(0, 6.283); d = np.array([math.cos(a), math.sin(a)]); L = r * g.uniform(.7, 1.36) * a0; o = c + g.normal(0, r * .20, 2) - [r * .10, r * .16]; M([o, o + d * L * .55 + g.normal(0, 1, 2), o + d * L + [0, r * .10]], r * w * .42, hex_(col[int(g.integers(len(col)))]) * (1 - .22 * np.clip(d @ np.array([.55, .7]), 0, 1)), z, t=.75, l=1.25)


def pili(M, q, me, n, fld, L, r, z, dk=.72, lt=1.30, g=None, col=None):
    """一根一根的毛：颜色从那一点取，深的浅的错着。fld(p) 往哪边倒 (弧度)。"""
    g = g or M.g; I = np.isin(q.I, list(me) if isinstance(me, (set, tuple, list)) else [me]); ys, xs = np.nonzero(I); F = q.F
    for j in g.integers(0, len(ys), n):
        p = np.array([xs[j] / F.k + F.box[0], ys[j] / F.k + F.box[1]]); a = fld(p) + g.normal(0, .16); d = np.array([math.cos(a), math.sin(a)]); l = g.uniform(*L); w = np.array([-d[1], d[0]]) * g.normal(0, l * .10); f = g.random(); c = F.cf[ys[j], xs[j]] * 255; c = col(p, c) if col else c; M([p, p + d * l * .5 + w, p + d * l], g.uniform(*r), np.clip(c * (dk if f < .34 else lt if f > .72 else 1.0) + g.normal(0, 4, 3), 0, 255), z + g.random() * 2, t=.75, g=.15)


def gutta(M, c, r, z, tint=("5a84b4", "a8cce8", "e4f4fc")):
    """一滴水，尖朝上。"""
    c = np.array(c, float); O = np.vstack([[c + [0, -r * 1.7]], [c + [r * math.cos(a) * .92, r * math.sin(a)] for a in lin(-.5, math.pi + .5, 14)], [c + [0, -r * 1.7]]]); M([c + [0, -r * 1.1], c + [0, -r * .1]], r * .62, tint[1], z, t=.6); M([c + [-r * .2, r * .1], c + [r * .2, r * .12]], r * .80, tint[1], z, c2=tint[2]); M(O, max(.8, r * .12), tint[0], z + .2, a=.9); M([c + [-r * .42, -r * .1], c + [-r * .40, r * .34]], r * .16, "ffffff", z + .4); M([c + [r * .1, r * .62], c + [r * .5, r * .3]], r * .12, "ffffff", z + .4, a=.8)


def glow(M, c, R, n=70, z=4.0, ry=1.0, col=("ffe49a", "ffd880", "fff0bc"), a=.62, w=3.4, r0=.24, g=None):
    """光：一圈一圈短短的弧，越往外越淡。"""
    g = g or M.g; c = np.array(c, float)
    for i in range(n): k = math.sqrt(g.random()); r = R * (r0 + (1 - r0) * k); b = g.uniform(0, 6.283); d = g.uniform(8, 20) / max(r, 8); M([c + np.array([math.cos(b + v) * r, math.sin(b + v) * r * ry]) for v in (-d, 0, d)], w * g.uniform(.6, 1.2) * (1.15 - .5 * k), col[int(g.integers(len(col)))], z, a=round(a * (1.05 - .80 * k), 2), t=.6)


def filum(M, P, w, z, dk="6a3a10", md="d8a040", lt="fff0b8", tw=0.0):
    """一根线：深的垫着，中间一道，迎光一道；tw 给了就有拧纹。"""
    P = np.asarray(P, float); C = P if len(P) > 14 else S_(P); n = max(1, len(C) // 60); I = [np.unique(np.linspace(a * len(C) / n, min(len(C) - 1, (a + 1.06) * len(C) / n), 16).astype(int)) for a in range(n)]
    for J in I: M(C[J] + [w * .22, w * .34], w * 1.12, dk, z); M(C[J], w, md, z + .1); M(C[J] - [w * .24, w * .34], w * .36, lt, z + .2, a=.9)
    if tw:
        D = resample(C, tw); T, N = nrm(D); [M([D[k] - N[k] * w * .8 - T[k] * w * .5, D[k] + N[k] * w * .8 + T[k] * w * .5], w * .20, dk, z + .3, a=.7) for k in range(1, len(D) - 1)]


def apis(M, o, a, k, z, g=None, fl=1, ali=1.0, pol=("eeb440", "fbe08c")):
    """一只蜜蜂，侧着飞。o 胸口在哪儿，a 头朝哪边 (弧度)，k 大小，fl=-1 上下翻过来 (头朝左飞时用)，pol 腿上那团花粉。"""
    g = g or M.g; o = np.asarray(o, float); ca, sa = math.cos(a), math.sin(a); t = lambda P: np.array([o + k * np.array([x * ca - y * fl * sa, x * sa + y * fl * ca]) for x, y in P])
    for (r, tp, w, al, dz) in (((-3, -9), (-34, -40), 9.5, .62, -.6), ((-6, -8), (-46, -24), 7.4, .58, -.8)):          # 翅膀：薄，看得见脉
        b, e = np.array(r, float), np.array(tp, float) * ali; d = e - b; n = np.array([-d[1], d[0]]) / np.linalg.norm(d); O = [b + d * f + n * w * h for f, h in ((0, 0), (.3, .8), (.65, 1.0), (.92, .6), (1, 0), (.92, -.5), (.6, -.72), (.25, -.45), (0, 0))]; M(t([b, b + d * .5, b + d * .94]), w * .86 * k, "dfe6ee", z + dz, a=al, t=.35, l=.8); M(t(S_(O, d=2)[::5]), max(.7, .8 * k), "6a6478", z + dz + .1, a=.8); [M(t([b, b + d * .45 + n * w * h * .6, b + d * .88 + n * w * h]), max(.5, .5 * k), "8a8498", z + dz + .1, a=.7) for h in (-.35, .1, .5)]
    A_ = [(-9, 1), (-16, 3), (-24, 6), (-32, 10), (-38, 14)]; W_ = (8.6, 10.2, 9.8, 7.4, 2.6)          # 肚子一节黑一节黄
    for j in range(5):
        c0 = np.array(A_[j], float); w = W_[j]; d = np.array([-.92, .39]); n = np.array([.39, .92]); M(t([c0 - n * w * .72, c0 + d * 1.4, c0 + n * w * .72]), 4.6 * k, "2a1a10", z + .1 * j); M(t([c0 - n * w * .70 - d * 2.6, c0 - d * 1.6, c0 + n * w * .66 - d * 2.6]), 2.7 * k, "d8902c", z + .1 * j + .05, c2="f0b850"); M(t([c0 - n * w * .62 - d * 2.8, c0 - n * w * .12 - d * 2]), 1.1 * k, "fbe2a0", z + .1 * j + .06, a=.9)
    M(t([(-3, 0), (3, 0)]), 8.4 * k, "4a2c14", z + 1)
    for i in range(int(46 + 20 * k)): q = g.uniform(0, 6.283); r = math.sqrt(g.random()); p = np.array([1.5 + 9.5 * r * math.cos(q), 8.6 * r * math.sin(q)]); li = -.5 * p[1] / 9 + g.normal(0, .25); e = p + np.array([-3.6, g.uniform(-1.4, 1.4)]); M(t([p, e]), 1.15 * k, ("6a4420", "a87434", "dcac58", "f8dc98")[int(np.clip((li + .7) * 2.9, 0, 3))], z + 1.2 + r * .1, t=.6)
    M(t([(14, 1), (17, 3)]), 5.4 * k, "2a1a12", z + 1.1); M(t([(15.6, -.8), (17, 1.6)]), 2.0 * k, "120a0a", z + 1.3); M(t([(14.4, -2.6), (15.4, -3)]), .9 * k, "b89a7a", z + 1.4); [M(t([(17, -1.6), (22, -6 - 2 * j), (26 + j, -4 - 3 * j)]), .8 * k, "2a1a12", z + 1.2 - .5 * j) for j in (0, 1)]
    for x, dx in ((4, 7), (-1, 1), (-6, -7)): M(t([(x, 7), (x + dx * .4 + 1, 13), (x + dx, 17), (x + dx - 2, 21)]), 1.2 * k, "2a1a12", z - .4, t=.4)
    M(t([(-7, 13), (-9, 17)]), 2.6 * k, pol[0], z - .3, c2=pol[1])          # 腿上一团花粉


def implere(M, Y, r, c, z, ang=None, hue=3.0, over=1.24, g=None, **k):
    """一块平的多边形，并排几笔铺满。c 是颜色或 (点) → 颜色；ang 笔往哪边走 (弧度)，不给就顺着长的那边。"""
    from matplotlib.path import Path
    g = g or M.g; Y = np.asarray(Y, float); c0 = Y.mean(0)
    if ang is None: e = np.linalg.svd(Y - c0, full_matrices=False)[2][0]; ang = math.atan2(e[1], e[0])
    d = np.array([math.cos(ang), math.sin(ang)]); m = np.array([-d[1], d[0]]); a, b = (Y - c0) @ d, (Y - c0) @ m; pa = Path(Y); n = max(1, int(round((b.max() - b.min()) / (2 * r / over))))
    for j in range(n):
        o = b.min() + (j + .5) / n * (b.max() - b.min()); t = lin(a.min(), a.max(), max(12, int((a.max() - a.min()) / 1.6))); P = c0 + d * t[:, None] + m * o; lab, q = ndi.label(pa.contains_points(P))
        for l in range(1, q + 1):
            I = np.nonzero(lab == l)[0]
            if len(I) < 3: continue
            Q = P[I]; L = np.linalg.norm(Q[-1] - Q[0]); Q = Q if L < 2.2 * r else Q[int(r * .5 / 1.6):len(Q) - int(r * .5 / 1.6)]
            if len(Q) < 2: continue
            mid = Q[len(Q) // 2]; cc = c(mid) if callable(c) else c; cc = hex_(cc) if isinstance(cc, str) else np.asarray(cc, float); M([Q[0], mid, Q[-1]], r * g.uniform(.94, 1.08), cc + g.normal(0, hue, 3), z, **{**dict(t=.02), **k})


def lingua(M, b, w, h, z, bend=.3, col=("c8402c", "f0742c", "fba83c"), n=18, a=.95, g=None):
    """一舌火：底下圆，往上收成尖，身子拧一个弯。外头那圈颜色取 col 前头的，里头取后头的。"""
    g = g or M.g; b = np.asarray(b, float); t = lin(0, 1, 40); C = np.stack([b[0] + w * bend * (np.sin(t * 4.6) * 1.1 * t ** .7 + .5 * t ** 2), b[1] - h * t], 1); N = nrm(C)[1]; r = w * np.interp(t, [0, .06, .18, .34, .55, .76, .92, 1], [.30, .66, .96, 1.0, .74, .38, .13, .01])
    for u in g.permutation(lin(-.94, .94, n)):
        e = 1 - .30 * abs(u) ** 1.5 * g.uniform(.6, 1.2); m = int(39 * e); k = g.integers(1, 3)
        for v0 in lin(0, 1 - 1 / k, k): I = np.unique(np.clip(lin(v0 * m, min(m, (v0 + 1.16 / k) * m), 9).astype(int), 0, 39)); M(C[I] + N[I] * (r[I] * u)[:, None], w * 1.15 / n * g.uniform(.9, 1.25) + .8, mixr(col, np.clip(1.02 - abs(u) ** 1.4 * .96 - .10 * v0 + g.normal(0, .06), 0, 1)), z + (1 - abs(u)) * .5, t=.5 if v0 > 0 or k == 1 else .2, a=a, l=1.1)


def flamma(M, b, w, h, z, g=None, small=False):
    """一团火：b 火底下当中，w 半宽，h 高。外头红的几舌，当中黄的，最里头白的，底下一点青。"""
    g = g or M.g; b = np.asarray(b, float); O = ("c23a34", "e8603c", "f58a3e"); D = ("f0782c", "fba236", "fdc652"); I = ("fdc04c", "fee08a", "fff6cc")
    if small: lingua(M, b, w, h, z, .10, O, 11, .9, g); lingua(M, b + [0, -h * .02], w * .74, h * .84, z + 1, .10, D, 10, 1, g); lingua(M, b + [0, -h * .06], w * .46, h * .60, z + 2, .08, I, 8, 1, g); return
    for dx, hh, ww, bd, dy in ((-.56, .50, .42, -.42, .02), (.60, .56, .42, .46, .01), (-.24, .80, .58, .36, 0), (.26, .74, .56, -.34, 0), (.02, 1.0, .66, .30, .01)): lingua(M, b + [dx * w, -dy * h], w * ww, h * hh, z, bd, O, 15, .92, g)
    for dx, hh, ww, bd in ((-.40, .40, .34, -.36), (.42, .44, .34, .40), (-.10, .70, .50, .30), (.14, .60, .46, -.26)): lingua(M, b + [dx * w, -.02 * h], w * ww, h * hh, z + 1, bd, D, 13, 1, g)
    for dx, hh, ww, bd in ((-.16, .40, .32, .26), (.14, .46, .32, -.22), (0, .30, .34, .1)): lingua(M, b + [dx * w, -.03 * h], w * ww, h * hh, z + 2, bd, I, 11, 1, g)
    for i in range(8): u = g.uniform(-.8, .8); p = b + [u * w, -h * g.uniform(.72, 1.06) * (1 - .4 * abs(u))]; M([p, p + [.6, -.6]], w * g.uniform(.014, .030), ("f58a3e", "fdc652", "e8603c")[i % 3], z + 2.4)          # 火星


def penicillus(F, M, tip, end, w, z, wet=("8cb0d0", "c4dcec", "f4fbff"), lac=("3a0a14", "7e1c2c", "b43c46", "e08c88", "fbe0dc"), hair=("2a1610", "5a3624", "96683e", "cc9c68"), g=None):
    """一支细毛笔样的水彩笔：笔尖蘸着颜色，铜箍，漆过的杆，越往后越细。tip 笔尖，end 杆尾，w 杆最粗处半宽。"""
    g = g or M.g; a, b = np.asarray(tip, float), np.asarray(end, float); L = np.linalg.norm(b - a); d = (b - a) / L; n = np.array([-d[1], d[0]]); n = n if n[1] > 0 else -n; at_ = lambda l, o: a + d * l + n * o; h0, h1 = w * 5.6, w * 9.4; pr = lambda l: np.interp(l, [0, h0 * .30, h0 * .72, h0, h1, h1 + 1, L * .30, L * .62, L * .92, L], [.02, .52, .92, .74, .80, .92, 1.0, .74, .40, .22]) * w
    F.tube(np.array([[*at_(l, 0), z] for l in lin(h1, L, 60)]), [pr(l) for l in lin(h1, L, 30)], "lac_", n=13, grain=(20, 4)); lev(F, z); F.tube(np.array([[*at_(l, 0), z + 1] for l in lin(h0 * .92, h1, 20)]), [pr(l) for l in lin(h0 * .92, h1, 8)], "aurum2", n=13, grain=(4, 6)); lev(F, z + 1)
    for l in (h0 * 1.06, h0 * 1.14, h1 * .92, h1 * .97): M([at_(l, -pr(l)), at_(l + w * .22, 0), at_(l, pr(l))], w * .09, "5a3010", z + 24, t=.1); M([at_(l + w * .16, -pr(l) * .9), at_(l + w * .36, 0)], w * .08, "fff0b8", z + 24, a=.9)
    for i in g.permutation(64):                               # 笔毛
        o = g.uniform(-1, 1); l1 = h0 * g.uniform(.86, 1.0); l0 = h0 * abs(g.normal(0, .05)); f = lambda l: at_(l, o * pr(l)); M([f(l1), f((l1 + l0) / 2), f(l0)], w * .13, mixr(hair, np.clip(.52 - .42 * o + g.normal(0, .10), 0, 1)), z + 20 + g.random(), t=.5)
    for i in range(30): o = g.uniform(-1, 1); l1 = h0 * g.uniform(.24, .46); f = lambda l: at_(l, o * pr(l)); M([f(l1), f(l1 * .5), f(0)], w * .13, mixr(wet, np.clip(.5 - .45 * o + g.normal(0, .1), 0, 1)), z + 22 + g.random(), t=.5, a=.9)          # 蘸着的颜色
    for l0, l1, o, r in ((h1 + w, L * .34, -.42, .15), (L * .42, L * .66, -.40, .10)): M([at_(l, o * pr(l)) for l in lin(l0, l1, 8)], w * r, lac[-1], z + 24, a=.85, t=.7)
    for l in (L * .13, L * .145): M([at_(l, -pr(l) * .96), at_(l + w * .2, 0), at_(l, pr(l) * .96)], w * .07, "f0d088", z + 25, t=.1)


materia("lac_", "3a0a14 6e1626 a02c3a cc5a60 e89c98 fadad4 fffaf8", ink="2a060e", gloss=.40, soft=.8); RAD["lac_"] = 5; SEG["lac_"] = 90; TIP["lac_"] = dict(g=.06, d=.01)


materia("cutis", "3a0e1a 7a2a34 b4504e d88270 f0b29c fadaca fff5ee", ink="3a0c18", gloss=.16, lift=.02, soft=.85); materia("cutis2", "5a2030 9a4850 cc7c74 e8ac9c f8d4c4 fdece2 fffaf6", ink="3a0c18", gloss=.14, lift=.04, soft=.8); RAD.update(cutis=9, cutis2=8); SEG.update(cutis=62, cutis2=56); TIP.update({n: dict(g=.08, d=.02) for n in ("cutis", "cutis2")})


def volve(P, r0, turn, dirc, n=90):
    """手臂的梢：顺着原来的方向卷进去。dirc 1 顺时针，-1 逆时针。"""
    p = np.array(P[-1], float); d = p - np.array(P[-5], float); d /= np.linalg.norm(d); c = p - r0 * dirc * np.array([d[1], -d[0]]); a0 = math.atan2(*(p - c)[::-1]); f = lin(0, 1, n)[1:]; return [tuple(c + np.array([math.cos(a0 + dirc * q * turn * 6.283), math.sin(a0 + dirc * q * turn * 6.283)]) * r0 * (1 - q) ** .95) for q in f]


def bracchium(F, M, P, sp, r0, z, side, g, rt=3.2, mat="cutis", mat2="cutis2", dk="5a1c26", lt="fbe4d6"):
    """章鱼的一条手臂：粗着出来，细着卷进去；吸盘两排，一个比一个小。sp (半径, 转几圈, 方向) 是梢上那个卷。"""
    A = spl(P, False, 3); A = [tuple(v) for v in A] + (volve(A, *sp) if sp else []); C = resample(np.array(A), 4.0); n = len(C); L = alen(C)[-1]; t = lin(0, 1, n); R = rt + (r0 - rt) * (1 - t) ** 1.15; N = ndi.gaussian_filter1d(nrm(C)[1], 3, axis=0) * side; th = lin(-np.pi / 2, np.pi / 2, 21); T, H = np.meshgrid(t, th, indexing="ij"); wr = 1 + .012 * np.sin(T * L / 9) * np.cos(H); O = np.zeros((n, 21, 3)); O[..., :2] = C[:, None] + N[:, None] * (np.sin(H) * R[:, None] * wr)[..., None]; O[..., 2] = z + np.cos(H) * R[:, None]
    q = np.clip((np.sin(H) - .10) / .5, 0, 1); F.patch(O, mat, mat2, q=q * .9, tone=.05 * np.sin(T * L / 7) * np.cos(H) - .05 * q + .03 * np.sin(T * 31 + H * 3), grain=(12, 5), ga=.06); zz = 100 + z; lev(F, zz)
    s = 14.0; k = 0
    while s < L - 6:                                          # 吸盘
        i = int(s / L * (n - 1)); r = R[i]; e = max(1.5, r * .235)
        for o in ((.40, .78) if r > 11 else (.62,)):
            off = e * .9 * (1 if o > .5 else -1) if r > 11 else 0; j = int(np.clip(i + off / L * n, 0, n - 1)); c = C[j] + N[j] * r * o; d = (C[min(n - 1, j + 2)] - C[max(0, j - 2)]); d = d / (np.linalg.norm(d) + 1e-9); sq = max(.35, math.sqrt(max(0, 1 - o * o)) + .12); ex, ey = d * e, N[j] * e * sq
            if e > 3.0: M([c + ex * math.cos(v) + ey * math.sin(v) + [.6, 1.0] for v in lin(0, 6.4, 10)], e * .40, dk, zz + 2.2); M([c + ex * math.cos(v) + ey * math.sin(v) for v in lin(0, 6.4, 10)], e * .34, lt, zz + 2.4, c2="f2c4b0"); M([c - ex * .24, c + ex * .24], e * sq * .46, "8c3a42", zz + 2.6)
            else: M([c - ex * .3, c + ex * .3], e * .9, lt, zz + 2.4, c2="f2c4b0")
        s += max(4.4, r * .56)
    for i in range(int(L / 13)):                              # 背上的斑
        j = int(g.uniform(.0, .90) * (n - 1)); r = R[j]; o = g.uniform(-.88, .02); c = C[j] + N[j] * r * o; r > 7 and M([c, c + g.normal(0, 1.4, 2) + [.6, 0]], g.uniform(.05, .13) * r + 1, ("f8d0bc", "7a2a34", "fbe4d6", "9a3c44")[int(g.integers(4))], zz + 1.6, a=.8)
    return C, R


def nubes(M, c, w, g, z, dk=.0, ct=1.0):
    """一朵云，肚子灰一点。c 当中，w 半宽，dk 再暗几分，ct 一团一团分得多清楚。"""
    c = np.asarray(c, float)
    for dx, dy, r in ((-.72, .10, .30), (.74, .12, .28), (-.38, -.12, .40), (.40, -.08, .38), (0, -.26, .44), (.05, .14, .42), (-.30, .20, .30), (.36, .22, .28)):
        b = c + np.array([dx, dy]) * w
        for i in range(26): k = math.sqrt((i + .5) / 26); a = i * 2.4 + dx * 9; p = b + r * w * k * np.array([math.cos(a), math.sin(a) * .80]); li = .86 - dk - ct * (.34 * k * math.sin(a + .5) + .30 * (dy + .1)) + g.normal(0, .05); M([p + [-r * w * .16, r * w * .03], p, p + [r * w * .16, r * w * .04]], r * w * .17, mixr(("5e6c90", "94a2be", "ccc8d4", "f0e2e2", "fffaf6", "ffffff"), np.clip(li, 0, 1)), z + (dy + .3) * .6 + (1 - k) * .1, t=.25)


def cumulus(M, PU, g, z, col=("7482b2", "9ca4c8", "c2bed8", "e2d8e4", "faf2f0", "ffffff"), dk=.0):
    """一大朵一团一团的云：PU [(x, y, r)]，先给的在后头。每一团顶上亮，肚子发蓝，笔顺着圆走。"""
    for j, (x, y, r) in enumerate(PU):
        n = int(26 + r * .9); c = np.array([x, y], float)
        for i in range(n): k = math.sqrt((i + .5) / n); a = i * 2.4 + j; d = np.array([math.cos(a), math.sin(a) * .92]); u = np.array([-math.sin(a), math.cos(a) * .92]); t = k * (d @ np.array([.34, .94])); li = 1.0 - dk - .96 * np.clip((t + .26) / 1.05, 0, 1) + .05 * (t < -.4) + g.normal(0, .045); p = c + d * r * k; l = r * (.17 + .10 * k); M([p - u * l + (c - p) * .04, p, p + u * l + (c - p) * .04], r * .155, mixr(col, np.clip(li, 0, 1)), z + j * .5 + (1 - k) * .2, t=.35, l=1.0)


def nix(M, c, R, st, rot, z, g):
    """一片雪。st 1–6 长到第几步：先是一块六角的薄片，再从六只角上伸出手臂。"""
    c = np.asarray(c, float); h = (1, .60, .42, .30, .23, .19)[st - 1]; X = lambda P, a: c + R * (np.asarray(P, float) @ rot2(a)); DK, MD, LT = "4a7cb4", "a8d0ec", "ffffff"
    SEG_ = {1: [], 2: [((h * .9, 0), (.92, 0), .17)], 3: [((h * .9, 0), (.92, 0), .13), ((.66, 0), (.66 + .13, .22), .09)], 4: [((h * .9, 0), (.93, 0), .10), ((.46, 0), (.46 + .15, .26), .07), ((.70, 0), (.70 + .10, .17), .07)], 5: [((h * .9, 0), (.95, 0), .075), ((.36, 0), (.36 + .16, .28), .055), ((.54, 0), (.54 + .15, .26), .055), ((.73, 0), (.73 + .10, .17), .05)], 6: [((h * .9, 0), (.97, 0), .058), ((.27, 0), (.27 + .11, .19), .040), ((.39, 0), (.39 + .19, .33), .042), ((.53, 0), (.53 + .175, .30), .042), ((.67, 0), (.67 + .13, .22), .040), ((.80, 0), (.80 + .08, .14), .038), ((.49, .173), (.49 + .10, .173), .028), ((.62, .156), (.62 + .10, .156), .028), ((.45, .104), (.45 + .01, .20), .026)]}[st]
    for k in range(6):
        a = rot + k * math.pi / 3; li = .5 - .5 * math.sin(a + .6)
        for p, q_, w in SEG_:
            for s in ((1, -1) if q_[1] else (1,)): L = X([(p[0], p[1] * s), (q_[0], q_[1] * s)], a); w_ = max(1.0, w * R); M(L + [w_ * .10, w_ * .16], w_ * 1.28 + .5, DK, z, t=.12, l=1.0); M(L, w_ * .92, mixr(("7cb4dc", "bcdcf0", "eef8fe"), li), z + .3, t=.12, l=1.0); M(L - [w_ * .22, w_ * .26], max(.7, w_ * .30), LT, z + .6, a=.95, t=.3, l=1.0)
        tp = {2: .16, 3: .15, 4: .11, 5: .075, 6: .055}.get(st, 0)
        if tp: H = X([(1 - tp * .5 + tp * math.cos(v), tp * math.sin(v)) for v in lin(0, 2 * math.pi, 7)], a); implere(M, H[:-1], max(1.2, tp * R * .30), mixr(("8cc0e4", "d0e8f6", "ffffff"), li), z + .7, ang=a, hue=1); M(H, max(.8, tp * R * .16), DK, z + .8, t=0, l=1.0)
    H = X([(h * math.cos(v), h * math.sin(v)) for v in lin(0, 2 * math.pi, 7)], rot); ce = c
    for k in range(6): o = rot + (k + .5) * math.pi / 3; facies(M, np.array([ce, ce + .06 * (H[k + 1] - H[k])]), np.array([H[k], H[k + 1]]), mixr(("6ca8d8", "a8d2ee", "dceefa", "ffffff"), np.clip(.52 - .46 * math.sin(o + .7), 0, 1)), z + 1, r=max(1.6, h * R * .09), jit=5, t=.05)
    M(H, max(1.0, R * .030), DK, z + 1.4, t=0, l=1.0); K = X([(h * .56 * math.cos(v), h * .56 * math.sin(v)) for v in lin(0, 2 * math.pi, 7)], rot); M(K, max(.8, R * .018), "ffffff", z + 1.5, t=0, l=1.0); st > 2 and [M(X([(h * .56, 0), (h, 0)], rot + k * math.pi / 3), max(.7, R * .014), "5c94c8", z + 1.5, a=.8, l=1.0) for k in range(6)]


CAPUT_F = [(0, -100), (40, -104), (84, -86), (118, -44), (128, 6), (120, 52), (86, 92), (40, 112), (0, 118), (-40, 112), (-86, 92), (-120, 52), (-128, 6), (-118, -44), (-84, -86), (-40, -104)]          # 正脸的猫头，半宽 128


def vultus_felis(M, X, k, z, g, dk="2a1814", pk="c47c74", pl="f4b8b0", lt="fdf0dc", os=True):
    """一张闭着眼的猫脸：两道弧，一只鼻子，嘴是倒着的 Y。X 把 CAPUT_F 那套坐标搬到画布上。"""
    for s in (-1, 1):
        A = X([(s * 82, -14), (s * 68, 0), (s * 50, 5), (s * 34, -1), (s * 26, -12)]); M(A, 4.6 * k, dk, z, t=.45, l=1.0); M(A + [0, -5.4 * k], 3.0 * k, lt, z - .1, a=.9, t=.6); M(X([(s * 26, -12), (s * 20, -4)]), 2.4 * k, dk, z, t=.6); [M(X([(s * u, v), (s * (u + 3), v + 8)]), 1.5 * k, dk, z, t=.6) for u, v in ((76, -4), (66, 3), (54, 6))]
        os and M(X([(0, 44), (s * 5, 54), (s * 18, 60), (s * 32, 55)]), 2.8 * k, dk, z, t=.5, l=1.0)
    implere(M, X([(-15, 22), (15, 22), (11, 33), (0, 41), (-11, 33)]), 2.6 * k, lambda p: mixr((pk, pl), g.uniform(0, .8)), z + .2, ang=0); M(X([(-16, 22), (-11, 34), (0, 42), (11, 34), (16, 22)]), 1.8 * k, dk, z + .3, t=.2, l=1.0); M(X([(-9, 25), (6, 24)]), 2.2 * k, "fff0ea", z + .4, a=.8, t=.5); M(X([(0, 40), (0, 46)]), 2.0 * k, dk, z, t=.2)


def vibrissae(M, X, w, n, z, c="fffaf0", dk="6a4e44"):
    """猫的胡须。"""
    for s in (-1, 1):
        for i in range(n): a = -.30 + .22 * i; e = np.array([s * (44 + 130 * math.cos(a)), 58 + 104 * math.sin(a)]); W = S_(X([(s * 40, 46 + 5 * i), tuple((e + [s * 40, 40]) / 2 + [0, -8]), tuple(e)]), d=4); M(W[::4] + [.8, 1.2], w * 1.1, dk, z, a=.6, t=.6); M(W[::4], w, c, z + .2, t=.6)


def umbra(K, E, c=(150, 104, 122)):
    """落在纸上的影子：淡，化开的。E [(x0, x1, y, 高, 深)]。"""
    im = Image.new("L", (int(W * K), int(H * K)), 0); d = ImageDraw.Draw(im)
    for x0, x1, y, h, v in E: d.ellipse([x0 * K, (y - h) * K, x1 * K, (y + h) * K], fill=int(v))
    a = ndi.gaussian_filter(np.asarray(im, np.float32), (3 * K, 11 * K)); L = np.zeros((*a.shape, 4), np.float32); L[..., :3] = c; L[..., 3] = a; return Image.fromarray(L.clip(0, 255).astype(np.uint8), "RGBA")


def forma_sola(F, base): im = visus(F); im.save(base + "-形.png"); return im


class _FL:
    def __init__(s, F, f, k): s.__dict__.update(F=F, f=f, k_=k)
    def __getattr__(s, n): return getattr(s.F, n)
    def __setattr__(s, n, v): setattr(s.F, n, v)
    def patch(s, P, *a, **kw): P = np.asarray(P, float).copy(); P[..., :2] = s.f(P[..., :2]); P[..., 2] *= s.k_; return s.F.patch(P, *a, **kw)
    def tube(s, *a, **kw): return Forma.tube(s, *a, **kw)
    def plate(s, poly, z, bev, mat, *a, **kw): return s.F.plate(s.f(poly), z, bev * s.k_, mat, *a, **kw)


class _ML:
    def __init__(s, M, f, k): s.__dict__.update(M=M, f=f, k_=k)
    def __getattr__(s, n): return getattr(s.M, n)
    def __call__(s, P, r, *a, **kw): return s.M(s.f(np.asarray(P, float)[:, :2]), r * s.k_, *a, **kw)


def loca(F, M, k=1.0, o=(0, 0), d=(0, 0), rot=0.0):
    """整样东西搬个地方：以 o 为准，放大 k 倍，转 rot，再挪 d。返回一对 (F, M)，原来的函数照旧用原来的坐标画；第三样是搬点的函数。"""
    o, d = np.asarray(o, float), np.asarray(d, float); c, s = math.cos(rot) * k, math.sin(rot) * k; R = np.array([[c, s], [-s, c]]); f = lambda P: (np.asarray(P, float) - o) @ R + o + d; return _FL(F, f, k), _ML(M, f, k), f


def secare(Y, x0, side=1):
    """多边形只留 x > x0 那一半 (side -1 留左边)。"""
    Y = np.asarray(Y, float); o = []
    for a, b in zip(Y, np.roll(Y, -1, 0)):
        A, B = (a[0] - x0) * side >= 0, (b[0] - x0) * side >= 0; A and o.append(a); A != B and o.append(a + (b - a) * (x0 - a[0]) / (b[0] - a[0]))
    return np.array(o)
