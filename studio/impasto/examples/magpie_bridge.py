"""示例：鹊桥 (The Magpie Bridge) —— 七夕传说：喜鹊搭桥，让织女和牛郎隔河相会。
两根梅枝从两头伸过来，差一点没碰上；两只喜鹊脸对着脸，当中一颗金珠绕着一个空处转，两边都看得见它，谁也不用回头。

    python3 -I examples/magpie_bridge.py <前缀> <K>      # K=1 试看，K=1.6 成稿
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "oleum"))
from ales import *

materia("pica", "05060a 0a0c16 141a2c 243250 40567e 7e98c4 cfdcf0", ink="06070c", gloss=.20, lift=.0, soft=.5); materia("alba", "7a7c92 a8aabc d0d2dc eaebf0 f8f8fa ffffff ffffff", ink="4a4c60", gloss=.08, lift=.05, soft=.7)
materia("prunus", "24140f 4a2c20 74493a 9c6c56 c49a80 e4c8b0 faeee0", ink="1e100c", gloss=.08)
RAD.update(prunus=7, pica=8, alba=8); SEG.update(prunus=70, pica=50, alba=50); TIP.update(prunus=dict(g=.16, d=.05))
lin = np.linspace

CORP = [(34, -16), (22, -30), (4, -38), (-16, -37), (-35, -28), (-52, -10), (-70, 16), (-94, 46), (-126, 84), (-160, 126), (-192, 168), (-218, 204), (-240, 236), (-250, 258), (-240, 276), (-222, 286), (-196, 288), (-166, 283), (-130, 270), (-90, 246), (-52, 213), (-20, 173), (8, 128), (27, 86), (37, 50), (41, 24), (40, 4)]
SVP = [(30, -15), (56, -13), (78, -4), (90, 5), (95, 14), (84, 12), (62, 8), (34, 7), (28, -4)]; INF = [(30, 5), (62, 9), (84, 13), (66, 19), (36, 20), (28, 14)]


class Pica(Ales):
    def __init__(s, F, o, sc, flip, z, seed): super().__init__(F, o, sc, flip, z, seed); s.to = lambda p: s.o + np.asarray(p, float) * s.sc * [s.fl, 1]; s.inv = lambda X: (X - s.o) / (s.sc * np.array([s.fl, 1]))

    def alb(s, x, y):
        """哪儿是白的：肚子，和肩上一块。"""
        a = 1 / (1 + np.exp(-((x * .52 + y) - 128 - 9 * np.sin(x * .16)) / 5)); b = 1 / (1 + np.exp(-(268 - (y + (x + 200) * .1)) / 7)); return np.clip(a * b, 0, 1)

    def mole(s):
        m = Massa(s.F, "pica", s.to); m.add(CORP, 0, .62, via=[[(20, -20), (-20, -30), (-60, 0), (-130, 90), (-230, 230)], [(38, 30), (20, 90), (-30, 176), (-110, 250), (-210, 284)], [(0, 40), (-60, 130), (-150, 220), (-230, 262)]]); q = lambda X, n: (lambda p: s.alb(p[..., 0], p[..., 1]))(s.inv(X)); m.close(2.0, q=q, mat2="alba", tone=lambda X, n: -.04 - .05 * q(X, n)); s.m = m
        b = Massa(s.F, "rostrum", s.to); b.add(INF, 26, .9); b.add(SVP, 34, 1.0); b.crease([(34, 6), (62, 8), (86, 12)], 2, 4, .2); b.close(1.0, tone=lambda X, n: np.full(X.shape[:2], -.14)); s.b = b; return s

    def cauda(s):
        """尾：一把长的，当中两根最长，青里泛紫。"""
        B = np.array([-236.0, 262.0]); d0 = math.atan2(.64, -.77); [TEGO.append(([tuple(s.to(B + np.array([math.cos(d0 + a_), math.sin(d0 + a_)]) * v)) for v in lin(14, l_, 9)], 15)) for a_, l_ in ((-.09, 290), (-.05, 350), (0, 395), (.05, 340), (.09, 270))]
        for i, (da, L, w) in enumerate(((.115, 214, 13), (-.105, 236, 13), (.085, 282, 14), (-.078, 300, 14), (.052, 344, 15), (-.048, 356, 15), (.012, 398, 17))):
            a = d0 + da; d = np.array([math.cos(a), math.sin(a)]); n = np.array([-d[1], d[0]]); u = lin(-.04, 1, 12); C = B + n * da * 90 + d * (u * L)[:, None] + n * (6 * np.sin(np.pi * u))[:, None]; z = -40 + 3 * i; s.add(C, w * 1.10, "05060c", z, t=.12); li = .92 + .14 * (i / 6)
            for j in range(11): f = j / 11; col = np.array([np.interp(f, [0, .25, .55, .78, .92, 1], [int(c[k:k + 2], 16) for c in ("142c3a", "1e5a58", "2c7c6c", "4a5a8a", "5a3c78", "161a34")]) for k in (0, 2, 4)]) * li; s.add(C[j:j + 2], w * .92, col + s.g.normal(0, 4, 3), z + .4); s.add(C[j:j + 2] - n * w * .36, w * .34, col * .5 + np.array([150, 200, 210]) * .42, z + .8, a=.8)
            s.add(C, .9, "0a0c16", z + 1.0); s.add(C[1:] - n * w * .96, .9, "9cc8d0", z + 1.0, a=.75, t=.3); [s.add([C[j] + (C[j + 1] - C[j]) * f, C[j] + (C[j + 1] - C[j]) * (f + .5) + n * sg * w * .86], .7, "0c1424", z + .9, a=.5) for j in range(1, 11) for f in (0, .5) for sg in (-1, 1)]

    def ala(s):
        bl = dict(dk="040814", md="122650", lt="3a74b8", ed="a4d0f0"); s.ordo([(-150, 176), (-112, 190)], [(-318, 258), (-286, 286)], 5, 10, 40, 3, bend=.03, t=.30, jit=0, dk="040610", md="0e1630", lt="2c4c80", ed="86a8d0")
        s.ordo([(-58, 138), (-104, 112), (-142, 104)], [(-206, 262), (-240, 240), (-262, 212)], 8, (13, 14), 62, 2.6, bend=.05, t=.10, li=None, **bl); s.ordo([(-28, 116), (-66, 92), (-104, 84)], [(-128, 206), (-164, 186), (-190, 160)], 8, (12, 13), 86, 1.8, bend=.05, dk="040814", md="101e40", lt="2c5a98", ed="86b4e0"); s.ordo([(-10, 92), (-44, 70), (-76, 62)], [(-74, 158), (-108, 140), (-134, 122)], 7, 11, 106, 1.6, bend=.05, dk="050610", md="121830", lt="2c3c6c", ed="6c84b8")
        s.ordo([(-58, 74), (-86, 66), (-108, 80)], [(-124, 150), (-158, 152), (-190, 176)], 7, (11, 10), 124, 1.8, bend=.05, jit=5, t=.35, dk="7c8098", md="dcdee8", lt="ffffff", ed="ffffff", li=.62); s.ordo([(-48, 52), (-70, 44), (-92, 56)], [(-92, 104), (-122, 106), (-150, 130)], 6, 9.5, 136, 1.6, bend=.05, jit=4, t=.4, dk="8c90a6", md="e8eaf0", lt="ffffff", ed="ffffff", li=.66)

    def pluma(s):
        """头颈和胸口的黑，一根一根顺着；黑白交界的地方犬牙一样。"""
        g = s.g
        for i in range(420):
            p = np.array([g.uniform(-70, 42), g.uniform(-38, 150)])
            if not s.intus(p) or s.alb(*p) > .4 or np.hypot(p[0] - 13, p[1] + 8) < 12: continue
            a = math.radians(np.interp(p[1], [-38, 0, 60, 150], [186, 150, 112, 118]) + (18 if p[0] < -20 else 0)); d = np.array([math.cos(a), math.sin(a)]); L = g.uniform(9, 19); q = p + d * L
            if not s.intus(q): continue
            li = float(s.lux(p)); s.add([p, p + d * L * .5, q], g.uniform(1.5, 2.8), hex_(("0c0e18", "181e34", "26365c", "2c2450", "12141f")[int(g.integers(5))]) * (.55 + 1.05 * li), 150 + g.uniform(0, 3), t=.7, g=.1)
        for i in range(150): p = np.array([g.uniform(-190, 14), 0]); p[1] = 128 - p[0] * .52 + 9 * math.sin(p[0] * .16) - 9; a = math.radians(118 + g.normal(0, 9)); d = np.array([math.cos(a), math.sin(a)]); L = g.uniform(12, 26); s.intus(p) and s.intus(p + d * L) and s.add([p, p + d * L * .5, p + d * L], g.uniform(2, 3.6), ("0c0e18", "141a2c", "1c2440")[int(g.integers(3))], 34 + g.random(), t=.92)
        for i in range(210): p = np.array([g.uniform(-230, 30), g.uniform(120, 286)]); a = math.radians(132 + g.normal(0, 8)); d = np.array([math.cos(a), math.sin(a)]); L = g.uniform(14, 30); s.intus(p) and s.intus(p + d * L) and s.alb(*p) > .75 and s.add([p, p + d * L * .5, p + d * L], g.uniform(1.6, 3.4), hex_(("ffffff", "eef0f6", "d8dae6", "f8f4f0")[int(g.integers(4))]) * (.74 + .28 * float(s.lux(p))), 30 + g.random(), t=.7, a=.9)

    def oculus(s):
        e = np.array([13, -8.0]); s.add([e - [.8, 0], e + [.8, 0]], 8.6, "04050a", 170); s.add([e + np.array([math.cos(q), math.sin(q) * .94]) * 8.2 for q in lin(0, 6.4, 16)], 1.4, "8c9cc0", 171); s.add([e - [.5, 0], e + [.5, 0]], 5.4, "2c1c16", 172); s.add([e - [.3, 0], e + [.3, 0]], 3.6, "050508", 173)
        for i in range(26): u = g_ = s.g.random(); p = np.array([28 + 6 * s.g.random(), -14 + 20 * u]); d = np.array([math.cos(.42 - .5 * u), math.sin(.42 - .5 * u)]); L = s.g.uniform(12, 26); s.add([p, p + d * L * .5, p + d * L], 1.4, ("141a2c", "26304e", "0c0e18")[i % 3], 168, t=.8)

    def crura(s):
        for x, z, k in ((-128, 20, .85), (-96, 34, 1.0)):
            for i in range(26): p = np.array([x + s.g.uniform(-15, 13), 246 + s.g.uniform(0, 14)]); s.add([p, p + [s.g.normal(0, 3), 16], p + [s.g.normal(0, 4), 27]], 3.2, ("0e1220", "1a2238", "26324e")[i % 3], z + s.g.random(), t=.7)
            s.add([(x, 262), (x + 5, 290), (x + 7, 311)], 5.2, "07080c", z + 2); s.add([(x - 1, 264), (x + 4, 290), (x + 6, 309)], 2.4, hex_("3c4254") * k, z + 2.4); [s.add([(x + 1, 270 + 8 * j), (x + 9, 270 + 8 * j)], .9, "0a0b10", z + 2.6) for j in range(5)]
            for dx in (-15, 2, 17): s.add([(x + 6, 308), (x + 7 + dx * .6, 309), (x + 7 + dx, 316), (x + 6 + dx * 1.15, 328)], 4.6, "07080c", z + 3, t=.35); s.add([(x + 6 + dx * .3, 307), (x + 6 + dx * .7, 308.4), (x + 6 + dx * .98, 314)], 1.7, hex_("5a6278") * k, z + 3.4)

    def totum(s): s.cauda(); s.ala(); s.pluma(); s.oculus(); s.crura(); return s


TEGO = []


def flos(M, c, r, g, z, a0=None, side=0.0):
    """一朵梅花。"""
    r = r * 1.14; TEGO.append(([(c[0] + r * .5 * math.cos(v), c[1] + r * .5 * math.sin(v)) for v in lin(0, 6.4, 20)], r * .56))
    c = np.array(c, float); a0 = g.uniform(0, 6.283) if a0 is None else a0; ky = 1 - .45 * side
    for j in range(5):
        a = a0 + j * 1.2566; d = np.array([math.cos(a), math.sin(a) * ky]); p = c + d * r * .60; h = np.array([-math.sin(a), math.cos(a) * ky]) * r * .16; lt = -.5 * float(d @ np.array([.5, .7])); M([p - h + [1.2, 1.8], p + h + [1.2, 1.8]], r * .44, "a84a68", z + j * .02, a=.8); M([p - h, p + h], r * .42, ("f0a4b4", "f4b4c0", "eb98aa")[j % 3], z + .2 + j * .02, c2="fbd4d8"); M([p - h * 1.1 + d * r * .12, p + h * 1.1 + d * r * .14], r * .20, mixr(("f8c4cc", "fdE8e6", "fffaf8"), np.clip(.5 + lt, 0, 1)), z + .3 + j * .02, a=.9)
    M([c - [r * .06, 0], c + [r * .06, 0]], r * .17, "c04868", z + .6)
    for j in range(11): a = g.uniform(0, 6.283); q = c + np.array([math.cos(a), math.sin(a) * ky]) * r * g.uniform(.34, .56); M([c, q], .9, "fff0e8", z + .8); M([q - [.5, 0], q + [.5, 0]], 2.0, ("f4c450", "d89a2c")[j % 2], z + 1)


mixr = lambda ramp, f: np.array([np.interp(f, lin(0, 1, len(ramp)), [int(c[k:k + 2], 16) for c in ramp]) for k in (0, 2, 4)])


def gemma_(M, p, a, r, z):
    p = np.array(p, float); d = np.array([math.cos(a), math.sin(a)]); M([p, p + d * r * .9], r * .62, "7a2438", z, t=.2); M([p + d * r * .5, p + d * r * 1.5], r * .72, "e07c92", z + .2, c2="f8c0c8"); M([p + d * r * .6 - [1, 1.6], p + d * r * 1.3 - [1, 1.6]], r * .22, "fff0f0", z + .4, a=.9)


def ramus(F, M, P, R, side, FL, g):
    """一根梅枝，和上头的花。"""
    F.tube(np.array(spl(P[0][0], False, 3)), R, "prunus", z=-60, grain=(16, 3), ga=.10); lev(F, 4)
    for Q, r in P[1:]: F.tube(np.array(spl(Q, False, 3)), r, "prunus", z=-66, grain=(10, 3), ga=.10); lev(F, 2)
    C = np.array(spl(P[0][0], False, 3))
    for i in range(16): j = int(g.uniform(.03, .7) * len(C)); r = np.interp(j / len(C), lin(0, 1, len(R)), R); c = C[j] + [0, g.uniform(-.5, .4) * r]; M([c - [9, 1], c, c + [9, 1]], 1.6, ("2a1610", "caa488")[i % 2], 6, a=.8, t=.5)
    for x, y, r, k in FL: flos(M, (x, y), r, g, 420 if k else 8, side=g.uniform(0, .5)) if r > 12 else gemma_(M, (x, y), k, r, 9)


def halo(M, c, g):
    """绕着空处转的那一颗金珠。"""
    c = np.array(c, float); a = -.20; X = lambda q, rx=168, ry=56: c + np.array([rx * math.cos(q) * math.cos(a) - ry * math.sin(q) * math.sin(a), rx * math.cos(q) * math.sin(a) + ry * math.sin(q) * math.cos(a)])
    for i in range(40): q0, q1 = i / 40 * 6.283, (i + .62) / 40 * 6.283; f = .5 + .5 * math.sin(q0); M([X(v) for v in lin(q0, q1, 4)], 1.9 + 1.7 * f, ("c88828", "e0aa48")[i % 2], 440, a=.6 + .4 * f, t=.3)
    s = X(1.02)
    for i in range(26): q = g.uniform(0, 6.283); r = 24 + 22 * g.random(); p = s + np.array([math.cos(q), math.sin(q)]) * r; e = np.array([-math.sin(q), math.cos(q)]) * g.uniform(4, 8); M([p - e, p + e], 3.4, ("ffe6a4", "ffd884", "fff0c4")[i % 3], 441, a=round(.75 * (1 - (r - 24) / 26), 2))
    for n, l, w, c1, z in ((4, 40, 8.4, "a8681a", 442), (4, 37, 6.2, "f4c864", 442.4), (4, 20, 6.8, "dc9c34", 442.2)):
        for j in range(n): q = -math.pi / 2 + j * math.pi / 2 + (math.pi / 4 if l < 20 else 0); d = np.array([math.cos(q), math.sin(q)]); M([s, s + d * l * .5, s + d * l], w, c1, z, t=.92, l=1.3)
    M([s - [.8, 0], s + [.8, 0]], 5.6, "fffbe8", 443, l=1.4)


def build():
    F = Forma((30, 60, 2610, 930)); M = Manus(5); g = np.random.default_rng(77)
    L = [([(40, 890), (220, 806), (430, 742), (640, 690), (860, 640), (1040, 566), (1210, 498)], None), ([(430, 742), (470, 640), (430, 540), (470, 450)], [11, 8, 6, 3]), ([(1040, 566), (1130, 600), (1220, 604)], [7, 5, 2.5]), ([(700, 676), (780, 740), (880, 770), (960, 830)], [10, 7, 5, 2.5]), ([(220, 806), (180, 700), (110, 640)], [10, 6, 3])]
    R = [([(2600, 830), (2430, 760), (2230, 716), (2020, 690), (1800, 650), (1610, 590), (1430, 516)], None), ([(2230, 716), (2210, 610), (2270, 520), (2240, 430)], [11, 8, 6, 3]), ([(1610, 590), (1510, 640), (1410, 640)], [7, 5, 2.5]), ([(1960, 682), (1880, 760), (1770, 790), (1700, 850)], [10, 7, 5, 2.5]), ([(2430, 760), (2490, 660), (2560, 610)], [10, 6, 3])]
    ramus(F, M, L, [19, 17, 16, 14, 12, 8, 3], 1, [(470, 446, 30, 0), (424, 548, 34, 0), (478, 628, 26, 0), (106, 636, 30, 0), (178, 716, 24, 0), (330, 772, 32, 0), (560, 716, 27, 0), (782, 744, 30, 0), (884, 772, 24, 0), (1132, 596, 26, 0), (962, 830, 9, 1.0), (930, 806, 8, 1.4), (1222, 604, 9, .1), (1210, 496, 10, -.5), (1176, 512, 8, -1.8), (500, 480, 8, -.9), (446, 500, 8, 2.6), (140, 668, 8, -2.2), (1080, 552, 21, 0)], g)
    ramus(F, M, R, [18, 16, 15, 13.5, 12, 8, 3], -1, [(2240, 426, 31, 0), (2274, 528, 33, 0), (2204, 624, 27, 0), (2560, 606, 29, 0), (2486, 676, 25, 0), (2340, 742, 32, 0), (2110, 704, 27, 0), (1878, 764, 31, 0), (1768, 792, 24, 0), (1508, 638, 27, 0), (1700, 850, 9, 2.2), (1738, 820, 8, 1.8), (1410, 640, 9, 3.0), (1430, 514, 10, 3.7), (1466, 530, 8, 4.8), (2214, 470, 8, 3.9), (2266, 470, 8, .4), (2528, 632, 8, -.8), (1560, 572, 20, 0)], g)
    A = Pica(F, (884, 332), .98, 1, 200, 9); B = Pica(F, (1764, 344), .96, -1, 200, 21); A.mole(); B.mole(); F.paint(); A.totum(); B.totum(); halo(M, (1322, 236), g)
    for p in (A, B): p.m.kw = dict(z=200, r=7, l=44, hue=.012); p.b.kw = dict(z=350, r=4, l=36, fine=80)
    return F, M, A, B


if __name__ == "__main__": F, M, A, B = build(); pinge(F, sys.argv[1], float(sys.argv[2]), extra=A.M.S + B.M.S + M.S, tego=TEGO)
