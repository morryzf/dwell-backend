"""示例：旅行者号金唱片 (The Voyager Golden Record) —— 衬着星空的信封里抽出一半的金唱片，
后头跟着一长条折起来的脑波纸，由一只小小的旅行者号拽着往外走。纸上三道线：脑波、心跳、眼动
（1977 年真录在金唱片里的一组人类生理信号）。心跳有一段忽然挤到一块儿去了。天线一直朝着信封这边。

    python3 -I examples/voyager_golden_record.py <前缀> <K>
"""
import os
import sys
from types import SimpleNamespace

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "oleum"))
from minutiae import *
from scaena import littera, scriptum

O0, AN, KE = np.array([270.0, 494.0]), math.radians(-8), .88
E = lambda P: (lambda q: O0 + np.stack([q[..., 0] * math.cos(AN) - q[..., 1] * math.sin(AN), q[..., 0] * math.sin(AN) + q[..., 1] * math.cos(AN)], -1))(np.asarray(P, float) * KE)
PA = ("b88a8c", "d8b4b0", "eed6ce", "faece4", "fffaf6"); NO = ("101a40", "1e2c66", "33489a", "5e78c4", "a4b8e4"); DI, RD_ = E((470, -6)), 204.0


def stella(M, p, r, z, c="fde8a8", c1="ffffff"):
    p = np.asarray(p, float)
    for a, k in ((math.pi / 2, 1.0), (0, .8)): d = np.array([math.cos(a), math.sin(a)]) * r * k; M([p - d, p, p + d], max(.8, r * .17), c, z, t=.95)
    r > 5 and M([p - [.4, 0], p + [.4, 0]], r * .20, c1, z + .1)


def involucrum(F, M, g):
    """信封：翻开的盖子和里头都衬着夜空。"""
    fl = [(6, 0), (352, -318), (380, -330), (408, -318), (754, 0)]; FL = S_(fl[1:4], d=3); FL = np.vstack([[fl[0]], FL, [fl[4]]]); F.plate(E(FL), 10, 3, "charta"); F.plate(E([(0, 0), (760, 0), (760, 430), (0, 430)]), 14, 3, "charta")
    implere(M, E(FL), 7, lambda p: mixr(PA, .74 + g.normal(0, .03)), 40, ang=AN + .74, hue=1.6)
    c = np.array([380.0, -96.0]); LI = np.array([c + (np.array(p) - c) * k for p, k in zip(FL, [.925] * len(FL))]); LI[0] = (44, 2); LI[-1] = (716, 2)
    def nox(p): q = np.linalg.inv(np.array([[math.cos(AN), -math.sin(AN)], [math.sin(AN), math.cos(AN)]])) @ (p - O0) / KE; u, v = q; return mixr(NO, np.clip(.34 + .26 * math.sin(u * .012 + v * .021 + 1.1) + .16 * math.sin(u * .03 - v * .018) - .00045 * v + g.normal(0, .035), .04, 1))
    implere(M, E(LI), 8, nox, 44, ang=AN + .5, hue=4); implere(M, E([(26, 4), (734, 4), (395, 258), (365, 258)]), 8, lambda p: nox(p) * .84, 46, ang=AN + .5, hue=4); M(E([(x, -1) for x in lin(46, 716, 14)]), 2.0, "0c1434", 47, a=.7, t=.3, l=1.0); M(E([(x, 3) for x in lin(46, 716, 14)]), 1.3, "8298d4", 47.2, a=.6, t=.3, l=1.0)
    for a, b in (((16, -5), (350, -308)), ((744, -5), (410, -308))): P_ = E(np.array([np.array(a) + (np.array(b) - a) * f for f in lin(0, 1, 9)])); [M(P_[k:k + 3] + (np.array([5, 7]) if a[0] < 99 else np.array([-7, 4])), 7.4, mixr(PA, .84 if a[0] < 99 else .66), 47.6, t=.02) for k in range(0, 8, 2)]; M(P_ + (np.array([12, 14]) if a[0] < 99 else np.array([-14, 9])), 1.4, "5a4a78", 47.8, a=.7, t=.05, l=1.0)          # 盖子边上那条胶
    R = -np.array([(-8.7, -12.6), (-10.9, -4.6), (.5, -9.4), (7.3, -2), (11.5, 3.7), (10.5, 4.7), (5.7, 10.6), (-2.6, 15.7), (-5.5, 25), (-14.8, 9.8)]) * [-1, -1] * 3.7 + [150, -14]          # 它正往这个星座飞：蛇夫
    for a, b in ((0, 1), (1, 9), (0, 2), (2, 4), (4, 5), (5, 6), (6, 7), (7, 1), (7, 8)): M(E([R[a], R[b]]), .95, "c4d2f4", 49, a=.62, t=.05)
    [stella(M, E(p), (7.6, 6, 6, 5, 6, 5, 6.4, 7, 5, 5)[i], 50) for i, p in enumerate(R)]
    for _ in range(130):
        u, v = g.uniform(20, 740), g.uniform(-300, 200)
        if v < 0 and abs(u - 380) > (330 + v) * 1.04 or v > 0 and v > (min(u, 760 - u)) * .62: continue
        p = E((u, v)); r = g.choice([1.2, 1.2, 1.6, 2.2, 5.2], p=[.34, .26, .2, .12, .08]); r > 5 and stella(M, p, r, 49.5) or M([p - [.4, 0], p + [.4, 0]], r * .8, ("ffffff", "fde8a8", "c4d2f4")[int(g.integers(3))], 49.4, a=.9)
    e = E((380, -300)); [M([e + 21 * k * np.array([math.cos(a), math.sin(a)]) * [1, .94] + (-3, 0), e + 21 * k * np.array([math.cos(a), math.sin(a)]) * [1, .94] + (3, 0)], 6.4, mixr(("5c0e22", "98203c", "cc4a60", "f09aa0"), np.clip(.52 - .42 * k * math.sin(a + .7) + g.normal(0, .05), 0, 1)), 56 + k, t=.1) for k, a in ((math.sqrt((i + .5) / 40), i * 2.4) for i in range(40))]; stella(M, e, 10, 58, "fbd0cc")          # 拆开的火漆


