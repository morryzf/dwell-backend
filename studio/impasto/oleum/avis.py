"""一只鹧鸪，照真的长 (Francolinus pintadeanus 雄鸟)。

尺寸写毫米，x 朝前 (右)，y 朝上，脚底正中是原点。先摆轮廓：上边一条、下边一条，一对一对地连，
身子就是两条线中间鼓起来的一片。羽毛一片一片铺在这片身子上，珠子点、细横纹、脸是另外的笔 (stillae)。

    A = Avis(F, (446, 645)); A.totum(); extra = A.stillae()
"""
from ictus import *
from scipy.interpolate import CubicSpline

materia("nigra", "070609 100d11 1c171c 2c252b 453c40 6d6061 a39690", ink="0c080a", gloss=.08, lift=.0)
materia("fusca", "140b09 25160f 3a2417 543722 775337 a27c58 d2b48f", ink="140b08", gloss=.05)
materia("castanea", "230905 43140a 6a220e 8f3816 b2532a d3824f eebd90", ink="260a05", gloss=.06, lift=.02)
materia("crocea", "5a2408 96440e cc6c14 ea942a f7ba58 fddb96 fff3d2", ink="4a1c08", gloss=.14)
materia("cornea", "0a0a0c 18181c 2b2b31 47474f 71717a a7a7ad e2e2e4", ink="08080a", gloss=.22)
materia("rubens", "4a0a14 861526 bd2a38 dc4a4c ee7466 f7a088 fdcfb8", ink="4a0c12", gloss=.10, lift=.0)
materia("aurea", "6e2a0a a84e14 d57a24 eda03e f6bf66 fbd894 fff0cc", ink="4a100c", gloss=.10, lift=.0)
RAD.update(rubens=7.0, aurea=7.0, nigra=8.5, fusca=6.5, castanea=7.5, crocea=4.2, cornea=3.4); SEG.update(rubens=40, aurea=40, nigra=40, fusca=44, castanea=40, crocea=26, cornea=20)
TIP.update(rubens=dict(g=.06, d=.01), nigra=dict(g=.18, d=.03), fusca=dict(g=.12, d=.02), castanea=dict(g=.12, d=.02), crocea=dict(g=.05, d=0), cornea=dict(g=.05, d=0))

# 上边、下边，一对一对 (毫米)
PAR = [((101, 254.5), (101, 246.5)), ((96, 261), (98.5, 240)), ((83, 266), (91, 231)), ((67.5, 262), (85, 220)), ((57.5, 248), (82.5, 208)), ((53.5, 229), (83.5, 194)), ((47.5, 209), (88, 176)),
       ((34, 190.5), (92.5, 153)), ((12, 178), (91, 127)), ((-12, 171), (81, 99)), ((-38, 167.5), (60, 75)), ((-62, 166.5), (30, 58)), ((-82, 167.5), (-8, 53)), ((-97, 169.5), (-42, 64)), ((-106, 172), (-72, 90)), ((-111, 174), (-100, 136))]
_L_ = np.array([-.52, -.62, .59]); _L_ = _L_ / np.linalg.norm(_L_)


