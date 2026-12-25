"""示例：夜里开的花 (The Flower That Opens at Night) —— 达尔文见过一根一尺半长距的马达加斯加兰花，
推测必有一种舌头同样长的蛾子为它传粉；几十年后，果然找到了。蜜藏在距的最底下，天蛾悬着，舌头刚好够得着。

    python3 -I examples/night_bloom.py <前缀> <K>
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "oleum"))
from ictus import *

materia("stella", "56684a 87986e b4c096 d6dcba ecedd8 f9f8ee ffffff", ink="465238", gloss=.14, lift=.08, soft=.65); materia("calcar", "34562c 5f8446 90b06e bed29c dfeac6 f3f8e4 fffffa", ink="30482a", gloss=.22, lift=.05); materia("mel", "7a4410 b4741c dca23c f2c868 fbe4a0 fff4d2 fffdf4", ink="5a3410", gloss=.3, lift=.10)
materia("lorum", "0e2c20 1c4a30 32693e 56904e 88b46c c0d89c f2f8de", ink="13301e", gloss=.30, lift=.02, soft=.8); materia("nerv", "2a5a34 4a7e46 74a05c a4c480 cee0ac eaf3d2 fcfff2", ink="13301e", gloss=.20, lift=.03); materia("radix", "5a6458 848e80 aab2a2 ccd2c2 e4e8dc f4f6f0 ffffff", ink="4a544a", gloss=.10)
materia("tinea", "24120e 4c2a20 7c4c3a aa745a d0a282 eed0b0 fcf0de", ink="1e0e0a", gloss=.08, lift=.02, soft=.8); materia("tinea2", "4a2c24 7c5242 aa7e66 d0a68a ebcdb0 f9e9d4 fffaf2", ink="2a140e", gloss=.08, lift=.05, soft=.7); materia("flava", "4c2c10 845420 b8843a dcb060 f2d494 fbecc6 fffaec", ink="2a140e", gloss=.08, lift=.05, soft=.7)
RAD.update(stella=10, calcar=5.5, mel=5, lorum=11, nerv=8, radix=5, tinea=6.5, tinea2=7, flava=7); SEG.update(stella=80, calcar=110, mel=60, lorum=100, nerv=90, radix=60, tinea=40, tinea2=56, flava=50); TIP.update({n: dict(g=.08, d=.02) for n in ("stella", "calcar", "mel", "lorum", "nerv", "radix", "tinea", "tinea2", "flava")})
lin = np.linspace


def tepalum(F, o, ang, L, w, z=0, arc=.5, tw=0.0, seed=0, prof=None, twist=0.0):
    """一瓣：厚的，蜡一样，当中一道浅沟，两边鼓起来，梢上尖。"""
    a = math.radians(ang); d, m = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)]); t, v = lin(0, 1, 64), lin(-1, 1, 37); T, V = np.meshgrid(t, v, indexing="ij"); pr = prof or [(0, .30), (.06, .52), (.18, .86), (.32, 1.0), (.52, .84), (.74, .48), (.90, .18), (1, .01)]; wd = w * np.interp(t, *np.array(pr).T); wd = ndi.gaussian_filter1d(wd, 1.6); s_ = tw * L * np.sin(np.pi * t * .9) * t; O = np.zeros((64, 37, 3)); fw = np.cos(twist * t)[:, None]
    O[..., :2] = np.asarray(o, float)[:2] + d * (L * (t - .08 * arc * t ** 3))[:, None, None] + m * (s_[:, None] + V * fw * wd[:, None] * (1 + .02 * np.sin(T * 11 + seed) * np.abs(V) ** 3))[..., None]; al = np.abs(V)
    O[..., 2] = z + 56 * arc * np.sin(np.pi * np.clip(T, 0, 1)) - 60 * arc * T ** 2.4 + wd[:, None] * (.58 * np.sin(np.pi * np.clip(al * .90 + .10, 0, 1)) ** .8 - .20 * np.exp(-(al / .16) ** 2) + V * np.sin(twist * T)); ve = np.exp(-(((al * 3.4) % 1 - .5) / .14) ** 2)
    F.patch(O, "stella", "calcar", q=np.clip(.46 * np.clip(1 - T * 3.0, 0, 1) + .22 * np.exp(-(V / .06) ** 2) * (1 - T * .5) + .34 * np.clip((T - .88) / .12, 0, 1), 0, 1), tone=-.035 * ve - .06 * np.exp(-(V / .08) ** 2) + .05 * T - .12 * np.clip(1 - T * 4.5, 0, 1), grain=(2.6, 20), ga=.04, rim=((1.0, 1.0, .96), .5, 5.0))


def folium_lorum(F, sp, w, z=0, seed=0, side=1):
    """带子一样的厚叶，梢上分成两个圆角。"""
    P = resample(spl(sp, False, 3), 3.0); n = len(P); t = lin(0, 1, n); N = ndi.gaussian_filter1d(nrm(P)[1], 6, axis=0); wd = w * np.interp(t, [0, .05, .24, .50, .74, .90, .97, 1], [.52, .66, .96, 1.0, .82, .48, .22, .02]); v = lin(-1, 1, 37); T, V = np.meshgrid(t, v, indexing="ij"); al = np.abs(V); cut = np.ones_like(V); Te = T * cut; at_ = lambda a: np.interp(Te, t, a); O = np.zeros((n, 37, 3)); O[..., 0] = at_(P[:, 0]) + at_(N[:, 0]) * V * at_(wd); O[..., 1] = at_(P[:, 1]) + at_(N[:, 1]) * V * at_(wd)
    O[..., 2] = z + wd[:, None] * (.44 * np.sin(np.pi * np.clip(al * .92 + .05, 0, 1)) ** .8 - .20 * np.exp(-(al / .10) ** 2) + .50 * V * side) + 5 * np.sin(T * 4 + seed); F.patch(O, "lorum", "nerv", q=np.clip(.9 * np.exp(-(al / .05) ** 2) + .4 * (al > .95), 0, 1), tone=.03 * np.sin(al * 34 + seed) - .05 * (1 - T), grain=(3, 16), ga=.045)


def tinea(F, M, o, k, g, rot=0.0):
    """悬着的天蛾，从旁边看。o 是头，脸朝左。"""
    a = math.radians(rot); ca, sa = math.cos(a), math.sin(a); t = lambda P: np.array([(o[0] + (x * ca - y * sa) * k, o[1] + (x * sa + y * ca) * k) for x, y in P])
    def wing(le, tr, mat, zz, tone=0.0):
        A, B = [resample(spl([tuple(p) for p in t(q)], False, 3), 2.0) for q in (le, tr)]; m = 80; I = lambda P: P[np.linspace(0, len(P) - 1, m).astype(int)]; A, B = I(A), I(B); v = lin(0, 1, 41)[None, :, None]; P = np.zeros((m, 41, 3)); P[..., :2] = A[:, None] * (1 - v) + B[:, None] * v; V = v[..., 0] * np.ones((m, 1)); T = lin(0, 1, m)[:, None] * np.ones((1, 41)); P[..., 2] = zz + 14 * np.sin(np.pi * V) + 8 * T + 3 * np.sin(V * 20 + T * 3); F.patch(P, mat, tone=tone - .05 * np.exp(-(((V * 8) % 1 - .5) / .13) ** 2) + .07 * T - .06 * V, grain=(4, 14), ga=.06); return lambda u, v_: P[int(np.clip(u, 0, 1) * (m - 1)), int(np.clip(v_, 0, 1) * 40), :2]
    def orn(q, z, dk, md, lt, n=9, bands=((.30, 7), (.56, 8), (.80, 8))):          # 翅膀上的脉和一道一道的波纹
        for j in range(n): v = (j + .4) / n; M([q(u, v) for u in (.05, .3, .55, .8, .965)], 1.5 * k, md, z, a=.8, t=.3)
        for u0, w in bands:                                   # 一道一道的暗纹，化开的，当中走两根细的波纹
            wv = lambda v, o=0.0: q(u0 + o + .014 * math.sin(v * 21 + u0 * 9) + .05 * (v - .5) ** 2, v)
            for e in (-.022, .0, .022): M([wv(v, e) for v in lin(.07, .93, 14)], w * 1.0 * k, md, z + .6, a=.30, l=.8)
            for e, col, r_ in ((-.034, dk, .30), (.030, dk, .26), (.046, lt, .22)): M([wv(v, e) for v in lin(.03, .97, 22)], w * r_ * k, col, z + 1, a=.8, t=.2)
        for _ in range(40): p = q(g.uniform(.06, .96), g.uniform(.04, .96)); M([p, p + g.normal(0, 3, 2)], g.uniform(1.2, 2.6) * k, (dk, md, lt)[int(g.integers(3))], z + .5, a=.8)
        for j in range(n): v0, v1 = j / n + .01, (j + 1) / n - .01; M([q(.985, v0), q(.985, (v0 + v1) / 2), q(.985, v1)], 2.6 * k, dk if j % 2 else lt, z + 1.4)
    f1 = wing([(58, -22), (0, -130), (-62, -262), (-104, -396)], [(104, -20), (104, -104), (74, -196), (4, -296), (-104, -396)], "tinea", -60, tone=-.10); orn(f1, 30, "1e0e0a", "3c2018", "b88a6c", 8)
    h2 = wing([(104, -8), (190, -70), (276, -126), (344, -146)], [(126, 14), (204, 26), (292, -8), (336, -70), (344, -146)], "flava", -30, tone=-.02); orn(h2, 60, "24120e", "7c4c2a", "fbe6b8", 7, ((.52, 11), (.82, 17)))
    f2 = wing([(78, -30), (112, -168), (194, -306), (312, -414)], [(128, -10), (206, -58), (288, -140), (318, -260), (312, -414)], "tinea2", 0); orn(f2, 90, "2e1812", "6a4030", "fbe8d0", 10); p = f2(.46, .34); M([p, p + [2, 1]], 6 * k, "fff6e6", 92); M([p + [-1, 1], p + [3, 2]], 3 * k, "2e1812", 92.2)
    C = np.array(spl([tuple(p) for p in t([(112, 6), (178, 26), (250, 62), (318, 108), (352, 134)])], False, 2)); n_ = nrm(C)[1]; n_ = n_ * np.where(n_[:, 1:] > 0, 1, -1); m = len(C); T, V = np.meshgrid(lin(0, 1, m), lin(-1.4, 1.4, 9), indexing="ij"); R = [38 * k, 41 * k, 36 * k, 25 * k, 6 * k]; rr = np.interp(lin(0, 1, m), lin(0, 1, 5), R)          # 肚子
    F.tube(C, R, "tinea2", z=30, tone=-.10 + .0 * T, grain=(7, 4))
    for j in range(7):
        i = int((.08 + .125 * j) * m); r = rr[i]; d = C[min(m - 1, i + 5)] - C[i]; d = d / (np.linalg.norm(d) + 1e-9); M([C[i] - n_[i] * r, C[i] + d * r * .22, C[i] + n_[i] * r], 2.8 * k, "24120e", 130); M([C[i] - n_[i] * r * .95 + d * 4 * k, C[i] + d * (r * .22 + 4 * k), C[i] + n_[i] * r * .95 + d * 4 * k], 1.4 * k, "f9e6cc", 130.3)
        i2 = min(m - 1, i + int(.055 * m)); c = C[i2] - n_[i2] * rr[i2] * .18; M([c - d * 5 * k, c + d * 5 * k], rr[i2] * .34, "24120e", 131); M([c - d * 4 * k, c + d * 4 * k], rr[i2] * .25, "eeb23c", 131.4, c2="fbd878"); M([c - d * 3 * k - [0, 2], c + [0, -2.5]], rr[i2] * .09, "fff0b8", 131.7, l=1.4)
    for _ in range(420):                                      # 胸口和头上的绒
        q = g.uniform(0, 6.283); r = math.sqrt(g.random()); x, y = 66 + 62 * r * math.cos(q), 4 + 43 * r * math.sin(q); lt = -.5 * (y - 4) / 43 - .2 * (x - 66) / 62 + g.normal(0, .22); c = ("3c2018", "6a4030", "a07258", "d0a684", "f3dcc0")[int(np.clip((lt + .75) * 3.2, 0, 4))]; p = t([(x, y)])[0]; e = t([(x + g.uniform(12, 24), y + g.uniform(-2, 9))])[0]; M([p, (p + e) / 2 + g.normal(0, 1, 2), e], g.uniform(2.6, 4.4) * k, c, 140 + r, t=.6, g=.2)
    for _ in range(130): q = g.uniform(0, 6.283); r = math.sqrt(g.random()); x, y = 6 + 27 * r * math.cos(q), 0 + 24 * r * math.sin(q); lt = -.5 * y / 24 + g.normal(0, .2); c = ("4c2a20", "845a44", "b88e70", "e4c4a2", "fbecd6")[int(np.clip((lt + .7) * 3.2, 0, 4))]; p = t([(x, y)])[0]; e = t([(x + g.uniform(9, 17), y + g.uniform(-3, 5))])[0]; M([p, e], g.uniform(2.2, 3.6) * k, c, 145, t=.6)
    for w0, c, z in ((15, "120a10", 150), (12.4, "2e1c2c", 150.2)): M([t([(-1, 1)])[0], t([(1, 2)])[0]], w0 * k, c, z)          # 眼睛：黑的，一弯灰边，不点亮
    M(t([(-11, -3), (-6, -9), (2, -11)]), 1.8 * k, "8a7688", 150.6, t=.3); M(t([(-10, 13), (2, 16), (12, 11)]), 2.6 * k, "f0d8ba", 150.4, t=.3)
    for P in (((2, -20), (-24, -70), (-70, -112), (-116, -136)), ((12, -22), (0, -80), (-28, -136), (-64, -176))): C2 = np.array(spl([tuple(p) for p in t(P)], False, 3)); M(C2[::3], 4.0 * k, "3c2018", 120, t=.45); M(C2[::3] + [-.6, -.8], 2.2 * k, "d8b48c", 120.4, t=.45)          # 触角
    for P in (((40, 40), (18, 66), (-10, 78)), ((66, 46), (54, 78), (34, 96)), ((92, 44), (96, 76), (84, 98))): M(t(P), 4.4 * k, "4c2a20", 118, t=.5); M(t(P) + [-1, -1], 2 * k, "c89a78", 118.4, t=.5)
    M(t([(-20, 6), (-30, 10)]), 7 * k, "a87c60", 146, c2="e8ccae"); return t([(-28, 9)])[0]


def build(M):
    F = Forma((30, 0, 2620, 930)); g = np.random.default_rng(9); O_ = np.array([720.0, 356.0])
    for P, w, z, sd, si in (([(216, 840), (292, 660), (258, 430), (96, 250)], 40, -60, 1, 1), ([(196, 866), (160, 730), (96, 640), (40, 600)], 30, -66, 2, 1), ([(232, 850), (420, 748), (620, 760), (800, 884)], 40, -52, 3, -1), ([(224, 832), (360, 640), (500, 574), (664, 640)], 34, -58, 4, -1)): folium_lorum(F, P, w, z, sd, si)
    F.tube(spl([(150, 902), (206, 866), (246, 816)], False, 3), [22, 24, 20], "nerv", z=-70, grain=(3, 4))
    F.tube(spl([(236, 820), (330, 640), (520, 470), tuple(O_ + [-6, 20])], False, 3), [13, 12, 11, 12], "nerv", z=-62, grain=(6, 3))
    # 距：从花心背后出来，拖得很长，最底下一截有蜜
    S = np.array(spl([tuple(O_ + [2, 30]), (752, 560), (850, 720), (1040, 812), (1290, 822), (1530, 760), (1740, 650), (1860, 606)], False, 3)); n = len(S); T = lin(0, 1, n)[:, None] * np.ones((1, 9)); F.tube(S, [21, 15, 12.5, 11.5, 11, 11, 11.5, 11], "calcar", z=-40, mat2="mel", q=np.clip((T - .86) / .035, 0, 1), tone=.02 * np.sin(T * 200), grain=(14, 3), tip=(0, .02))
    for ang, L, w, arc, tw, sd in ((-98, 318, 58, .5, .02, 1), (142, 322, 55, .52, .05, 4), (38, 322, 55, .52, -.05, 5), (-166, 326, 50, .5, -.03, 2), (-20, 328, 50, .5, .03, 3)): tepalum(F, O_, ang, L, w, z=6 + 3 * sd, arc=arc, tw=tw, seed=sd)
    tepalum(F, O_ + [0, 6], 90, 290, 96, z=46, arc=.62, seed=8, prof=[(0, .34), (.05, .60), (.16, .92), (.30, 1.0), (.48, .84), (.64, .48), (.78, .20), (.90, .09), (1, .01)])          # 唇瓣：心形，梢上一个尖
    c = O_ + [0, 6]                                           # 花心：距的入口，和上头一只小小的蕊柱
    for r, col, z in ((25, "3c5a2a", 260), (19, "243c1c", 260.4), (12, "122212", 260.8)): M([c + [-r * .22, 20], c + [r * .22, 20]], r, col, z)
    M([c + [-30, 4], c + [-22, 34], c + [0, 48]], 6, "f4f6e2", 261, t=.4); M([c + [30, 4], c + [22, 34], c + [0, 48]], 6, "b8c69a", 261, t=.4)
    for dx, col in ((-13, "ffffff"), (12, "cdd6b4"), (-1, "eef0dc")): M([c + [dx, -26], c + [dx * .9, -8], c + [dx * .7, 8]], 12, col, 262 + (dx == -1) * .3)
    M([c + [-7, 6], c + [-6, 11]], 5, "e8b844", 263); M([c + [6, 6], c + [6, 11]], 5, "d09a30", 263)
    h = tinea(F, M, (1990.0, 486.0), .98, g, rot=4)
    L_ = np.array(spl([tuple(h), (1840, 470), (1560, 372), (1240, 300), (980, 312), (800, 352), tuple(c + [6, 24])], False, 3)); m = len(L_); M(L_[::4], 6.4, "3a1c12", 300, c2="5a3020", t=.30); M(L_[::4] + [-.3, -1.0], 4.2, "a8683c", 300.4, c2="cc9258", t=.30); M(L_[::4] + [-.5, -2.2], 1.6, "f8deae", 300.8, l=1.35, t=.3)
    for f in (.74, .79, .81, .86, .90): p = L_[int(f * m)]; M([p + [-2, -3], p + [1, -3.4]], 3.4, "f2c84c", 302, c2="fbe690"); M([p + [-1.6, -4.4], p + [0, -4.6]], 1.2, "fff8d8", 302.3)          # 沾上的花粉
    al = lambda P: alen(P)[-1]; print("距", round(al(S)), "舌头", round(al(L_))); return F


if __name__ == "__main__": M = Manus(5); F = build(M); pinge(F, sys.argv[1], float(sys.argv[2]), extra=M.S)