def tectum(F, M, g):
    """信封正面那三片，压在唱片前头。"""
    V = np.vstack([[(0, 0)], S_([(0, 0), (190, 126), (356, 238), (380, 246), (404, 238), (570, 126), (760, 0)], d=3)[1:-1], [(760, 0), (760, 430), (0, 430)]]); F.plate(E(V), 200, 3, "charta")
    sh = lambda p, a, b: mixr(PA, np.clip(a + b + g.normal(0, .025), 0, 1)); q_ = lambda p: np.linalg.inv(np.array([[math.cos(AN), -math.sin(AN)], [math.sin(AN), math.cos(AN)]])) @ (p - O0) / KE
    implere(M, E([(2, 2), (380, 252), (380, 330), (2, 428)]), 8, lambda p: sh(p, .80, -.00030 * q_(p)[0]), 230, ang=AN + .55, hue=1.6); implere(M, E([(758, 2), (380, 252), (380, 330), (758, 428)]), 8, lambda p: sh(p, .62, .00010 * (q_(p)[0] - 380)), 230, ang=AN - .55, hue=1.6)
    B = np.vstack([[(4, 428)], S_([(4, 428), (190, 304), (352, 218), (380, 210), (408, 218), (570, 304), (756, 428)], d=3)[1:-1], [(756, 428)]]); M(E(B[2:-2:14]) - [0, 5], 7, "c49a98", 233, a=.55, t=.2); implere(M, E(B), 8, lambda p: sh(p, .92, -.00050 * (430 - q_(p)[1])), 234, ang=AN, hue=1.6); M(E(B[1:-1:12]), 1.6, "a87878", 236, a=.8, t=.1); M(E(B[1:-1:12]) + [0, 3], 1.8, "ffffff", 236.2, a=.9, t=.1)
    M(E(V[1:-3:12]), 1.8, "a87878", 236, t=.05); M(E(V[1:-3:12]) + [0, 3.4], 2, "ffffff", 236.2, a=.9, t=.05)
    for a, b, n in (((0, 14), (0, 420), 9), ((10, 430), (752, 430), 17), ((760, 420), (760, 14), 9)):          # 航空信的边
        a, b = np.array(a, float), np.array(b, float); d = (b - a) / n; m = np.array([d[1], -d[0]]) / np.linalg.norm(d)
        for i in range(n):
            for f, c in ((.10, "d2546e"), (.60, "6484c4")): p = a + d * (i + f); w = np.linalg.norm(d) * .13; [M(E([p + d / np.linalg.norm(d) * (o * w), p + d / np.linalg.norm(d) * (o * w + 7) + m * 15]), w * .62, c, 238, t=.02) for o in (-.5, .5)]


