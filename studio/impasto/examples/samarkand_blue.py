"""示例：撒马尔罕的蓝 (Samarkand Blue) —— 钴粉本是灰的，一枝灰的卷草穿过火，出来就是蓝的，
一直长到一块八角星砖上（中亚瓷砖常见的几何花纹）。

    python3 -I examples/samarkand_blue.py <前缀> <K>
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "oleum"))
from minutiae import *

materia("cinis", "4a484e 6a676e 8c8890 aca8ae cac6c8 e2dedc f4f1ee", ink="3a383e", gloss=.0, lift=.02, soft=.6); materia("cobaltum", "0c1450 162a86 2448b8 3f70d8 74a0ea b6d2f8 f4faff", ink="0a1040", gloss=.42, lift=.0, soft=.8); materia("turcosa", "0a4a56 12707a 1f9a9e 46bfba 88dcd0 c8f2ea f8fffc", ink="0a343e", gloss=.40, lift=.02, soft=.8)
materia("stannum2", "8890b4 aab4ce ccd4e4 e4eaf2 f4f7fb ffffff ffffff", ink="2a2c5a", gloss=.30, lift=.05, soft=.6); materia("flavum", "8a5a10 bc8618 e4b430 f6d458 fce88c fff6c8 fffdf0", ink="5a3a0c", gloss=.36, lift=.04)
for n_ in ("cinis", "cobaltum", "turcosa", "stannum2", "flavum"): RAD[n_] = 7; SEG[n_] = 58; TIP[n_] = dict(g=.08, d=.02)
VIA = [(262, 790), (178, 640), (250, 470), (450, 380), (660, 450), (830, 590), (1010, 660), (1180, 600), (1310, 500), (1440, 400), (1600, 330), (1780, 370), (1880, 520), (1990, 680), (2160, 716), (2288, 640), (2330, 520)]
V_ = S_(VIA, d=3); L_ = alen(V_); IGN = float(L_[int(np.argmin(((V_ - [1310, 500]) ** 2).sum(1)))]); at_ = lambda f: V_[int(np.clip(f, 0, 1) * (len(V_) - 1))]


def palmetta(F, M, p, a, L, w, sg, z, mat, mat2, ed, seed=0):
    """卷草上的一片叶：长的一瓣往外翻卷，根上还有一小瓣反着卷。"""
    p = np.asarray(p, float); d, n = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)]) * sg
    P = folium_(F, [tuple(p), tuple(p + d * L * .52 + n * L * .10), tuple(p + d * L * .92 - n * L * .26)], w, z=z, seed=seed, side=sg, mat=mat, mat2=mat, lv=20 + 3 * z, prof=(.22, .60, 1.0, .92, .60, .26, .02), bomb=.42); Q = folium_(F, [tuple(p), tuple(p + d * L * .26 + n * L * .24), tuple(p + d * L * .12 + n * L * .50)], w * .72, z=z + 6, seed=seed + 1, side=-sg, mat=mat2, mat2=mat2, lv=32 + 3 * z, prof=(.3, .7, 1.0, .9, .6, .3, .04), bomb=.42)
    for C, wd, zo in ((P, w, 26 + 3 * z), (Q, w * .72, 38 + 3 * z)):
        m = len(C); N = nrm(C)[1]; h = wd * np.interp(lin(0, 1, m), [0, .06, .20, .45, .70, .90, 1], (.22, .60, 1.0, .92, .60, .26, .02)); I = lin(0, m - 1, 14).astype(int); [M((C + N * (h * s_)[:, None])[I], 1.7, ed[0], zo, t=.2) for s_ in (-1, 1)]; M(C[I][1:-1], 2.0, ed[1], zo + .2, a=.95, t=.6); [M([C[int(m * f)], C[int(m * (f + .12))] + N[int(m * f)] * h[int(m * f)] * .62 * s_], 1.2, ed[1], zo + .2, a=.8, t=.7) for f in (.22, .38, .54) for s_ in (-1, 1)]


def khatai(F, M, c, R, a0, mats, ed, z=60, seed=0):
    """中亚瓷砖上那种花：一层一层的瓣，每层一个颜色，当中一颗。"""
    c = np.asarray(c, float)
    for k, (n, r, w, m, da) in enumerate(((8, 1.0, .30, mats[0], 0), (8, .74, .23, mats[1], .39), (6, .48, .17, mats[2], .1))):
        for j in range(n):
            a = a0 + da + j * 2 * math.pi / n; tepalum(F, c, math.degrees(a), R * r, R * w, z=z + 8 * k, arc=.18, mat=m, seed=j, rim=None, prof=((0, .35), (.2, .62), (.45, .92), (.62, 1.0), (.80, .78), (.92, .40), (1, .02)), lv=z + 14 * k)
            d = np.array([math.cos(a), math.sin(a)]); nn = np.array([-d[1], d[0]]); pr = lambda f, s_: c + d * R * r * f * .985 + nn * s_ * R * w * np.interp(f, [0, .2, .45, .62, .80, .92, 1], [.35, .62, .92, 1.0, .78, .40, .02]); [M([pr(f, s_) for f in lin(.12, 1, 10)], 1.6 + .5 * (k == 0), ed[0], z + 5 + 14 * k, t=.1) for s_ in (-1, 1)]; [M([pr(f, s_ * .68) for f in lin(.30, .90, 7)], 1.3, ed[1], z + 5.2 + 14 * k, a=.9, t=.4) for s_ in (-1, 1)]; M([c + d * R * r * .5, c + d * R * r * .74], 1.7, ed[1], z + 5.3 + 14 * k, a=.9, t=.6)
    lapillus(M, c, R * .16, ed[2], z + 60, base=ed[0]); [lapillus(M, c + np.array([math.cos(v), math.sin(v)]) * R * .23, R * .042, ed[3], z + 60.5, base=ed[0]) for v in lin(0, 6.283, 11)[:-1]]


def stella(F, M, c, R, g):
    """八角星的砖：钴蓝的底，锰黑的线，绿松石、白、一点黄。"""
    c = np.asarray(c, float); pt = lambda r, a: c + r * np.array([math.cos(a), math.sin(a)]); star = lambda r, r2, a0=0.0, n=8: np.array([pt(r if i % 2 == 0 else r2, a0 + i * math.pi / n) for i in range(2 * n)]); k = math.cos(math.pi / 4) / math.cos(math.pi / 8)
    F.plate(star(R, R * k) + [4, 7], 26, 8, "cinis", tone=-.12); F.plate(star(R, R * k), 40, 9, "cobaltum"); lit = lambda p: float(np.clip(.60 - .34 * ((p - c) @ np.array([.55, .70])) / R, 0, 1)); z = 120; cob = ("101c66", "1c3aa0", "2f5cc8", "5c8ae0", "a4c4f4"); tur = ("0e5a64", "1a8c90", "3cb8b4", "88dcd2", "d8f8f0"); alb = ("a8b4d4", "d4deee", "f0f5fb", "ffffff"); fl = ("c08a1c", "ecc040", "fbe27c", "fff4c0")
    implere(M, star(R * .97, R * .97 * k), 6, lambda p: mixr(cob, lit(p) * .8), z, ang=.4)
    for i in range(8):                                        # 一圈绿松石的风筝形，当中夹着白的
        a = i * math.pi / 4; Y = [pt(R * .93, a), pt(R * .64, a - .20), pt(R * .40, a), pt(R * .64, a + .20)]; implere(M, Y, 4.4, lambda p: mixr(tur, lit(p)), z + 1, ang=a); [M([Y[j], Y[(j + 1) % 4]], 2.6, "f4f8fc", z + 2, t=.02) for j in range(4)]; [M([Y[j] + [.8, 1.2], Y[(j + 1) % 4] + [.8, 1.2]], .9, "141a4a", z + 1.9) for j in range(4)]
        b = a + math.pi / 8; Y = [pt(R * .60, b), pt(R * .47, b - .16), pt(R * .34, b), pt(R * .47, b + .16)]; implere(M, Y, 3.6, lambda p: mixr(alb, lit(p)), z + 1, ang=b); q = pt(R * .47, b); [M([q, q + 6 * np.array([math.cos(v), math.sin(v)])], 2.6, "2f5cc8", z + 2.2, t=.4) for v in lin(b, b + 6.283, 6)[:-1]]; M([q - [.5, 0], q + [.5, 0]], 2.4, "ecc040", z + 2.4); lapillus(M, pt(R * .70, b), 5.4, "ecc040", z + 2, li=lit(pt(R * .7, b)) + .3, base="141a4a")
    Y = star(R * .34, R * .34 * .72, math.pi / 8); implere(M, Y, 4, lambda p: mixr(cob, .3 + .6 * lit(p)), z + 3, ang=.6); [M([Y[j], Y[(j + 1) % 16]], 2.4, "f4f8fc", z + 3.5) for j in range(16)]; Y = star(R * .19, R * .19 * .72); implere(M, Y, 3, lambda p: mixr(fl, lit(p)), z + 4, ang=.6); [M([Y[j], Y[(j + 1) % 16]], 1.3, "141a4a", z + 4.2) for j in range(16)]; lapillus(M, c, R * .055, "1f9a9e", z + 5, base="141a4a")
    O = star(R * .955, R * .955 * k); [M([O[j], O[(j + 1) % 16]], 3.4, "e4ecf6", z + 3, t=.02) for j in range(16)]; O = star(R, R * k); [M([O[j], O[(j + 1) % 16]], 2.4, "0c1450", z + 3.2, t=.02) for j in range(16)]
    for P, w in (([pt(R * .80, 3.75), pt(R * .62, 4.2), pt(R * .66, 4.6)], 7), ([pt(R * .52, 3.5), pt(R * .42, 3.9)], 5), ([pt(R * .86, 3.35), pt(R * .80, 3.5)], 4)): M(P, w, "ffffff", z + 6, a=.55, t=.6, l=1.2)          # 釉上的光


def build(M):
    F = Forma((60, 60, 2620, 930)); g = np.random.default_rng(1420); n = len(V_); i0 = int(np.argmin(((V_ - [1262, 540]) ** 2).sum(1))); i1 = int(np.argmin(((V_ - [1372, 450]) ** 2).sum(1)))
    F.tube(V_[:i0 + 20], [4, 8, 9.5, 10, 10.5], "cinis", z=0, grain=(16, 3)); lev(F, 6); F.tube(V_[i1 - 20:], [11, 11, 10.5, 9.5, 8], "cobaltum", z=0, grain=(16, 3)); lev(F, 6)
    G_, B_ = ("4a484e", "e8e4e2", "8c8890", "c4bfc0"), ("101648", "f4f9ff", "f0c840", "f4f8fc")
    khatai(F, M, (442, 366), 122, .2, ("cinis", "cinis", "cinis"), G_, seed=1); khatai(F, M, (1668, 322), 148, .2, ("cobaltum", "stannum2", "turcosa"), B_, seed=2); khatai(F, M, (2064, 726), 88, .5, ("turcosa", "stannum2", "cobaltum"), B_, seed=3)
    N, T = nrm(V_)[1], nrm(V_)[0]
    for i, (f, sg, L, w, m1, m2) in enumerate(((.045, 1, 128, 25, 0, 0), (.115, -1, 134, 26, 0, 0), (.245, 1, 150, 28, 0, 0), (.305, -1, 158, 29, 0, 0), (.375, 1, 140, 27, 0, 0), (.555, 1, 150, 29, 1, 2), (.605, -1, 140, 27, 2, 1), (.755, 1, 160, 30, 1, 2), (.80, -1, 150, 29, 2, 1), (.925, 1, 132, 26, 1, 2))):
        j = int(f * (n - 1)); a = math.atan2(*T[j][::-1]) + sg * .86; mt = ("cinis", "cobaltum", "turcosa"); palmetta(F, M, V_[j], a, L, w, sg, 0, mt[m1], mt[m2], G_ if m1 == 0 else B_, i)
    F.paint(); stella(F, M, (2342, 330), 186, g); F.paint()
    for f0, f1, k in ((.18, .235, -1), (.68, .72, 1), (.86, .90, -1)):          # 卷须
        j = int(f0 * (n - 1)); p, d, m = V_[j], T[j], N[j] * k; q = lin(0, 1, 34); r0 = 58; c = p + m * r0 * .9 + d * 34; b0 = math.atan2(*(p - c)[::-1]); C = np.array([c + np.array([math.cos(b0 + k * v * 7.6), math.sin(b0 + k * v * 7.6)]) * (r0 * (1 - v) ** .8 + 3) for v in q]); gr = j < i0; M(C, 5, ("5a575e", "162a86")[not gr], 8, t=.55); M(C, 3.4, ("9a969c", "3f70d8")[not gr], 8.2, t=.55); M(C - [.8, 1], 1.2, ("d8d4d4", "d4e6fc")[not gr], 8.4, t=.6)
    flamma(M, (1322, 800), 132, 600, 200, g)
    for x, y, r_ in ((1238, 806, 34), (1300, 822, 38), (1368, 816, 36), (1420, 800, 26), (1336, 792, 26)):          # 底下几块炭
        for i in range(16): a = g.uniform(0, 6.283); k = math.sqrt(g.random()); p = np.array([x + r_ * k * math.cos(a), y + r_ * .62 * k * math.sin(a)]); M([p - [r_ * .22, 0], p + [r_ * .22, g.normal(0, 3)]], r_ * .17, mixr(("1a1416", "3a2c2c", "6a4a40", "c8542c", "f6a040"), np.clip(.20 - .34 * math.sin(a) * k * -1 * -1 + g.normal(.10, .16), 0, 1)), 190 + r_ * .01, t=.2)
    for i in range(420):                                      # 一撮没烧过的钴粉
        a = g.uniform(math.pi, 2 * math.pi); k = math.sqrt(g.random()); x = 268 + 118 * (2 * g.random() - 1) * (1 if i % 4 else 1.5); h = 58 * max(0, 1 - abs(x - 268) / 118) ** 1.1; y = 838 - h * g.random() + g.normal(0, 3) + (6 if i % 4 == 0 else 0); li = np.clip(.50 - (x - 268) / 260 + (838 - y) / 160 + g.normal(0, .12), 0, 1); M([[x - 2, y], [x + 2, y + .6]], g.uniform(2.0, 5.0), mixr(("4a484e", "6e6a72", "96929a", "bcb8bc", "dcd8d6"), li), 30 + y * .01, t=.1)
    for i in range(34): x = g.normal(330, 90); y = g.normal(852, 8); M([[x - .6, y], [x + .6, y]], g.uniform(1, 2.4), ("6e6a72", "96929a", "bcb8bc")[i % 3], 28)
    return F


if __name__ == "__main__": M = Manus(5); F = build(M); pinge(F, sys.argv[1], float(sys.argv[2]), extra=M.S, hue=.012, tego=[([(1322, 780), (1322, 330)], 120), ([(442, 366), (443, 366)], 124), ([(1668, 322), (1669, 322)], 150), ([(2064, 726), (2065, 726)], 90), (V_[::8], 60)], sub=umbra(float(sys.argv[2]), [(150, 410, 850, 7, 80), (1200, 1460, 838, 8, 96)]))