class Avis:
    def __init__(s, F, o, sc=2.2, tilt=12, z=0):
        s.F, s.o, s.sc, s.z = F, np.asarray(o, float), sc, z; s.S = []; s.g = np.random.default_rng(21)
        T, B = [np.array([p[k] for p in PAR], float) for k in (0, 1)]; w = np.array([1, 1, 1, .92, .62, .28, .08] + [0] * (len(PAR) - 7)); s.piv, s.tilt = np.array([74.0, 236.0]), tilt      # 头仰起来几度，往脖子下慢慢没了
        T, B = [np.stack([s.rot(p, tilt * q) for p, q in zip(P, w)]) for P in (T, B)]; n = 240; t = np.linspace(0, 1, len(PAR)); u = np.linspace(0, 1, n); s.T, s.B = [CubicSpline(t, P, bc_type="natural")(u) for P in (T, B)]
        V = np.linspace(-1, 1, 61)[None, :]; M = (s.T + s.B) / 2; D = (s.B - s.T) / 2; hw = np.linalg.norm(D, axis=1); P = np.zeros((n, 61, 3)); P[..., :2] = M[:, None] + D[:, None] * V[..., None]; P[..., 2] = (hw[:, None] * .92) * np.sqrt(np.clip(1 - V ** 2, 0, 1)); s.grid = P

    def rot(s, p, a, piv=None): a = math.radians(a); q = s.piv if piv is None else piv; d = np.asarray(p, float) - q; return q + np.stack([d[..., 0] * math.cos(a) - d[..., 1] * math.sin(a), d[..., 0] * math.sin(a) + d[..., 1] * math.cos(a)], -1)

    def px(s, p, z=0.0):
        """毫米到画布。"""
        p = np.asarray(p, float); x = s.o[0] + p[..., 0] * s.sc; y = s.o[1] - p[..., 1] * s.sc; zz = (p[..., 2] if p.shape[-1] > 2 else 0) * s.sc + s.z + z; return np.stack([x, y, np.broadcast_to(zz, x.shape)], -1)

    def at(s, u, v):
        """身子上的一点 (毫米，三维)。u 从嘴根到尾根，v 从背 (-1) 到肚子 (1)。"""
        u = np.clip(np.atleast_1d(np.asarray(u, float)), 0, 1); v = np.clip(np.atleast_1d(np.asarray(v, float)), -1, 1); u, v = np.broadcast_arrays(u, v); G = s.grid; a, b = u * (G.shape[0] - 1), (v + 1) / 2 * (G.shape[1] - 1); i, j = np.minimum(a.astype(int), G.shape[0] - 2), np.minimum(b.astype(int), G.shape[1] - 2); f, g = (a - i)[..., None], (b - j)[..., None]; return (G[i, j] * (1 - f) + G[i + 1, j] * f) * (1 - g) + (G[i, j + 1] * (1 - f) + G[i + 1, j + 1] * f) * g

    def light(s, u, v):
        """那一点朝光几分，0 到 1。"""
        u, v = np.asarray(u, float), np.asarray(v, float); e = 5e-3; a = s.at(np.minimum(u + e, 1), v) - s.at(np.maximum(u - e, 0), v); b = s.at(u, np.minimum(v + .03, .98)) - s.at(u, np.maximum(v - .03, -.98)); a, b = a * [1, -1, 1], b * [1, -1, 1]; n = np.cross(a, b); n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9; n = np.where(n[..., 2:] < 0, -n, n); return np.clip((n @ _L_ + .30) / 1.30, 0, 1)

    def add(s, P, r, c, z, c2=None, neat=True, **k):
        """另外的一笔。P 毫米，r 半宽 (画布)。neat 两头收齐。"""
        q = s.px(P)[..., :2]; h = lambda c: hex_(c) if isinstance(c, str) else np.asarray(c, float); m = float(np.clip(round(r * .95), 3, 24)); r = 2 * r / (1.84 + 3.5 / m)
        if neat and len(q) > 1:
            e = lambda a, b: a + (b - a) * min(.45, 1.6 / (np.linalg.norm(b - a) + 1e-6)); q = np.vstack([q[:1], e(q[0], q[1])[None], q[1:-1], e(q[-1], q[-2])[None], q[-1:]])
        s.S.append(dict(p=np.round(q, 1).tolist(), r=round(float(r), 2), c=np.clip(h(c), 0, 255).round().tolist(), c2=None if c2 is None else np.clip(h(c2), 0, 255).round().tolist(), z=float(z), m="avis", **{**dict(g=.05, d=0, l=1.15), **k}))

    # ── 一片羽毛 ──
    def pluma(s, C, w, mat, mat2=None, z=2.0, q=None, tip=.62, tone=0.0, rim=None, cup=.35, n=26):
        """C 羽轴 (毫米，(n,2) 或 (n,3))，w 半宽，tip 从几成起收圆。"""
        C = np.asarray(C, float); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C[:, :2], axis=0), axis=1))]; t = np.linspace(0, 1, n); C = np.stack([np.interp(t * d[-1], d, C[:, k]) for k in range(C.shape[1])], 1); Z = C[:, 2] if C.shape[1] > 2 else np.zeros(n)
        N = nrm(C[:, :2])[1]; wd = w * np.minimum(np.interp(t, [0, .12, .3, 1], [.62, .84, 1, 1]), np.sqrt(np.clip(1 - np.clip((t - tip) / (1 - tip), 0, 1) ** 2.2, 0, 1)) + .02); v = np.linspace(-1, 1, 15); T, V = np.meshgrid(t, v, indexing="ij")
        P = np.zeros((n, 15, 3)); P[..., :2] = C[:, None, :2] + N[:, None] * (V * wd[:, None])[..., None]; P[..., 2] = Z[:, None] + z + w * cup * (1 - V ** 2) + 1.2 * T
        s.F.patch(s.px(P), mat, mat2, q=q(T, V) if q else None, tone=tone + .05 * T - .05 * np.exp(-(V / .10) ** 2), grain=(2.0, 14), ga=.05, rim=rim); return P

    def corpus(s): s.F.patch(s.px(s.grid), "nigra", tone=np.full(s.grid.shape[:2], -.02), grain=(9, 30), ga=.05); s.me = s.F.id; s.z0 = float(s.px(s.grid)[..., 2].mean()) + 5

    def calamus(s, C, w, z, dk, md, lt, ed=None, li=.7, t=.10, side=1, el=1.0):
        """一根羽毛四笔：深的垫着，羽色，迎光那边一道亮，边上一条。C 羽轴 (毫米)，w 半宽，side 亮在哪边。"""
        g = s.g; C = np.asarray(C, float)[:, :2]; d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]; q = np.linspace(0, d[-1], 9); C = np.stack([np.interp(q, d, C[:, k]) for k in (0, 1)], 1); T, N = nrm(C); N = N * (1 if N[4, 1] > 0 else -1) * side; k = .52 + .62 * li; j = g.normal(0, 7, 3); c = lambda h: hex_(h) * k + j
        s.add(C - N * w * .10 + [0, -.4], w * 1.10 * s.sc, hex_(dk), z, t=t, g=.10); s.add(C, w * .90 * s.sc, c(md), z + .5, c2=c(lt) * .5 + c(md) * .5, t=t, g=.12, l=1.05); s.add(C[1:8] + N[1:8] * w * .40, w * .34 * s.sc, c(lt), z + .8, t=.25, g=.12, l=1.3)
        if ed: th = np.linspace(-1.55, 1.15, 13); O = C[-1] - T[-1] * w * .25; E = np.vstack([(C[4:8] - N[4:8] * w * .93), O + T[-1] * (np.cos(th) * w * 1.02)[:, None] + N[-1] * (np.sin(th) * w * .93)[:, None]]); s.add(E, .62 * el * s.sc, c(ed), z + 1.0, l=1.25)
        return C, T, N

    def cauda(s, n=5):
        """尾羽：黑的，扇开一点，根上一道一道细的白。"""
        r = np.array([-94.0, 158.0]); g = s.g; z = s.z + 20
        for i in range(n):
            k = i / (n - 1); a = math.radians(180 - (23 - 21 * k)); l = 58 - 11 * abs(k - .25); d = np.array([math.cos(a), math.sin(a)]); p = r + np.array([0, 9 - 18 * k]); m = np.array([-d[1], d[0]]); C = spl([tuple(c) for c in (p, p + d * l * .5 + m * (-3.0 + 3 * k), p + d * l)], False, 2)
            C, T, N = s.calamus(C, 6.8, z - 3 * i, "050406", "1b161d", "57505f", None, li=.95 - .45 * k, t=.02)
            for t in np.arange(.06, .60, .078): c = np.array([np.interp(t * 8, np.arange(9), C[:, q]) for q in (0, 1)]); tt, nn = T[int(t * 8)], N[int(t * 8)]; v = np.linspace(-.82, .82, 6); s.add(c + nn * (v * 6.2)[:, None] + tt * (1.3 * (1 - v ** 2) - 1.0 * np.sin(v * 4 + i))[:, None], 1.45, hex_("f3ecdf") * (.98 - .30 * k), z - 3 * i + 1.6, l=1.2)
            s.add(C[-3:] + T[-3:] * 1.5, 2.0 * s.sc, hex_("4a3528") * (1.1 - .4 * k), z - 3 * i + 1.7, t=.3)

    def crissum(s):
        """尾巴底下那一撮栗红的软毛：先垫一层深的，再一层压一层，梢上亮。"""
        g = np.random.default_rng(4); z = s.z + 30; B = lambda k: s.at(.985 - .10 * k, .02 + .86 * k)[0][:2]
        for i in range(9): k = i / 8; p = B(k); a = math.radians(170 + 30 * k); d = np.array([math.cos(a), math.sin(a)]); s.add(np.stack([p + [6, 1], p + d * 6, p + d * (15 - 5 * k)]), 6.6 * s.sc, "4a170a", z - 4, c2="6a240e", t=.35)
        for r in range(3):
            n = 6 + r
            for i in range(n):
                k = (i + .5 * (r % 2)) / (n - .5); p = B(k) + g.normal(0, .9, 2); a = math.radians(163 + 36 * k + g.uniform(-6, 6)); d = np.array([math.cos(a), math.sin(a)]); p = p - d * (7 * r - 5); l = g.uniform(17, 21) * (1.0 - .22 * k); C = spl([tuple(c) for c in (p, p + d * l * .5 + [0, -1.0], p + d * l)], False, 1.5); s.calamus(C, 5.2, z + 5 * r + .3 * i, "35100a", "943a17", "e09050", "f0b478", li=.92 - .52 * k + .05 * r, t=.30, el=.55)

    def ala(s):
        """收着的翅膀，从后往前铺：飞羽、长覆羽、短覆羽、肩上那块栗红。"""
        g = np.random.default_rng(11); zb = float(s.px(s.grid)[:, 15:45, 2].max()) + 6
        def row(uv0, uv1, n, du, dv, w, dk, md, lt, ed, z, li0=0.0, t=.10, el=1.0, bead=0, bar=0, wob=.007):
            for i in range(n):
                k = i / max(1, n - 1); u0 = uv0[0] + (uv1[0] - uv0[0]) * k + g.uniform(-wob, wob); v0 = uv0[1] + (uv1[1] - uv0[1]) * k + g.uniform(-wob, wob); q = np.linspace(0, 1, 9); C = s.at(u0 + du * q, v0 + (dv if np.isscalar(dv) else dv[0] + (dv[1] - dv[0]) * k) * q); li = float(np.clip(s.light(u0 + du * .5, v0), 0, 1)[0] if np.ndim(s.light(u0 + du * .5, v0)) else s.light(u0 + du * .5, v0)) + li0; zz = zb + z + 1.6 * i; C, T, N = s.calamus(C, w * g.uniform(.95, 1.05), zz, dk, md, lt, ed, li=li, t=t, el=el)
                if bead:                                                      # 覆羽上一片两颗珠子
                    for sg in (-1, 1): c = C[6] + N[6] * w * .42 * sg + T[6] * (.6 if sg > 0 else -.6); s.add(np.stack([c - T[6] * 1.5, c + T[6] * 1.5]), bead * s.sc * g.uniform(.9, 1.1), hex_("fbf1da") * (.72 + .32 * li), zz + 1.2, l=1.4)
                for j in range(bar): c = C[2 + int(j * 6 / bar)] + T[4] * (j * 6 / bar % 1) * 2; s.add(np.stack([c - N[4] * w * .78 + T[4] * 1.6, c - N[4] * w * .30, c + N[4] * w * .12 + T[4] * .8]), .95 * s.sc, hex_("e6c48c") * (.62 + .42 * li), zz + 1.2, l=1.25)
        row((.690, .20), (.720, -.40), 5, .262, (-.02, .20), 7.4, "0c0706", "45291a", "8f6846", "c08a56", 0, t=.34, bar=5)
        row((.640, .34), (.668, -.46), 6, .118, .02, 9.0, "060405", "2b2023", "645250", "a8522a", 16, bead=2.5)
        row((.590, .42), (.618, -.40), 6, .110, .02, 9.0, "060405", "281e22", "61504f", "a8522a", 30, bead=2.6)
        row((.540, .40), (.566, -.46), 6, .104, .02, 8.8, "060405", "281e22", "61504f", "a8522a", 44, bead=2.5)
        row((.492, .40), (.516, -.34), 5, .098, .02, 8.4, "060405", "281e22", "61504f", "a8522a", 58, bead=2.3)
        row((.600, -.46), (.612, -.94), 4, .120, .02, 8.6, "2a0b05", "7c2a12", "c96a38", "e79a62", 70, t=.10, el=.8); row((.540, -.20), (.560, -.94), 5, .110, .02, 8.8, "2a0b05", "86300f", "cf7340", "eda06a", 80, t=.10, el=.8); row((.470, -.06), (.494, -.90), 6, .104, .02, 8.6, "2a0b05", "8c3414", "d67c48", "f0a872", 92, t=.10, el=.8)

    def crura(s):
        """腿：橘的，一节一节的鳞，三个趾朝前一个朝后。一根趾三笔：深的垫着，橘的，亮的。"""
        def digit(P, w, z, k):
            P = np.array(spl([tuple(p) for p in P], False, 1.5)); P = P[np.linspace(0, len(P) - 1, 9).astype(int)]; up = np.array([-.35, .95]); s.add(P + [.3, -.5], (w + .9) * s.sc, "5e2a08", z, t=.30); s.add(P, w * s.sc, (np.array([226, 140, 42]) * k), z + 1, c2=np.array([240, 168, 74]) * k, t=.32); s.add(P[1:7] + up * w * .42, w * .36 * s.sc, np.array([255, 216, 142]) * k, z + 2, t=.3, l=1.4)
            for j in range(2, 8): d = P[min(8, j + 1)] - P[j - 1]; d = d / (np.linalg.norm(d) + 1e-6); m = np.array([-d[1], d[0]]); s.add(np.stack([P[j] - m * w * .85, P[j] + m * w * .85]), 1.05, "8a430e", z + 3, a=.7)
        def leg(a, f, z, k=1.0, sh=1.0):
            a, f = np.array(a, float), np.array(f, float); o = np.array([4.6, -3.6])
            for dx, dy, b in ((-15, -3.0, 0), (27, 7.0, 1.0), (34, -1.5, 1.0), (28, -13, 0)): e = f + [dx * k, dy * k]; P = np.array(spl([tuple(f + o), tuple((f + e) / 2 + o + [0, b]), tuple(e + o * 1.1 + [dx * .12, 0])], False, 2)); P = P[np.linspace(0, len(P) - 1, 9).astype(int)]; s.add(P, 3.6 * k * s.sc, "6a1c38", 430, a=.30, t=.55, l=.6); s.add(P[:7], 2.4 * k * s.sc, "50122a", 431, a=.34, t=.5, l=.6)
            for dx, dy, b in ((-15, -3.0, 1.0), (27, 7.0, 4.0), (34, -1.5, 4.0), (28, -13, 2.0)):
                e = f + [dx * k, dy * k]; digit([f + [0, 1], (f + e) / 2 + [0, b], e], 3.2 * k, z + (0 if dy > 0 else 5), sh); c = np.array([dx, dy]) / math.hypot(dx, dy); s.add(np.stack([e - c * 1.2, e + c * 2.5 + [0, .8], e + c * 5 + [0, .2], e + c * 8 + [0, -2.0]]), 2.0 * s.sc * k, "17141a", z + 9, t=.85); s.add(np.stack([e + [0, .9], e + c * 3 + [0, 1.4]]), .5 * s.sc, "8e8a94", z + 10)
            digit([a, (a + f) / 2 + [-1.4, 0], f], 4.3 * k, z + 12, sh)
        leg((27, 50), (33, 8), s.z - 60, .94, .86); leg((-6, 50), (0, 0), s.z + 10); g = np.random.default_rng(8)
        for x, zz, n in ((27, -40, 5), (-6, 16, 7)):
            for i in range(n): k = i / (n - 1) - .5; p = np.array([x + 22 * k, 66 + 3 * g.random()]); s.pluma(np.column_stack([np.stack([p, p + [-1 - 4 * k, -10], p + [-2 - 9 * k, -22 + 9 * abs(k)]]), np.full(3, 10.0)]), 5.8, "fusca", "nigra", z=zz / s.sc, q=lambda T, V: .4 * (1 - T), tip=.4, tone=.06)

    # ── 头 ──
    def caput(s): s.H = lambda P: s.rot(np.asarray(P, float), s.tilt)

    def rostrum(s, hiat=13):
        """嘴，张着一点。hiat 张几度。"""
        z = s.z + 40 * s.sc; j = np.array([97.0, 248.4]); lo = lambda P: s.H(s.rot(np.array(P, float), -hiat, j)); c = lambda P: [tuple(p) for p in spl(P, False, 1.2)[::2]]
        s.add(s.H(c([(98, 249.4), (104, 247.6), (109, 246.0)])), 1.9 * s.sc, "8c4648", z - 6, t=.7); s.add(lo(c([(96, 245.6), (105, 245.0), (112, 245.8), (118, 247.2)])), 2.7 * s.sc, "17161b", z - 4, t=.86); s.add(lo(c([(98, 244.4), (106, 243.8), (112, 244.8)])), .8 * s.sc, "6c6a74", z - 3, t=.5)
        s.add(s.H(c([(96, 252.4), (106, 253.0), (115, 250.6), (120.5, 247.2), (123.2, 243.4)])), 3.6 * s.sc, "131217", z - 2, t=.82); s.add(s.H(c([(98, 254.9), (107, 255.0), (115, 252.2)])), .95 * s.sc, "8d8c97", z - 1, t=.4, l=1.4); s.add(s.H(c([(101, 251.6), (108, 251.4)])), .7 * s.sc, "4c4a54", z - 1); s.add(s.H([(102.6, 253.0), (105, 253.2)]), .8 * s.sc, "050506", z)

    def facies(s):
        """脸上的几道颜色，一道一笔两笔：栗红的顶，黑的过眼纹，白脸，黑的一道须，白喉咙，眼睛。"""
        z = s.z + 40 * s.sc; H = s.H; A = lambda P, r, c, dz=0, **k: s.add(H(np.array(P, float)), r * s.sc, c, z + dz, **k); hs = lambda P: [tuple(p) for p in spl(P, False, 2.0)[::2]]
        A(hs([(99, 248), (92, 240), (87, 231), (84, 220)]), 5.4, "efe7dc", 0, c2="d9cfc4", l=1.3, t=.45); A(hs([(95, 246), (88, 238), (83, 228), (79, 217)]), 4.4, "f8f3ea", 1, l=1.35, t=.45); A(hs([(91, 243), (84, 236), (78, 226)]), 3.4, "ddd3c9", 1, l=1.2, t=.5)      # 白喉咙
        A(hs([(100, 251.6), (90, 250.6), (80, 247.6), (71, 242.5), (65.5, 236)]), 3.3, "f4ede2", 3, c2="ffffff", l=1.4); A(hs([(88, 249.4), (78, 246), (70, 240), (66, 233)]), 2.8, "fffdf6", 4, l=1.45)                                                       # 白脸
        A(hs([(99, 246.8), (90, 245.0), (81, 241.4), (73.5, 235), (68.5, 226)]), 2.0, "100c10", 6, l=1.1); A(hs([(84, 242.6), (76, 237.4), (70.5, 230)]), 1.8, "18131a", 7)                                                                            # 须
        A(hs([(101, 255.4), (91, 257.2), (79, 256.2), (68, 251), (61, 241), (57.5, 229)]), 3.2, "0e0b0f", 5, l=1.1); A(hs([(96, 256.8), (84, 257.8), (72, 254)]), 2.2, "2a2228", 6)                                                                     # 过眼纹
        A(hs([(97, 260.0), (86, 263.4), (74, 262.2), (64, 255.5), (58.5, 245)]), 3.0, "8e3514", 4, c2="b4531f", l=1.25); A(hs([(92, 262.4), (82, 264.4), (71, 262.0), (63.5, 256)]), 2.2, "c96a2e", 8, c2="e08c4a", l=1.4); A(hs([(62, 250), (58, 241), (56, 230)]), 2.3, "8a3212", 6)      # 栗红的顶
        e = np.array([86.6, 255.0]); c = lambda r, n=9: np.stack([e[0] + r * np.cos(np.linspace(0, 6.6, n)), e[1] + r * np.sin(np.linspace(0, 6.6, n))], 1); A(c(1.9), 1.75, "0a0708", 12); A(c(2.7, 12), .75, "8c6a4c", 13, l=1.0); A(c(1.15), 1.2, "3a1a0c", 14); A(c(.4), 1.05, "070405", 15); A([(85.4, 256.4), (86.2, 256.8)], .85, "ffffff", 16, l=1.5)      # 眼睛

    def folium_dorsi(s):
        """背上盖着的那一片叶子。古书里说它怕霜露，夜里飞的时候拿树叶盖在背上。叶柄朝脖子，前半截盖着，后半截让风掀起来。"""
        W = lambda t: np.interp(t, [0, .02, .06, .14, .28, .44, .60, .75, .88, .95, 1], [.0, .22, .50, .80, .99, 1.0, .85, .58, .28, .12, .0]); m, n = 26, 90; t = np.linspace(0, 1, n); q = np.linspace(0, 1, m); Q, T = np.meshgrid(q, t, indexing="ij"); Ts = np.clip(T + .11 * Q * np.sin(np.pi * T) ** .6, 0, 1); zt = float(s.px(s.grid)[..., 2].max()) / s.sc + 54
        C = np.array(spl([(35, 171), (12, 160.5), (-16, 156.5), (-44, 162), (-66, 176), (-82, 196), (-100, 209)], False, .5)); L = alen(C) / alen(C)[-1]; N = nrm(C)[1]; N = N * np.where(N[:, 1:] < 0, 1, -1); mid = lambda T: np.stack([np.interp(T, L, C[:, k]) for k in (0, 1)], -1); nn = lambda T: np.stack([np.interp(T, L, N[:, k]) for k in (0, 1)], -1); fold = ndi.gaussian_filter(np.random.default_rng(3).standard_normal((m, n)), (7, 9)); fold /= fold.std(); wob = (1.2 * np.sin(Ts * 23 + 1) + .7 * np.sin(Ts * 47)) * Q ** 3; w = W(Ts); M = mid(Ts.ravel()).reshape(m, n, 2); K = nn(Ts.ravel()).reshape(m, n, 2); out = []; up = np.clip((T - .52) / .40, 0, 1)
        for sg, wd, tn in ((1, 29.0 - 5 * up, .0), (-1, 13.0 + 10 * up, -.07)):
            P = np.zeros((m, n, 3)); P[..., :2] = M + K * (sg * (w * wd * Q * (1 - .10 * Q) + wob))[..., None]; P[..., 2] = zt + (6 * np.sin(np.pi * Q * .8) if sg > 0 else -9 * Q * (1 - up) + 5 * np.sin(np.pi * Q) * up) + 2.4 * np.sin(Ts * 21 + 1) * Q ** 2; gold = np.clip(.50 * np.exp(-(Q / .22) ** 2) + .8 * np.clip(.24 - T, 0, 1) * 2.4 + .22 * fold, 0, 1)
            tone = tn - .15 + .06 * fold + .05 * up - .10 * np.exp(-(Q / .05) ** 2) - (.14 * Q ** 2 * (1 - up) if sg > 0 else 0); e = 71; s.F.patch(s.px(P[:, :e]), "rubens", "aurea", q=gold[:, :e], tone=tone[:, :e], grain=(2, 30), ga=.05, rim=((1.0, .74, .62), .55, 2.4)); out.append(P)
        z = zt * s.sc + s.z + 18; c = mid(t); I = np.linspace(1, n - 3, 16).astype(int); s.add(c[I], 1.25 * s.sc, "8a2a18", z + 5, t=.6); s.add(c[I] + [0, .5], .85 * s.sc, "ffdca4", z + 6, c2="f6b98a", t=.6, l=1.4); s.add(np.stack([c[1], c[1] + [7, 5.0], c[1] + [13, 12.5]]), 1.6 * s.sc, "8c3c20", z + 5, l=1.3); s.add(np.stack([c[1] + [1, 1.1], c[1] + [7, 6.1], c[1] + [12, 12.0]]), .6 * s.sc, "f0b684", z + 6)
        J = np.arange(62, n, 3); J[-1] = n - 1                                # 叶尖：顺着叶脉几笔，收到一个点上
        for P, cs, sh in ((out[1], ("a8232f", "cf4242", "e56a56", "f29a7c"), .86), (out[0], ("9c1e2c", "c83a3e", "e05a50", "ee8068"), 1.0)):
            for q_, r, cc in ((17, 4.6, cs[0]), (20, 2.6, cs[1]), (12, 2.9, cs[2]), (6, 2.5, cs[3])): s.add(P[q_, J, :2], r * s.sc * sh, cc, z + 3 + (0 if q_ == 17 else .4), t=.93)
            s.add(P[24, J[2:], :2], .7 * s.sc, "ffc2a4", z + 4, t=.7, a=.9)
        s.add(c[np.arange(70, n, 3)], .75 * s.sc, "ffdca4", z + 6, t=.7, l=1.4)
        for i in range(7):
            j = int(10 + i * 9.6)
            for P, r in zip(out, (.46, .42)): s.add(P[1:24:5, j, :2] + [0, -.7], r * s.sc, "8a2220", z + 5.5, t=.6, a=.55); s.add(P[1:24:5, j, :2], r * 1.05 * s.sc, "ffd0a0", z + 6, t=.6, a=.95, l=1.3)
        g = np.random.default_rng(9)
        for _ in range(8): i, j = int(g.integers(7, 22)), int(g.integers(12, n - 22)); p = out[0][i, j, :2]; s.add(np.stack([p - [.7, 0], p + [.7, .3]]), g.uniform(.5, 1.0) * s.sc, "6e1812", z + 5, a=.7)

    # ── 珠子和横纹 ──
    def stillae(s):
        """胸口、脖子、两胁一颗一颗的珠子，腰上的细横纹。盖在翅膀底下的不点。"""
        F, g = s.F, s.g; I = F.I.reshape(F.h, F.w); k = F.k; K1 = lambda p: I[int(np.clip((p[1] - F.box[1]) * k, 0, F.h - 1)), int(np.clip((p[0] - F.box[0]) * k, 0, F.w - 1))]
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff((s.T + s.B) / 2, axis=0), axis=1))]; U = np.linspace(0, 1, len(L)); d = L[np.searchsorted(U, .115)]; r_i = 0
        while d < L[np.searchsorted(U, .93)]:
            u = float(np.interp(d, L, U)); W = np.linalg.norm(np.interp(u, U, s.B[:, 0]) - np.interp(u, U, s.T[:, 0])) ; W = float(np.hypot(np.interp(u, U, s.B[:, 0]) - np.interp(u, U, s.T[:, 0]), np.interp(u, U, s.B[:, 1]) - np.interp(u, U, s.T[:, 1])))
            f = float(np.interp(u, [.11, .20, .30, .42, .55, .75, .95], [1.45, 1.6, 2.15, 2.8, 3.5, 3.9, 3.2])); gap = f * 2.95 + .5; arc = math.pi / 2 * W * .96; n = max(3, int(arc / gap)); th = (np.arange(n + 1) + .5 * (r_i % 2)) / n * math.pi - math.pi / 2
            for t in th:
                v = math.sin(t) + g.uniform(-.012, .012)
                if abs(v) > .985: continue
                uu = u + g.uniform(-.0035, .0035)
                if uu > .60 and v < -.10: continue                       # 腰上是横纹，不是珠子
                if uu < .20 and v > .35: continue                        # 喉咙是白的
                p = s.at(uu, v)[0]; q = s.px(p)
                if K1(q) != s.me: continue
                a = s.at(min(1, uu + .012), v)[0] - s.at(max(0, uu - .012), v)[0]; a = a[:2] / (np.linalg.norm(a[:2]) + 1e-6); li = float(s.light(uu, v)[0]); fs = max(.42, math.cos(t)); r = f * fs ** .5 * g.uniform(.86, 1.14); ln = r * (1.05 if uu > .3 else 1.5) * g.uniform(.7, 1.2)
                bf = float(np.clip((uu - .40) / .18, 0, 1) * np.clip((v + .05) / .5, 0, 1)); c = hex_("fbf6ec") * (1 - bf) + hex_("f6d08a") * bf; c = c * (.60 + .46 * li) + np.array([10, 2, 8]) * (1 - li); c = c + g.normal(0, 6, 3); s.add(np.stack([p[:2] - a * ln * .55, p[:2] + a * ln * .55]), r * s.sc, c, max(q[2] + 3, s.z0) + li, l=1.35)
                if r > 2.3 and li > .30: s.add(np.stack([p[:2] + [-r * .52, r * .30], p[:2] + [-r * .05, r * .46]]), r * .30 * s.sc, (255, 253, 246), max(q[2] + 3, s.z0) + 2, l=1.5, a=round(.45 + .5 * li, 2))
            d += gap * .80; r_i += 1
        # 腰上的横纹
        for u in np.arange(.660, .992, .0128):
            v = np.linspace(-.97, .10, 26); w = .0040 * np.sin(v * 11 + u * 60) + .0016 * np.sin(v * 31 + u * 41); P = s.at(u + w, v); q = s.px(P); ok = np.array([K1(x) == s.me for x in q]); lab, c_ = ndi.label(ok)
            for l in range(1, c_ + 1):
                J = np.nonzero(lab == l)[0]
                if len(J) < 5: continue
                li = float(s.light(np.full(len(J), u), v[J]).mean()); c = hex_("f2ebdf") * (.46 + .60 * li); s.add(P[J][::2, :2] if len(J) > 6 else P[J][:, :2], g.uniform(1.25, 1.6), c, max(q[J][:, 2].mean() + 4, s.z0), l=1.2)
        s.rostrum(); s.facies(); return s.S

    def totum(s): s.corpus(); s.cauda(); s.crissum(); s.ala(); s.crura(); s.caput(); s.folium_dorsi()


def visus(F, bg=(251, 241, 234)):
    """只看形：不化成笔，几秒。"""
    c, a = F.paint(split=False); im = np.array(bg, np.float32)[None, None] / 255 * (1 - a[..., None]) + c * a[..., None]; return Image.fromarray((np.clip(im, 0, 1) * 255).astype(np.uint8))