def discus(F, M, g):
    th = lin(0, 6.2832, 120)[:-1]; F.plate(DI + RD_ * np.stack([np.cos(th), np.sin(th)], 1), 100, 5, "aurum2"); w = lambda a, a0, s: math.exp(-(math.remainder(a - a0, 2 * math.pi) / s) ** 2)
    def lum(a, r): return .36 + .56 * w(a, -2.25, .34) + .46 * w(a, .89, .30) + .22 * w(a, -1.3, .2) + .18 * w(a, 1.9, .22) - .20 * w(a, -.6, .6) - .22 * w(a, 2.6, .6) + .06 * math.sin(r * .9)
    for r in np.arange(77, RD_ - 1, 5.6):
        n = max(10, int(2 * math.pi * r / 46)); a0 = g.uniform(0, 6)
        for i in range(n): a = a0 + i / n * 6.2832; d = 6.2832 / n * .56; M([DI + r * np.array([math.cos(a + t), math.sin(a + t)]) for t in (-d, 0, d)], 3.3, mixr(AVR, np.clip(lum(a, r) + g.normal(0, .035), .05, 1)), 130 + g.random() * .5, t=.05)
    for r, c, al, wd in ([(r, "7a4414", .42, .8) for r in np.arange(83, 198, 8.4)] + [(112, "5a3010", .8, 1.8), (115, "fff2c0", .8, 1.4), (153, "5a3010", .8, 1.8), (156, "fff2c0", .8, 1.4), (RD_ - 3, "fff2c0", .9, 1.6), (RD_ - 7, "7a4414", .7, 1.4)]): [M([DI + r * np.array([math.cos(t), math.sin(t)]) for t in lin(a, a + .82, 9)], wd, c, 132, a=al, t=.02) for a in lin(0, 5.49, 8)]
    L = [DI + 72 * np.array([math.cos(a), math.sin(a)]) for a in lin(0, 6.2832, 50)[:-1]]; implere(M, L, 6, lambda p: mixr(("dca0a0", "f4ccc8", "fde8e2", "fffaf6"), np.clip(.62 - .0032 * ((p - DI) @ [.6, .8]) + g.normal(0, .03), 0, 1)), 134, ang=AN); M(L + L[:1], 2.0, "8a4c18", 135, t=0); M([DI + 66 * np.array([math.cos(a), math.sin(a)]) for a in lin(0, 6.2832, 50)], 1.0, "c4788a", 135, t=0)
    s = SimpleNamespace(M=M); f = lambda Q: DI + np.stack([Q[:, 0] * math.cos(AN) - Q[:, 1] * math.sin(AN), Q[:, 0] * math.sin(AN) + Q[:, 1] * math.cos(AN)], 1); littera(s, "THE SOUNDS", 0, -44, 13.5, "8a2a4c", z=136, f=f, cen=True, r=1.3, gap=.24); littera(s, "OF EARTH", 0, 28, 13.5, "8a2a4c", z=136, f=f, cen=True, r=1.3, gap=.24); M([DI - [.6, 0], DI + [.6, 0]], 9, "8a4c18", 136); M([DI - [.6, 0], DI + [.6, 0]], 6.6, "fbf1ea", 136.2)


