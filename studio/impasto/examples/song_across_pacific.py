"""示例：一首歌过太平洋 (A Song Across the Pacific) —— 两头座头鲸隔着太平洋对唱，
歌是一条五线谱，翻过几座小岛传过去；有一句是金的——像那头传说中独自唱着无人回应的频率的鲸。

    python3 -I examples/song_across_pacific.py <前缀> <K>
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "oleum"))
from minutiae import *

materia("balaena", "10182c 1e2c48 344a6c 547094 86a2be bcd0de eef4f8", ink="0c1424", gloss=.16, lift=.0, soft=.7); materia("ventrale", "7c7c96 a8a6b8 cec9d2 e8e2e4 f6f1f0 fefcfa ffffff", ink="4a4a66", gloss=.06, lift=.05, soft=.6)
for n_, r_, l_ in (("balaena", 10, 92), ("ventrale", 9, 80)): RAD[n_] = r_; SEG[n_] = l_; TIP[n_] = dict(g=.08, d=.02)
SL = ("10182c", "24344f", "46607f", "7c98b4", "b8cddc", "eef5f9"); VN = ("8c8aa2", "b8b4c2", "dcd6da", "f2edec", "fffdfb")


def balaena(F, M, VIA, sg, k, g, z=100, ala=None):
    """一头座头鲸。VIA 从尾巴根到下巴尖，sg 肚子在右手边 1、左手边 -1，k 大小。"""
    v = Vermis(VIA, sm=60); LE = v.LEN; J = np.arange(0, len(v.LS), 4); th = lin(-math.pi / 2, math.pi / 2, 25); T_, L_ = np.meshgrid(th, v.LS[J] / LE, indexing="xy"); edge = np.interp(L_, [0, .30, .52, .80, 1], [1.7, 1.30, .62, .30, .26]); me = v.tube(F, "balaena", z, n=25, mat2="ventrale", q=np.clip((T_ * sg - edge) / .16 + .5, 0, 1), tone=.03 * np.sin(L_ * 40 + T_ * 3)); lev(F, z)
    b, d = v.C(0.0), v.T(0.0); n = v.N(0.0)                    # 尾鳍
    for s_, sp, ln in ((1, 1.0, 1.0), (-1, .80, .92)):
        A_ = S_([tuple(b + d * 8 * k), tuple(b - d * 40 * k + n * s_ * 62 * k * sp), tuple(b - d * 104 * k * ln + n * s_ * 128 * k * sp), tuple(b - d * 150 * k * ln + n * s_ * 176 * k * sp)], d=2); B_ = S_([tuple(b - d * 40 * k), tuple(b - d * 96 * k + n * s_ * 48 * k * sp), tuple(b - d * 140 * k * ln + n * s_ * 104 * k * sp), tuple(b - d * 150 * k * ln + n * s_ * 176 * k * sp)], d=2); m = 60; A_, B_ = rs(A_, m), rs(B_, m); vv = lin(0, 1, 21)[None, :, None]; P = np.zeros((m, 21, 3)); P[..., :2] = A_[:, None] * (1 - vv) + B_[:, None] * vv; P[..., 2] = z - 10 + 16 * k * np.sin(np.pi * vv[..., 0]) - s_ * 8; F.patch(P, "balaena", tone=(.04 + .10 * vv[..., 0] * (s_ < 0) - .04 * (s_ > 0)) * np.ones((m, 1)), grain=(4, 10), rim=((.86, .92, .96), .5, 3.0 * k)); lev(F, z - 6)
    f0 = .36; p = v.ad(f0 * LE, -sg * 1.45); T, N = v.T(f0 * LE), v.N(f0 * LE) * -sg; Q = [p + T * 60 * k - N * 14 * k, p + T * 10 * k + N * 22 * k, p - T * 26 * k + N * 34 * k, p - T * 32 * k + N * 14 * k, p - T * 66 * k - N * 16 * k]; m_ = Massa(F, "balaena"); m_.add(Q, z - 20, .5); m_.close(1.5); m_.kw = dict(z=z - 14, r=6 * k + 2, l=40)          # 背鳍
    if ala:
        for i, (f1, th1, PT, w, dz) in enumerate(ala):          # 胸鳍：长，白的，前缘一个个疙瘩
            q0 = v.ad(f1 * LE, th1 * sg); C = S_([tuple(q0)] + [tuple(q0 + np.array(p_) * k) for p_ in PT], d=2); m = 70; C = rs(C, m); N2 = nrm(C)[1]; t = lin(0, 1, m); h = w * k * np.interp(t, [0, .12, .35, .62, .85, 1], [.62, .84, 1.0, .82, .50, .06]); fr = 1 + .10 * np.abs(np.sin(t * 24)) * (t > .15); vv = lin(-1, 1, 25); P = np.zeros((m, 25, 3)); P[..., :2] = C[:, None] + N2[:, None] * (np.where(vv < 0, vv * fr[:, None], vv) * h[:, None])[..., None]; P[..., 2] = z + dz + h[:, None] * .5 * np.sqrt(np.clip(1 - vv ** 2, 0, 1)); F.patch(P, "ventrale", "balaena", q=np.clip((vv[None] - .55) / .25, 0, .75) * np.ones((m, 1)) + .35 * np.clip(1 - t[:, None] / .16, 0, 1), tone=np.full((m, 25), -.05), grain=(4, 12), rim=((.95, .95, .98), .4, 3 * k)); lev(F, z + (40 if dz > 0 else -30))
            v.fin = getattr(v, "fin", []) + [(C, N2, h, z + (40 if dz > 0 else -30))]
    v.me, v.sg, v.k, v.z = me, sg, k, z; return v


def ornatus(F, M, v, q, g):
    """皮上的：喉咙底下一道道褶，头上的疙瘩，眼，嘴缝，藤壶，水里晃下来的光。"""
    LE, sg, k, z = v.LEN, v.sg, v.k, v.z
    for j, t0 in enumerate(lin(.42, 1.46, 15)):
        a, b = .985 - .02 * abs(t0 - 1), .44 + .10 * abs(math.sin(j * 2.3)) + .05 * (1.46 - t0); L = lin(a * LE, b * LE, 26); th = np.interp(L / LE, [.44, .80, 1], [t0 * .96 + .1, t0, .42 + .62 * t0]); P = v.ad(L, th * sg); M(P, 2.0 * k + .5, "6c6a88", z + 24, a=.8, t=.4); M(P + v.N(L) * sg * -2.6 * k, 1.5 * k + .4, "ffffff", z + 24.2, a=.75, t=.4)
    mo = v.ad(lin(.985 * LE, .80 * LE, 18), sg * np.interp(lin(.985, .80, 18), [.80, .86, .985], [.44, .22, .30])); M(mo, 3.4 * k, "0c1424", z + 25, t=.5); M(mo + v.N(.9 * LE) * sg * 3 * k, 1.5 * k, "b8cddc", z + 25.2, a=.8, t=.5)          # 嘴缝
    e = v.ad(.785 * LE, sg * .30); M([e - v.T(.785 * LE) * 3 * k, e + v.T(.785 * LE) * 3 * k], 5.6 * k, "0a0e18", z + 26); M([e + np.array([math.cos(a), math.sin(a)]) * 8 * k for a in lin(3.4, 6.0, 8)], 1.6 * k, "7c98b4", z + 26.2, t=.4); M([e + np.array([math.cos(a), math.sin(a)]) * 9 * k for a in lin(.4, 2.6, 8)], 1.4 * k, "dce6ee", z + 26.2, a=.8, t=.4)
    for f, t0 in [(f, t0) for f in lin(.84, .975, 7) for t0 in (-.50, -.16, .08)] + [(f, .62) for f in lin(.86, .97, 6)]: p = v.ad((f + g.normal(0, .009)) * LE, sg * (t0 + g.normal(0, .07))); q.on(p, v.me) and lapillus(M, p, 5.0 * k + .6, "46607f" if t0 < .3 else "c8c2cc", z + 27, li=q.lux(p) * .8 + .4, base="10182c")          # 疙瘩
    for f in lin(.12, .92, 9): C, N, h, zf = v.fin[0] if hasattr(v, "fin") else (None,) * 4; C is None or lapillus(M, C[int(f * 69)] - N[int(f * 69)] * h[int(f * 69)] * .98, 4.4 * k + .5, "e4dfe2", zf + 24, li=.8, base="6c6a88")
    for _ in range(int(150 * k)):                             # 背上的光斑和白的小伤
        l = g.uniform(.06, .98) * LE; t0 = g.uniform(-1.4, .25); p = v.ad(l, sg * t0)
        if not q.on(p, v.me): continue
        u = v.T(l) * g.uniform(5, 16) * k + v.N(l) * g.normal(0, 4) * k; x = q.lux(p); g.random() < .55 and M([p - u, p + v.N(l) * 2 * k, p + u], g.uniform(1.2, 3.0) * k + .4, mixr(SL, np.clip(x + g.uniform(.12, .30), 0, 1)), z + 22, a=.55, t=.7) or M([p - u * .5, p + u * .5], g.uniform(.8, 1.6) * k + .3, "dce8f0", z + 23, a=.55, t=.6)
    for c in ((.955, -.7), (.93, .74), (.62, -.9), (.34, -.4), (.14, .1)):          # 藤壶
        for _ in range(7): p = v.ad(c[0] * LE + g.normal(0, 9) * k, sg * (c[1] + g.normal(0, .07))); q.on(p, v.me) and lapillus(M, p, g.uniform(1.8, 3.4) * k + .5, "e8dfd4", z + 28, li=.8, base="6a5a52")


VI = [(948, 800), (1060, 790), (1176, 676), (1270, 496), (1410, 352), (1600, 290), (1790, 320), (1920, 430), (2006, 540), (2080, 576)]


def cantus(M, g):
    """歌：五根线，和一句一句的声纹。西头是新的，越往东越旧，颜色越淡；有一句是金的。"""
    C = S_(VI, d=2); N = ndi.gaussian_filter1d(nrm(C)[1], 6, axis=0); T = nrm(C)[0]; n = len(C); f = lin(0, 1, n); gap = np.interp(f, [0, .10, .5, .90, 1], [2, 13, 14.5, 12, 3]); X = lambda u, y: C[np.clip((np.asarray(u) * (n - 1)).astype(int), 0, n - 1)] + N[np.clip((np.asarray(u) * (n - 1)).astype(int), 0, n - 1)] * (np.asarray(y) * gap[np.clip((np.asarray(u) * (n - 1)).astype(int), 0, n - 1)])[..., None]; hue_ = lambda u: mixr(("b03c62", "d0708c", "a890b8", "88a4c8", "9cb4cc"), u)
    for y in (-2, -1, 0, 1, 2):
        for a in lin(0, .955, 22): u = lin(a, a + .05, 8); M(X(u, np.full(8, float(y))), 1.5, hue_(a), 40, t=.02)
    mot = ((0, 1.6, -1.2, .016, 3.4), (.024, -1.2, .2, .010, 3.0), (.040, .4, .4, .003, 3.8), (.050, 1.0, 1.0, .003, 3.8), (.062, -1.8, 1.9, .026, 3.2))
    for i, a in enumerate(lin(.075, .855, 9)):
        gold = i == 7; sw = 1 + .10 * math.sin(i * 1.7)
        for k_, (da, y0, y1, L, w) in enumerate(mot):
            if k_ == 3 and i % 3 == 1: continue
            u = lin(a + da, a + da + L * sw, 9); y = y0 + (y1 - y0) * lin(0, 1, 9) ** 1.4 + .3 * np.sin(lin(0, 3.14, 9)); P = X(u, y); M(P + [1, 1.4], w * 1.05, "5a3010" if gold else "4a2040", 42, a=.45, t=.5); M(P, w, "d89a2c" if gold else hue_(a) * .86, 43, c2="f6d480" if gold else None, t=.5 if L > .005 else .05); gold and M(P - [.6, .9], w * .3, "fff2c0", 43.4, t=.5)
    return C, N


def insula(M, p, k, g, sg=1):
    """一座小岛：一点沙，两棵椰子树。"""
    p = np.asarray(p, float)
    for i in range(26): u = g.uniform(-1, 1); y = g.random(); M([p + np.array([u * 44 * (1 - .5 * y), -y * 13 * (1 - u * u)]) * k + [-6 * k, 0], p + np.array([u * 44 * (1 - .5 * y), -y * 13 * (1 - u * u)]) * k + [6 * k, .6]], 3.6 * k, mixr(("b08a68", "dcb890", "f4dcb8", "fff4e0"), np.clip(.5 - .3 * u + .4 * y + g.normal(0, .08), 0, 1)), 60 + y, t=.2)
    for x, h, b in ((-10, 78, 16), (12, 58, -12)):
        C = S_([tuple(p + np.array([x, -8]) * k), tuple(p + np.array([x + b * .3 * sg, -8 - h * .5]) * k), tuple(p + np.array([x + b * sg, -8 - h]) * k)], d=2); M(C[::4], 3.4 * k, "4a3020", 62, t=.3); M(C[::4] - [.8 * k, 0], 1.6 * k, "b89470", 62.2, t=.3); e = C[-1]
        for a, L in ((-2.9, 34), (-2.4, 36), (-1.9, 30), (-1.2, 30), (-.6, 36), (-.1, 34), (.4, 26), (2.8, 26)):
            d = np.array([math.cos(a), math.sin(a)]); R_ = S_([tuple(e), tuple(e + d * L * .55 * k + [0, -4 * k]), tuple(e + d * L * k + [0, 9 * k])], d=2); M(R_[::3], 2.2 * k, "2c6a44", 63, t=.6)
            for f in lin(.25, .92, 7): c = R_[int(f * (len(R_) - 1))]; M([c, c + np.array([d[0] * 4, 8 - 3 * f]) * k], 1.3 * k, ("3c8454", "7cb87c", "1e5238")[int(f * 9) % 3], 63.2, t=.8)
        [lapillus(M, e + np.array(o) * k, 2.4 * k, "a8683a", 64, base="3a2010") for o in ((-2, 3), (3, 4))]


def build(M):
    F = Forma((60, 0, 2620, 930)); g = np.random.default_rng(1997)
    A = balaena(F, M, [(372, 196, 15), (398, 262, 25), (464, 348, 48), (566, 450, 82), (680, 556, 106), (782, 666, 104), (856, 762, 76), (904, 836, 36), (924, 872, 9)], 1, 1.0, g, 100, ala=[(.62, .74, [(-104, 34), (-226, 86), (-352, 176)], 46, 60), (.62, -1.30, [(76, -50), (160, -70), (240, -48)], 35, -120)])
    B = balaena(F, M, [(2520, 664, 7), (2478, 640, 14), (2412, 622, 31), (2330, 620, 49), (2244, 634, 54), (2168, 654, 45), (2106, 672, 27), (2068, 682, 9), (2056, 685, 3)], -1, .50, g, 100, ala=[(.66, .72, [(24, 78), (66, 150), (124, 214)], 40, 60)])
    F.paint(); q = Oculus(F); ornatus(F, M, A, q, g); ornatus(F, M, B, q, g); C, N = cantus(M, g)
    for f, k, sg in ((.455, .86, 1), (.60, 1.0, -1), (.735, .82, 1)): j = int(f * (len(C) - 1)); insula(M, C[j] - [0, 32], k, g, sg)
    for i in range(11): p = np.array([950, 770]) + g.normal(0, 1, 2) * [16, 40] + [i * 3, -i * 14]; r = g.uniform(2.6, 6.4); M([p + r * np.array([math.cos(a), math.sin(a)]) for a in lin(0, 6.1, 14)], 1.1, "8cb0d0", 30, a=.85); M([p + r * .5 * np.array([math.cos(a), math.sin(a)]) for a in lin(3.4, 4.6, 4)], 1.0, "ffffff", 30.2)
    return F


if __name__ == "__main__": M = Manus(5); F = build(M); pinge(F, sys.argv[1], float(sys.argv[2]), extra=M.S, hue=.012)
