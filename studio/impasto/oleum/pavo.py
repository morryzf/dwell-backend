"""一根孔雀毛，照真的长：羽轴、眼 (瞳仁、蓝、青、铜、暗边、黄绿、藕，一圈一圈)、松着的羽枝。

眼不是画上去的一块图案：先把一根根羽枝铺出去，走到哪一圈就换哪一圈的颜色，边自己就毛了。

    S = pavo(M, 羽轴的几个点, RO=122, n=54)          # 点从插笔的那一头到眼；RO 眼的半宽；n 松着的羽枝有几根
    pinge(F, 前缀, K, extra=M.S, tego=[(S, 9)])       # 羽轴盖住的地方褐线让开
"""
from ictus import *


def pavo(M, spine, RO=122.0, n=54, bare=215, cut=0, z=0, seed=12):
    """bare 根上光着的一段有多长；cut 羽轴从第几点起才画 (前头藏在孔里)；z 整根排在第几层。回来的是羽轴。"""
    g = np.random.default_rng(seed); k_ = RO / 122.0; lin = np.linspace; S = np.array(spl(spine, False, 2)); S = resample(S, 4.0); L = alen(S); T, N = nrm(S); N = N * np.where((N @ np.array([.3, -1.0]))[:, None] < 0, -1, 1); Lt = L[-1]; ip = lambda A, s: np.array([np.interp(s, L, A[:, k]) for k in (0, 1)]); un = lambda v: v / np.linalg.norm(v)
    e = un(ip(T, Lt - 30)); m = np.array([e[1], -e[0]]); m = m if m[1] < 0 else -m; C = S[-1] + e * 16 * k_          # 眼的正中；e 朝梢，m 朝上

    def barba(b, tv, nv, a0, l, cu, n=34, wv=0.0, ph=0.0):
        """一根羽枝：从 b 出去，跟轴岔开 a0，慢慢往 cu 弯。"""
        s = lin(0, 1, n); an = a0 + (cu - a0) * s ** .9 + wv * np.sin(s * 5 + ph) * s; d = np.cos(an)[:, None] * tv + np.sin(an)[:, None] * nv; return b + np.vstack([[0, 0], np.cumsum(d[1:], 0) * l / (n - 1)])

    def pilus(P, z, w0, cs, lb=12.5, step=2.7, a=0.0, sh=1.0):
        """一根松着的羽枝：中间一道芯，两边密密的小毛，绿到金到铜，一段一段地闪。"""
        w0, lb, step = w0 * k_, lb * k_, step * max(.8, k_); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; ln = d[-1]; t_, n_ = nrm(P); ph, fr = g.uniform(0, 6.3), g.uniform(7, 11); gl = hex_(("f2efa6", "bfeed4", "fbd9bd", "fce9ae")[int(g.integers(4))]); at_ = lambda f: [np.array([np.interp(f * ln, d, A[:, k]) for k in (0, 1)]) for A in (P, t_)]
        def tinct(f, j=0.0): x = float(np.clip(f * (len(cs) - 1) + j, 0, len(cs) - 1.001)); i = int(x); return hex_(cs[i]) * (1 - x + i) + hex_(cs[i + 1]) * (x - i)
        W = lambda f: w0 * (1 - .80 * f ** 1.2); nb_ = 6; e = lin(a, 1, nb_ + 1)
        for i in range(nb_): f0, f1 = e[i], e[i + 1]; Q = np.stack([at_(f)[0] for f in lin(max(0, f0 - .015), f1, 5)]); M(Q, W(f0) * .92, tinct((f0 + f1) / 2) * (.60 + .22 * f0) * sh, z + .01 * i, t=float(1 - W(f1) / W(f0)), g=.08)
        for q in np.arange(a * ln + 2, ln - 6.0, step):
            f = q / ln; p, u = at_(f); v = np.array([-u[1], u[0]]); s_ = np.clip((math.sin(f * fr + ph) - .15) / .7, 0, 1)
            for sd in (-1, 1): lt = (v * sd) @ np.array([-.5, -.85]) > 0; c = tinct(f, g.normal(0, .25)) * (1.10 if lt else .84); c = c * (1 - .62 * s_ * lt) + gl * .62 * s_ * lt + g.normal(0, 5, 3); o = math.radians(g.uniform(15, 31)); w = u * math.cos(o) + v * sd * math.sin(o); l_ = lb * (1 - .60 * f) * g.uniform(.70, 1.20); M([p, p + w * l_ * .55, p + w * l_ + u * 1.6], 1.0 * (1 - .22 * f), c * sh, z + .5 + g.uniform(0, .1), t=.70, l=1.12)
        I = np.unique(np.linspace(int(a * (len(P) - 1)), len(P) - 1, 9).astype(int)); M(P[I], .8, "6e5a30", z + .7, t=.7, a=.75)

    def oculus(p):
        """眼上这一点是哪一圈：0 瞳仁，1 蓝，2 青，3 铜，4 暗边，5 黄绿，6 藕，7 外头。"""
        q = (p - C) / RO; s, n = q @ e, q @ m; r = lambda s0, a, b: np.hypot((s - s0) / a, n / b)
        pu = np.where((np.abs(n) < .015 + .42 * np.clip(-(s + .06), 0, 1)) & (s < -.05), 9, r(-.08, .33, .42)); o = np.full(len(p), 7); br = r(.10, 1.02, .97)
        for k, v in ((6, br < 1.31), (5, br < 1.20), (4, br < 1.05), (3, br < 1.0), (2, r(-.19, .55, .65) < 1), (1, r(-.15, .42, .52) < 1), (0, pu < 1)): o = np.where(v, k, o)
        return o, br
    PAL = [("0d0b33", "17124a", "231a63"), ("1a3fa8", "2456c4", "2c3aa0"), ("1f9fb8", "35bcc8", "6fd6d0"), ("a8672c", "c4873c", "8f4f26"), ("4a3420", "5a4426", "3e3a1e"), ("8fae3c", "b5c94e", "d9d873"), ("c3a2b6", "d9b8b4", "a89a9c"), ("6b8238", "93a044", "a07c3c")]
    rows = []; nb, dm = 46, {-1: 0.0, 1: 0.0}
    for sd in (-1, 1):
        for k in range(nb):
            f = k / (nb - 1); d = 1.95 * RO * f ** 1.10; s0 = Lt + 8 - d; b = ip(S, min(s0, Lt)) + un(T[-1]) * max(0, s0 - Lt); tv, nv = un(ip(T, min(s0, Lt - 2))), un(ip(N, min(s0, Lt - 2))) * sd; a0 = math.radians((0 if sd < 0 else 2.6) + 60 * f ** .72) + g.normal(0, .012); P = barba(b, tv, nv, a0, 3.0 * RO, a0 * .74, n=80); o, br = oculus(P); ins = np.nonzero(o < 7)[0]
            if len(ins) < 6 or o.min() > 5: continue                       # 挨不着眼的，归松着的那几根
            dm[sd] = max(dm[sd], d); j = ins[-1]; j = min(79, j + int(g.uniform(.12, .30) * 80 * (1.0 if f < .55 else 1.0))); P = barba(b, tv, nv, a0, 3.0 * RO * j / 79, a0 * (.74 + .26 * (1 - j / 79)), n=46); o, br = oculus(P); j0 = np.nonzero(o < 7)[0][-1]; q = np.clip((np.arange(46) - j0) / max(1, 45 - j0), 0, 1) ** 1.8; P = P + (nv * g.normal(.10, .22) * RO * .34 + np.array([0, 5.0]))[None, :] * q[:, None]; rows.append((P, f, sd, k))
    fm = max(r_[1] for r_ in rows)
    for P, f, sd, k in rows:
        o, br = oculus(P); I = np.nonzero(o < 7)[0]; Q = P[I[0]:I[-1] + 1]
        if len(Q) > 6 and f < fm - .05: M(Q[np.unique(np.linspace(0, len(Q) - 1, 9).astype(int))], 5.4 * k_, "2c3018", z + 500 - 6 * f, c2="3c2c1a", g=.2)
    for P, f, sd, k in rows:
        o, br = oculus(P); q = np.r_[0, np.nonzero(np.diff(o))[0] + 1, len(o)]
        for a, b in zip(q[:-1], q[1:]):
            c = o[a]; seg = P[a:min(len(P), b + 1)]
            if len(seg) < 2: continue
            if c == 7 and a <= 6:                           # 从羽轴到眼边上那一截
                if len(seg) < 12 or k % 2: pilus(seg, z + 499 - 6 * f, 4.2, ("3a7a54", "5f9648", "8aa246", "a8a84c"), lb=9, step=3.0)
                continue
            if c == 7 and a > 6: pilus(P[max(0, a - 2):], z + 506 - 6 * f, 3.6, ("a0ac50", "c8b45c", "c89450", "b4705a"), lb=9, step=3.0); continue
            ql = np.linalg.norm(np.diff(seg, axis=0), axis=1).sum(); mx = {3: 62, 4: 30, 5: 40, 6: 26}.get(c, 90) * k_; nc = max(1, int(round(ql / mx * g.uniform(.85, 1.15)))); e_ = np.linspace(0, len(seg) - 1, nc + 1).round().astype(int)
            for h in [seg[max(0, u - 1):v + 1] for u, v in zip(e_[:-1], e_[1:]) if v > u]:
                mid = (h[len(h) // 2] - C) / RO; lt = .5 + .5 * float(np.clip(mid @ np.array([-.6, -.75]), -1, 1)); col_ = hex_(PAL[c][int(g.integers(3))]) * (.86 + .32 * lt) + g.normal(0, 4, 3)
                if c == 3: col_ = col_ * (1 - .5 * lt) + hex_("e6b858") * .5 * lt
                M(h[np.unique(np.linspace(0, len(h) - 1, min(7, len(h))).astype(int))], (5.0 if c != 7 else 3.8) * k_, col_, z + 510 - 6 * f + (.5 if c < 3 else 0), c2=PAL[c][int(g.integers(3))], g=.10, l=1.15)
    # 松着的羽枝：n 根，一边一半
    CS = (("2f7a5c", "5f9a48", "b0a848", "c0803e", "a85a4a"), ("3a8a70", "7fa648", "c4a84a", "b86c40", "9c5260"), ("4a8a44", "98a848", "c8a050", "c07850", "b0686a")); s2, n2 = float(bare), n // 2
    for k in range(n2):
        for sd in (-1, 1):
            f = (k + (.5 if sd > 0 else .1)) / n2; s1 = Lt + 8 - dm[sd] - 7; s0 = s1 + (s2 - s1) * f ** 1.12; b = ip(S, s0); tv, nv = un(ip(T, s0)), un(ip(N, s0)) * sd; a0 = math.radians(np.interp(f, [0, .06, .16, .4, 1], [49, 53, 58, 54, 42])) + g.normal(0, .035); l = np.interp(f, [0, .1, .35, .75, 1], [232, 226, 206, 176, 104]) * k_ * g.uniform(.90, 1.10); P = barba(b, tv, nv, a0, l, a0 * (np.interp(f, [0, .06, .16, .3], [.66, .48, .32, .38]) + g.uniform(-.22, .22) * min(1, .25 + f * 5)), wv=g.uniform(-.28, .40), ph=g.uniform(0, 6)); P[:, 1] += (30 if sd < 0 else 14) * k_ * lin(0, 1, len(P)) ** 2.2; pilus(P, z + 470 - 30 * f, 5.4, CS[int(g.integers(3))])
    # 羽轴：朝光的一边亮，转弯的地方慢慢过
    nS = len(S); w = np.interp(lin(0, 1, nS), [0, .14, .4, .8, 1], [9.0, 8.4, 6.0, 4.0, 2.0]) * k_; hz = z + 520
    for a in range(cut, nS - 5, 14):
        J = np.arange(a, min(nS - 4, a + 17)); r = w[J].mean(); I = np.linspace(0, len(J) - 1, 6).astype(int); q, nn = S[J][I], N[J][I]; lk = nn @ np.array([-.64, -.77]); ka = float(np.clip(abs(lk.mean()) / .45, 0, 1)); nn = nn * np.sign(lk.mean() + 1e-9); mx = lambda p, q_: hex_(p) * ka + hex_(q_) * (1 - ka); M(q - nn * r * .3 * ka, r * (1.0 + .12 * ka), mx("8a5648", "b98a74"), hz); M(q, r * .86, "efd9c2", hz + 1, c2="f8e8da"); M(q + nn * r * .30 * ka, r * .36, "fffaf2", hz + 2, l=1.35)
    return S[cut:]