def cerebrum(F, M, g):
    """脑波纸：一折一折，三道线从头走到尾。"""
    n = 10; X = [798 + 149 * i for i in range(n + 1)]; b = lambda x: np.interp(x, [800, 930, 1130, 1400, 1700, 2000, 2290], [262, 238, 312, 388, 350, 246, 168]); T = [np.array([X[i], b(X[i]) + (26 if i % 2 else -26)]) for i in range(n + 1)]; H = lin(184, 142, n + 1); BT = [T[i] + [-8, H[i]] for i in range(n + 1)]; W = ("c09aa0", "dcc0c0", "f0e0da", "fcf5ee", "ffffff")
    U = lambda i, s, t: (T[i] * (1 - s)[:, None] + T[i + 1] * s[:, None]) * (1 - t)[:, None] + (BT[i] * (1 - s)[:, None] + BT[i + 1] * s[:, None]) * t[:, None]
    K = np.arange(0, n, 1 / 90); al = np.interp(K, [0, 2, 4.6, 6.0, 10], [.6, .9, 1.0, 1.35, 1.0]); fr = 7.2 + 1.2 * np.sin(K * 1.1); eeg = al * (.055 * np.sin(np.cumsum(fr) / 90 * 6.283) + .030 * np.sin(K * 81 + 2 * np.sin(K * 3)) + .018 * g.normal(0, 1, len(K)))          # 脑波
    B = [0.18]
    while B[-1] < n: B.append(B[-1] + np.interp(B[-1], [0, 4.4, 5.0, 6.6, 7.2, 10], [.52, .50, .24, .22, .46, .52]) * (1 + g.normal(0, .03)))
    qrs = np.array([(-.10, 0), (-.075, -.018), (-.05, 0), (-.022, 0), (-.014, .022), (0, -.150), (.014, .050), (.024, 0), (.06, 0), (.085, -.030), (.115, 0)]); ec = np.zeros_like(K)          # 心跳
    for t0 in B: ec += np.interp(K - t0, qrs[:, 0], qrs[:, 1], left=0, right=0)
    eo = .030 * np.tanh(4 * np.sin(K * 1.7 + 1)) + .014 * np.sin(K * 5.1)
    for i in range(n):
        F.plate([T[i], T[i + 1], BT[i + 1], BT[i]], 60 + .1 * i, 2, "charta"); up = i % 2 == 0; k0 = .86 if up else .52; Y = np.array([T[i], T[i + 1], BT[i + 1], BT[i]]); d = T[i + 1] - T[i]
        implere(M, Y, 6, lambda p: mixr(W, np.clip(k0 + (.10 if up else -.10) * ((p - T[i])[0] / 147 - .5) * 2 + g.normal(0, .02), 0, 1)), 70, ang=math.pi / 2 + .04, hue=1.2, over=1.4); o = lambda s0, s1, t0, t1, m=8: U(i, lin(s0, s1, m), lin(t0, t1, m))
        for s in lin(.1, .9, 9): M(o(s, s, .02, .98), .8, "e4a8ac", 71, a=.55, t=.02, l=1.0)
        for t in lin(.08, .92, 10): M(o(.01, .99, t, t), .8, "e4a8ac", 71, a=.50, t=.02, l=1.0)
        for t in (0, 1): M(o(0, 1, t, t), 1.3, "a87878", 72, a=.85, t=.02, l=1.0)
        M([T[i] + [0, 2], BT[i] - [0, 2]], 1.6, "a87878" if up else "ffffff", 76, a=.85, t=.02, l=1.0); not up and M([T[i] + [3, 3], BT[i] + [3, -3]], 3.2, "b88a90", 73, a=.35, t=.05, l=1.0)
        J = np.nonzero((K >= i) & (K <= i + 1.001))[0]; s = K[J] - i
        for y0, w, a_, c, wd in ((.26, eeg, 1.25, "a8204c", 1.7), (.62, ec, 1.0, "c8343c", 1.9), (.88, eo, 1.0, "4a68b0", 1.5)):
            P = U(i, s, y0 + w[J] * a_); m = max(1, len(P) // 12); [M(P[a:a + 13], wd, hex_(c) * (1 if up else .88), 78, t=.02) for a in range(0, len(P) - 1, 12)]
    s_ = SimpleNamespace(M=M); i = 2; f = lambda Q: U(i, Q[:, 0], Q[:, 1]); scriptum(s_, "3 VI 77", .10, .015, .115, "7a4a5a", font="hand", z=79, f=lambda Q: U(i, .06 + (Q[:, 0] - .10) * 1.25, Q[:, 1]), wt=1.0, lim=1.2)
    return T, BT


def viator(F, M, g):
    """小小的旅行者号：白天线，朝着地球。"""
    c = np.array([2318.0, 246.0]); d = np.array([-.90, .43]); d /= np.linalg.norm(d); m = np.array([-d[1], d[0]]); X = lambda a, b: c + d * a + m * b; st = lambda P, w, col="4a4658", z=300, **k: M(np.array(P, float), w, col, z, **k)
    # 长杆
    a, b = X(-34, 10), np.array([2572.0, 520.0]); u = (b - a) / np.linalg.norm(b - a); v = np.array([-u[1], u[0]]); L = np.linalg.norm(b - a); [st([a + v * o, b + v * o * .4], 1.5, "7a5a3a", 301, t=.02) for o in (-6, 6)]; [st([a + u * L * k / 15 + v * 6 * (1 - .6 * k / 15) * (1 if k % 2 else -1), a + u * L * (k + 1) / 15 - v * 6 * (1 - .6 * k / 15) * (1 if k % 2 else -1)], 1.1, "c89a58", 301.2) for k in range(15)]; st([b - u * 7, b + u * 7], 5, "e8e4ea", 302); st([b - u * 7, b + u * 7], 2, "ffffff", 302.2)
    for (p, q, n_) in ((X(-30, 30), np.array([2342.0, 470.0]), 3), (X(-40, -30), np.array([2452.0, 74.0]), 0)):
        p, q = np.array(p), np.array(q); st([p + [1, 1], q + [1, 1]], 3.4, "3a3444", 301); st([p, q], 1.8, "b8b0c0", 301.2); w = (q - p) / np.linalg.norm(q - p)
        if n_:
            for k in range(3): e = q + w * (-60 + 31 * k); st([e - w * 11, e + w * 11], 11.5, "2e2a38", 303, t=0); st([e - w * 11, e + w * 11], 9.6, "8a8494", 303.1, c2="6a6474", t=0); r_ = np.array([-w[1], w[0]]); st([e - w * 10 + r_ * 4.5, e + w * 10 + r_ * 4.5], 2.4, "e4e0ea", 303.2); [st([e + w * o - r_ * 9, e + w * o + r_ * 9], 1.0, "3a3444", 303.3, t=0) for o in (-6, 0, 6)]
        else: st([q - w * 15, q + w * 9], 10, "3a3444", 303, t=0); st([q - w * 15, q + w * 9], 8, "d8a048", 303.1, t=0); st([q + [-10, 6], q + [-18, 13]], 6, "3a3444", 303.2); st([q + [-10, 6], q + [-17, 12]], 4, "8cb0d8", 303.3)
    # 身子
    Y = [X(-26, -46), X(-70, -40), X(-84, -14), X(-84, 18), X(-68, 42), X(-26, 46)]; F.plate(Y, 292, 3, "charta"); implere(M, Y, 5, lambda p: mixr(("2a2030", "5a4438", "a87434", "e8b850", "fbe8a8"), np.clip(.50 - .006 * ((p - c) @ [.3, .9]) + .26 * math.sin(p[0] * .4 + p[1] * .3) + g.normal(0, .08), 0, 1)), 306, ang=math.atan2(d[1], d[0])); [st([X(-28, o), X(-84, o * .5)], 1.1, "4a2a18", 307, a=.8) for o in (-26, 0, 26)]
    # 天线
    th = lin(0, 6.2832, 80); rim = np.array([X(58 * math.cos(t), 112 * math.sin(t)) for t in th[:-1]]); F.plate(rim, 300, 3, "niveus")
    for j, k in enumerate(lin(.06, .97, 13)):
        n = max(6, int(34 * k)); a0 = g.uniform(0, 6)
        for i in range(n):
            t = a0 + i / n * 6.2832; q = X(58 * k * math.cos(t) - 20 * (1 - k * k), 112 * k * math.sin(t)); q2 = X(58 * k * math.cos(t + 6.28 / n * 1.1) - 20 * (1 - k * k), 112 * k * math.sin(t + 6.28 / n * 1.1)); nn = np.array([math.cos(t), math.sin(t)]); li = .66 - .34 * k * (nn[0] * .86 - nn[1] * .30); M([q, (q + q2) / 2, q2], 4.8, mixr(("8c86a4", "b4b0c8", "dcdae6", "f6f4f8", "ffffff"), np.clip(li + g.normal(0, .03), 0, 1)), 310 + .1 * k, t=.05)
    M([X(58 * math.cos(t), 112 * math.sin(t)) for t in th], 2.4, "6a647c", 312, t=0); M([X(58 * math.cos(t) + 1.5, 112 * math.sin(t)) for t in lin(1.2, 5.0, 30)], 1.6, "ffffff", 312.2, t=.3); [M([X(-20, 0), X(29 * math.cos(t) - 15, 56 * math.sin(t)), X(58 * math.cos(t), 112 * math.sin(t))], .9, "a49eb8", 311, a=.6, t=.1) for t in lin(0, 5.76, 12)]
    e = X(74, 0); [st([X(52 * math.cos(t), 100 * math.sin(t)), e], 1.8, "6a5a68", 313, t=.02) for t in (.6, 2.7, 4.7)]; st([e - m * 13, e + m * 13], 6.4, "3a3444", 314, t=.2); st([e - m * 12, e + m * 12], 4.6, "f2dce0", 314.1, t=.2)


def build(M):
    F = Forma((160, 20, 2620, 930)); g = np.random.default_rng(1977); involucrum(F, M, g); discus(F, M, g); cerebrum(F, M, g); tectum(F, M, g); viator(F, M, g); F.paint()
    for p, r in (((1052, 156), 13), ((1236, 214), 8), ((1440, 262), 10), ((1652, 190), 7), ((1836, 128), 12), ((2052, 84), 8), ((2190, 506), 9), ((1986, 566), 12), ((1720, 660), 8), ((1470, 722), 10), ((1210, 690), 7), ((2420, 640), 7), ((2540, 200), 9)): stella(M, p, r, 20, "e0a83c", "fff2c0")          # 从信封里跟出来的几颗
    return F


if __name__ == "__main__": M = Manus(5); F = build(M); pinge(F, sys.argv[1], float(sys.argv[2]), extra=M.S, hue=.010, sub=umbra(float(sys.argv[2]), [(345, 985, 870, 8, 80)]))
