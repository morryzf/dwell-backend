"""鸟的羽毛：一根怎么画、一排怎么铺。身子自己摆，羽毛照身子上的两条线长：根在一条，梢在一条。

    class Pica(Ales):
        def mole(s): m = Massa(s.F, "pica", s.to); m.add(...); m.close(...); s.m = m; return s      # 身子那一团
    s.penna(根, 梢, 半宽, 层)                       # 一根
    s.ordo(根线, 梢线, 几根, 半宽, 层)               # 一排
整只怎么搭，看 examples/magpie_bridge.py。"""
from massa import *

materia("rostrum", "050507 0b0b10 15161c 25272f 41454f 7c8290 dfe3ea", ink="08080a", gloss=.34, lift=.0, soft=.5)


class Ales:
    def __init__(s, F, o, sc=1.0, flip=1, z=300, seed=9):
        """o：自己坐标的原点落在画布哪儿；sc 放大几倍；flip=-1 朝左。"""
        s.F, s.o, s.sc, s.fl, s.z, s.g, s.M = F, np.asarray(o, float), sc, flip, z, np.random.default_rng(seed), Manus(5)
        s.to = lambda p: s.o + np.asarray(p, float) * s.sc * [s.fl, 1]

    def lux(s, p):
        """那一点朝光几分 (照身子那一团算好的)。"""
        q = ((s.to(p) - s.F.box[:2]) * s.F.k).astype(int); x, y = np.clip(q[..., 0], 0, s.F.w - 1), np.clip(q[..., 1], 0, s.F.h - 1); return np.clip(s.F.xf[y, x], 0, 1)

    def add(s, P, r, c, z, **k): s.M(s.to(P), r * s.sc, c, s.z + z, **k)

    def penna(s, a, b, w, z, dk="040407", md="101119", lt="333a5a", ed="636d92", li=None, bend=.0, t=.10, n=9, el=1.0, sh=1.0):
        """一根羽毛：从 a 到 b，半宽 w。深的垫着，羽色，迎光那边一道亮，梢上描一道弧。"""
        a, b = np.array(a, float), np.array(b, float); d = b - a; L = np.linalg.norm(d); e = d / L; m_ = np.array([-e[1], e[0]]); u = np.linspace(0, 1, n); C = a + e * (u * L)[:, None] + m_ * (bend * L * np.sin(np.pi * u))[:, None]; T, N = nrm(C); up = 1 if (N[n // 2] * [s.fl, 1]) @ np.array([-.52, -.80]) > 0 else -1; N = N * up; li = float(np.clip(s.lux(C[n // 2]) if li is None else li, 0, 1)); g = s.g; j = g.normal(0, 3, 3) + g.normal(0, 3); k = .62 + .95 * li; h = lambda c: hex_(c) * k * sh + j
        s.add(C - N * w * .12, w * 1.12, hex_(dk), z, t=t, g=.06); s.add(C, w * .90, h(md), z + .3, c2=h(lt) * .4 + h(md) * .6, t=t, g=.10); s.add(C[1:n - 1] + N[1:n - 1] * w * .34, w * .46, h(lt), z + .5, c2=h(md), t=.45, g=.35, d=.06, l=1.1, a=.85)
        if ed: th = np.linspace(-1.5, 1.2, 11); O = C[-1] - T[-1] * w * .30; E = np.vstack([C[n // 2:n - 1] + N[n // 2:n - 1] * w * .96, O + T[-1] * (np.cos(th[::-1]) * w * 1.0)[:, None] + N[-1] * (-np.sin(th[::-1]) * w * .95 * -1)[:, None]]); s.add(E, .85 * el, h(ed), z + .7, l=1.2, a=.9)
        s.add(C[1:n - 1], .7, h(ed) * .8, z + .75, a=.55); return C, N, T

    def ordo(s, R, T, n, w, z, dz=1.2, bend=0.0, jit=2.0, **k):
        """一排：根在 R 这条线上，梢在 T 这条线上。"""
        g = s.g; R, T = [np.array(spl([tuple(p) for p in q], False, 4)) if len(q) > 2 else np.array(q, float) for q in (R, T)]; ip = lambda q, f: np.array([np.interp(f, np.linspace(0, 1, len(q)), q[:, c]) for c in (0, 1)])
        for i in range(n): f = i / max(1, n - 1); s.penna(ip(R, f) + g.normal(0, jit, 2), ip(T, f) + g.normal(0, jit, 2), (w if np.isscalar(w) else w[0] + (w[1] - w[0]) * f) * g.uniform(.94, 1.06), z + dz * i, bend=bend, **k)

    def intus(s, p):
        """这一点在不在身子上。"""
        q = ((s.to(p) - s.F.box[:2]) * s.F.k).astype(int); return s.F.I.reshape(s.F.h, s.F.w)[np.clip(q[1], 0, s.F.h - 1), np.clip(q[0], 0, s.F.w - 1)] == s.m.me
