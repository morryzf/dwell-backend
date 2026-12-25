"""示例：从一只虾到太阳 (From a Shrimp to the Sun) —— 红白相间的鼓虾，钳子一合，
气泡里的温度能有太阳表面那么高（「虾声」是真的物理现象：气泡崩溃的瞬间短暂发光发热）。
声音绕地球走的圈数，借了喀拉喀托火山那一声的数。

    python3 -I examples/shrimp_to_sun.py <前缀> <K>
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "oleum"))
from minutiae import *

materia("coccina", "5c0a18 921826 c8303a e85c56 f49488 fccabc fff2ec", ink="4a0814", gloss=.26, lift=.02, soft=.8); materia("lactea", "a88a94 ccb4b8 e6d6d6 f5ebe8 fcf7f4 ffffff ffffff", ink="6a3a48", gloss=.24, lift=.05, soft=.6)
for n_, r_, l_ in (("coccina", 8, 54), ("lactea", 8, 54)): RAD[n_] = r_; SEG[n_] = l_; TIP[n_] = dict(g=.08, d=.02)
RD = ("5c0a18", "9c1c2a", "d03a40", "ee7468", "fbb8a8", "fff0ea"); WH = ("a88a94", "d0babe", "ece0de", "faf5f2", "ffffff")
V = Vermis([(344, 690, 26), (352, 612, 40), (394, 520, 55), (478, 436, 68), (600, 380, 80), (750, 356, 90), (910, 356, 98), (1080, 372, 104), (1240, 398, 96), (1350, 424, 66), (1408, 440, 30), (1436, 448, 8)], sm=50); LE = V.LEN; SEG_ = [.085, .165, .255, .355, .455, .560]          # 肚子一节一节的地方


def banda(l, th): f = l / LE; return np.clip(.5 + 6.0 * (np.sin(f * 51 + .5 + .35 * np.sin(th * 2.3)) + .18 + .12 * np.sin(th * 5 + f * 30)), 0, 1)


def corpus(F, M):
    J = np.arange(0, len(V.LS), 4); th = lin(-math.pi / 2, math.pi / 2, 25); T_, L_ = np.meshgrid(th, V.LS[J], indexing="xy"); tn = np.zeros_like(L_)
    for s in SEG_: d = (L_ / LE - s - .012 * np.cos(T_)); tn += -.16 * np.exp(-((d) / .006) ** 2) + .08 * np.exp(-((d - .016) / .010) ** 2)
    V.me = V.tube(F, "lactea", 60, n=25, mat2="coccina", q=banda(L_, T_), tone=tn); lev(F, 100)


def caudalis(F, M):
    """尾巴那把扇子。"""
    b, d = V.C(0.0), -V.T(0.0); a0 = math.degrees(math.atan2(d[1], d[0]))
    for i, (da, L, w) in enumerate(((-46, 118, 30), (46, 118, 30), (-23, 134, 30), (23, 134, 30), (0, 130, 22))): tepalum(F, b - d * 10, a0 + da, L, w, z=10 + 4 * i, arc=.25, mat="coccina", mat2="lactea", seed=i, base=.95, prof=((0, .30), (.2, .62), (.5, .96), (.72, 1.0), (.88, .74), (1, .10)), rim=((1, .96, .94), .6, 3.4), lv=60 + 5 * i)
    for da, L in ((-46, 118), (46, 118), (-23, 134), (23, 134), (0, 130)):          # 边上一圈细毛
        a = math.radians(a0 + da); u = np.array([math.cos(a), math.sin(a)]); n = np.array([-u[1], u[0]]); [M([b - d * 10 + u * L * (1 - .16 * o * o) + n * o * 24, b - d * 10 + u * (L * (1 - .16 * o * o) + 15) + n * o * 29], 1.2, "e8a8a0", 58, a=.8, t=.8) for o in lin(-1, 1, 13)]


def cheliped(F, M):
    """那只大钳子，和一截胳膊。"""
    m = Massa(F, "coccina"); m.add([(1290, 470), (1350, 466), (1420, 500), (1462, 540), (1446, 572), (1396, 574), (1330, 544), (1288, 508)], 150, .7); m.add([(1430, 520), (1492, 496), (1524, 520), (1522, 566), (1484, 592), (1436, 576)], 162, .7); m.close(2)
    q = lambda X, n: np.clip(np.exp(-((X[..., 0] - 1578 - .25 * (X[..., 1] - 520)) / 15) ** 2) + np.exp(-((X[..., 0] - 1726) / 20) ** 2) * .9 + np.exp(-((X[..., 0] - 1850) / 34) ** 2) * .8, 0, 1)
    p = Massa(F, "coccina"); p.add([(1500, 520), (1538, 462), (1610, 428), (1690, 424), (1744, 450), (1762, 500), (1828, 536), (1886, 540), (1908, 552), (1880, 572), (1800, 590), (1700, 606), (1600, 604), (1530, 576)], 176, .62, via=[[(1520, 510), (1610, 450), (1700, 440)], [(1530, 550), (1660, 580), (1800, 572), (1890, 552)]]); p.crease([(1744, 456), (1734, 494), (1764, 516), (1826, 538)], 7, 9, .4); p.close(2.2, q=q, mat2="lactea")
    d = Massa(F, "coccina"); d.add([(1716, 436), (1770, 408), (1830, 416), (1884, 452), (1916, 496), (1922, 522), (1900, 516), (1860, 492), (1806, 484), (1752, 490), (1722, 474)], 196, .7, via=[[(1730, 450), (1800, 440), (1870, 470), (1916, 514)]]); d.close(1.8, q=q, mat2="lactea"); m.kw = dict(z=230, r=7, l=46); p.kw = dict(z=244, r=8, l=52); d.kw = dict(z=262, r=7, l=46); return m, p, d


def pes(M, P, w, z, dk=1.0):
    """一条细腿，一截红一截白，关节鼓一点。"""
    P = [np.array(p, float) for p in P]
    for i in range(len(P) - 1):
        a, b = P[i], P[i + 1]; r = w * (1 - .18 * i); n = max(3, int(np.linalg.norm(b - a) / 17)); M([a + [1.5, 2], b + [1.5, 2]], r * 1.15, "6a2a3a", z, a=.8)
        for k in range(n): u, v = k / n, (k + 1.05) / n; M([a + (b - a) * u, a + (b - a) * v], r, hex_(("d8454a", "faf0ec")[(k + i) % 2]) * dk, z + .1, t=.02)
        d = (b - a) / np.linalg.norm(b - a); m = np.array([-d[1], d[0]]); m = m if m[1] < 0 else -m; M([a + m * r * .4 + d * 4, b + m * r * .4 - d * 4], r * .28, "ffffff", z + .2, a=.7, t=.5); M([a - [r * .3, 0], a + [r * .3, 0]], r * 1.12, hex_("c8343c") * dk, z + .3)
    e = P[-1]; d = e - P[-2]; d = d / np.linalg.norm(d); M([e, e + d * 13], w * .45, "c8343c", z + .1, t=.9)


def sol(M, c, g):
    """气泡里的一颗小太阳。"""
    c = np.asarray(c, float); glow(M, c, 178, 120, 300, col=("ffd24a", "ffe07c", "fbbc3c", "ffecac"), a=.95, w=4.6, r0=.52, g=g)
    for i in range(16):                                       # 一直一弯的光芒
        a = i * math.pi / 8 + .1; u = np.array([math.cos(a), math.sin(a)]); m = np.array([-u[1], u[0]]); r0, r1 = 66, (132, 112)[i % 2]; P = [c + u * (r0 + (r1 - r0) * f) + m * (7 * math.sin(f * 6.3) * (i % 2)) for f in lin(0, 1, 9)]; M(P, 7.4, "c8782c", 304, t=.85); M(P, 5.4, ("fbc044", "f8a838")[i % 2], 304.2, c2="fde08c", t=.85); M([p - [1, 1.2] for p in P[:7]], 1.5, "fff4c4", 304.4, t=.7)
    for i in g.permutation(90): k = math.sqrt((i + .5) / 90); a = i * 2.399; p = c + 56 * k * np.array([math.cos(a), math.sin(a)]); t = np.array([-math.sin(a), math.cos(a)]) * 11; x = 1.0 - .74 * k ** 1.6 - .12 * math.sin(a - .9) * k + g.normal(0, .05); M([p - t, p + t * .2 - (p - c) * .02, p + t], 6.4, mixr(("d85a24", "f28a2c", "fbb83c", "fde07c", "fff8d8", "ffffff"), np.clip(x, 0, 1)), 306 + (1 - k), t=.2)
    M([c + 60 * np.array([math.cos(a), math.sin(a)]) for a in lin(0, 6.28, 40)], 2.4, "c0541c", 305.9, a=.8)
    for r, w, col, a0, a1, al in ((156, 3.0, "8cb4d8", 0, 6.283, .85), (152, 1.4, "ffffff", 0, 6.283, .9), (146, 7, "ffffff", 3.6, 4.5, .8), (147, 4, "ffffff", .5, 1.0, .6), (160, 1.2, "5a80a8", .2, 2.6, .7)): M([c + r * np.array([math.cos(a), math.sin(a)]) for a in lin(a0, a1, 110 if a1 - a0 > 3 else 14)], w, col, 312, a=al, t=0 if a1 - a0 > 3 else .5)          # 气泡


def build(M):
    F = Forma((60, 0, 2600, 930)); g = np.random.default_rng(4700); caudalis(F, M); corpus(F, M); C3 = cheliped(F, M); F.paint(); q = Oculus(F); sg = lambda l, t: V.ad(l, t)
    for m_, cs in ((C3[1], ((1586, 520, .22, 30), (1700, 516, .10, 24), (1838, 566, .2, 26))), (C3[2], ((1800, 450, .3, 24), (1896, 490, .5, 18)))):          # 钳子上的白道
        for x, y, a_, w_ in cs:
            for o in lin(-1, 1, 7):
                L_ = np.array([(x + o * w_ + a_ * t + 4 * math.sin(t * .09 + o), y + t) for t in lin(-110, 110, 60)]); ok = [k for k in range(60) if q.on(L_[k], m_.me)]
                if len(ok) > 5: I = np.array(ok); n_ = max(1, len(I) // 7); [M(L_[J][[0, len(J) // 2, -1]], w_ * .17, mixr(WH, np.clip(q.lux(L_[J[len(J) // 2]]) * 1.02 + g.normal(0, .04), 0, 1)), 290 if m_ is C3[2] else 286, t=.05) for J in np.array_split(I, n_) if len(J) > 2]
    for s in SEG_: T = lin(-1.45, 1.45, 11); P = sg(s * LE + .012 * LE * np.cos(T), T); M(P, 2.0, "6a1424", 130, a=.8, t=.3); M(P + V.T(s * LE) * 4, 1.8, "ffffff", 130.2, a=.8, t=.4)          # 一节压一节
    P = sg(np.array([.66, .655, .66, .68]) * LE, np.array([-1.4, -.5, .5, 1.3])); M(S_(P, d=3)[::5], 2.2, "6a1424", 130, a=.75, t=.4); M(S_([tuple(sg(.70 * LE, .2)), tuple(sg(.82 * LE, .34)), tuple(sg(.94 * LE, .5))], d=3)[::6], 1.8, "8a2434", 130, a=.6, t=.6)
    for l in np.arange(8, LE - 40, 8.0):                      # 红一道白一道，绕着身子走
        th = lin(-1.50, 1.50, 34); b = banda(l + 3 * np.sin(th * 7 + l * .1), th) > .5; k = 0
        while k < 34:
            e = k
            while e < 34 and b[e] == b[k]: e += 1
            for a_, z_ in ((k + (e - k) * v // max(1, (e - k + 3) // 5), min(e, k + (e - k) * (v + 1) // max(1, (e - k + 3) // 5) + 1)) for v in range(max(1, (e - k + 3) // 5))):
                if z_ - a_ > 1:
                    P_ = sg(l, th[a_:z_]); m_ = P_[len(P_) // 2]
                    if q.on(m_, V.me): M(P_[lin(0, len(P_) - 1, min(5, len(P_))).astype(int)], 4.7, mixr(RD if b[k] else WH, np.clip((q.lux(m_) - .06) * (.92 if b[k] else 1.05) + g.normal(0, .035), 0, 1)), 126 + g.random(), t=.04)
            k = e
    for _ in range(170): l = g.uniform(.04, .95) * LE; t = g.uniform(-1.2, .9); p = sg(l, t); u = V.T(l) * g.uniform(3, 9); b = float(banda(l, t)); q.on(p, V.me) and M([p - u, p + u], g.uniform(1, 2.6), mixr(RD if b > .5 else WH, np.clip(q.lux(p) + g.normal(.08, .16), 0, 1)), 128, a=.7, t=.6)
    for l0, l1, t, w in ((.30, .46, -.70, 5), (.50, .62, -.74, 5.4), (.68, .86, -.72, 6), (.16, .26, -.66, 4)): M([sg(l * LE, t) for l in lin(l0, l1, 9)], w, "ffffff", 131, a=.62, t=.7, l=1.3)
    for i, s in enumerate(SEG_[1:]):                          # 肚子底下划水的小桨
        b = sg(s * LE, 1.36); d = V.N(s * LE); t = V.T(s * LE); e = b + d * 64 - t * 30; M(S_([tuple(b), tuple((b + e) / 2 - t * 4), tuple(e)], d=3)[::4], 9.5, "b86870", 90 + i * .1, t=.6); M(S_([tuple(b), tuple((b + e) / 2 - t * 4), tuple(e)], d=3)[::4], 7.4, "f4c4bc", 90.2 + i * .1, c2="fbe4dc", t=.6); [M([e - (e - b) * f, e - (e - b) * f + d * 17 - t * (10 * sg_)], 1.0, "e0988c", 89.9, a=.8, t=.8) for f in (.05, .2, .35, .5) for sg_ in (.4, 1.4)]
    for P, w, z, dk in (([(1000, 456), (1060, 560), (1000, 660), (1010, 760)], 6.6, 60, .78), ([(1100, 470), (1180, 570), (1150, 672), (1176, 776)], 6.8, 61, .78), ([(1200, 480), (1290, 590), (1290, 690), (1330, 782)], 6.8, 62, .78), ([(930, 446), (930, 560), (846, 650), (836, 770)], 7.8, 180, 1), ([(1040, 466), (1080, 590), (1050, 690), (1066, 800)], 8.2, 182, 1), ([(1150, 482), (1220, 604), (1226, 706), (1270, 812)], 8.4, 184, 1)): pes(M, P, w, z, dk)
    pes(M, [(1300, 470), (1380, 600), (1486, 640), (1560, 632)], 8.6, 188); M(S_([(1560, 630), (1596, 616), (1630, 622)], d=3)[::3], 6.6, "d8454a", 189, t=.8); M(S_([(1560, 636), (1594, 644), (1626, 634)], d=3)[::3], 5.2, "f0a098", 189, t=.8)          # 小的那只钳子
    e = np.array([1376, 402]); M([e - [7, 0], e + [8, 3]], 14.6, "7a1a28", 136); M([e - [5, 1], e + [7, 2]], 11.4, "2a1420", 136.2); M([e + 13 * np.array([math.cos(a), math.sin(a)]) for a in lin(3.5, 5.6, 7)], 2, "f8c8bc", 136.4, a=.9, t=.5)          # 眼
    M(S_([(1398, 424), (1452, 420), (1496, 432)], d=3)[::4], 8, "e0686a", 137, t=.85); M(S_([(1398, 420), (1452, 416), (1492, 429)], d=3)[::4], 2.4, "ffe8e0", 137.2, t=.7)
    for P, w in (([(1430, 420), (1520, 210), (1800, 84), (2120, 130), (2330, 300)], 4.0), ([(1420, 410), (1310, 190), (1040, 90), (740, 116), (520, 236)], 3.8)):          # 两根长须
        C = S_(P, d=3); n = len(C); t = lin(1, .28, n); [M(C[a:a + 9:4] + [1, 1.4], w * t[a] * 1.15, "7a1a28", 142, a=.8) for a in range(0, n - 9, 7)]; [M(C[a:a + 8:4], w * t[a], ("d8454a", "f8d8d0")[(a // 7) % 5 == 4], 142.2) for a in range(0, n - 8, 7)]
    for P in ([(1436, 428), (1540, 340), (1640, 330)], [(1440, 432), (1550, 372), (1660, 380)]): C = S_(P, d=3); M(C[::5], 3.4, "9c1c2a", 141, t=.7); M(C[::5] - [.6, 1], 1.4, "fbb8a8", 141.2, t=.7)
    sol(M, (2098, 520), g)
    for i, (R, al) in enumerate(((228, .85), (298, .66), (372, .50), (450, .36))):          # 声音，四圈
        for f0 in lin(-.62, .50, 9): M([np.array([2098, 520]) + R * np.array([math.cos(a), math.sin(a)]) for a in lin(f0, f0 + .12, 6)], 3.6 - .5 * i, ("d0708c", "b088b0", "88a0cc", "9cbcd8")[i], 290, a=al, t=.12)
    return F


if __name__ == "__main__": M = Manus(5); F = build(M); pinge(F, sys.argv[1], float(sys.argv[2]), extra=M.S, hue=.012, tego=[(V.SP[::40], 60)], sub=umbra(float(sys.argv[2]), [(800, 1360, 820, 7, 70)]))
