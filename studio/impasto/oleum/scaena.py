"""一整幅的景怎么搭：一块画布，往上头一样一样铺；铺完自己找笔的走向，分几层落笔，最后沿着轮廓收边。

    s = Tela("f6e3d6")                                   # 整幅；Tela(None) 是透明底，画一样东西
    s.lay(poly([...]), "8a4a3c")                          # 一块平的
    s.lay(m, tum(m, "3a1c14 8a4a2c e0a878 fff0d8"))       # 鼓起来，照左上的光
    s.torno(cx, [(y, r), ...], ramp, tex=)                # 车出来的：瓶子、杯子、塔、灯
    s.tub(点, 半宽, ramp, fn=)                             # 一根弯的：枝子、绳子、手臂
    s.quad([四角], fn)                                     # 透视里的一块平面：墙、地、桌、书页；回来的函数把 (u, v) 换成画布上的点
    s.disc(cx, cy, rx, ry, fn)                            # 圆盘：表面、唱片、盘子、月亮
    s.umbra(m, dx, dy, 虚, 几分) / s.glow(x, y, r, 色, 几分) / s.specula(水面 y)      # 影子、光、倒影
    M = s.M; M(点, 半宽, 色, 层)                            # 最后压上去的笔；水上平平的一道自己两头收尖
    caelum stellae luna frondes gramen flos vapor halo      # 天、星、月、叶子、草、小花、热气、光晕
    persona equus piscis polypus pilus                      # 小人、马、鱼、章鱼、毛
    vultus laurea                                           # 一个侧面的头 (五种发式、胡子)，一顶桂冠
    squama squamae squamae_tub plumae remex                 # 一片压一片的鳞、羽毛，一根长飞羽
    manus planta                                            # 一只手 (指头弯、张)，一只绷着的脚
    abies                                                   # 雪压着的冷杉
    pinea facies                                            # 一片松针；一张正脸，低着头闭着眼
    orbis                                                   # 一颗真的地球，哪儿朝着我们都行
    rosa volutum listellum crista angulus folium_auri pes   # 玫瑰、卷草、镀金线脚、椅背顶上那一朵、框角、金叶、弯腿
    littera scriptum libri                                  # 刻的字母、一笔一笔写的中文、一架子书
    s.finis("前缀", K)
"""
from tabula import *
from scipy.spatial import cKDTree
from solvo import solvo

LUX = np.array([-.52, -.62, .59]); LUX = LUX / np.linalg.norm(LUX); PADX = 300; gau = ndi.gaussian_filter


class Ma:
    """一小块遮罩：左上角 (x, y)，一张 0–1 的图。| 并，& 交，- 减。"""
    __slots__ = ("x", "y", "a")

    def __init__(s, x, y, a): s.x, s.y, s.a = int(x), int(y), np.asarray(a, np.float32)
    box = property(lambda s: (s.x, s.y, s.x + s.a.shape[1], s.y + s.a.shape[0]))

    def on(s, b):
        o = np.zeros((b[3] - b[1], b[2] - b[0]), np.float32); x0, y0, x1, y1 = s.box; a, c, d, e = max(x0, b[0]), max(y0, b[1]), min(x1, b[2]), min(y1, b[3])
        if d > a and e > c: o[c - b[1]:e - b[1], a - b[0]:d - b[0]] = s.a[c - y0:e - y0, a - x0:d - x0]
        return o

    def _j(s, o): a, b = s.box, o.box; return min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])
    def __or__(s, o): b = s._j(o); return Ma(b[0], b[1], np.maximum(s.on(b), o.on(b)))
    def __and__(s, o): return Ma(s.x, s.y, np.minimum(s.a, o.on(s.box)))
    def __sub__(s, o): return Ma(s.x, s.y, s.a * (1 - o.on(s.box)))
    def blur(s, r): p = int(r * 3) + 2; return Ma(s.x - p, s.y - p, gau(np.pad(s.a, p), r))
    def grow(s, r): p = int(abs(r)) + 3; a = np.pad(s.a, p); d = ndi.distance_transform_edt(a < .5) if r > 0 else ndi.distance_transform_edt(a > .5); return Ma(s.x - p, s.y - p, np.clip(r - d + 1, 0, 1) if r > 0 else np.clip(d + r, 0, 1))
    def shift(s, dx, dy): return Ma(s.x + int(dx), s.y + int(dy), s.a)
    def full(s): return s.on((0, 0, W, H))
    def xy(s): h, w = s.a.shape; return np.meshgrid(np.arange(s.x, s.x + w, dtype=np.float32), np.arange(s.y, s.y + h, dtype=np.float32))
    c = property(lambda s: ((s.box[0] + s.box[2]) / 2, (s.box[1] + s.box[3]) / 2))


def _win(P, m=2): P = np.asarray(P, float); x0, y0 = np.floor(P.min(0)).astype(int) - m; x1, y1 = np.ceil(P.max(0)).astype(int) + m + 1; return max(x0, -PADX), max(y0, -PADX), min(x1, W + PADX), min(y1, H + PADX)


def poly(P, smooth=False, k=None):
    """一圈点围起来的一块。"""
    P = np.asarray(P, float); P = np.array(spl([tuple(p) for p in P], True, 3)) if smooth else P; x0, y0, x1, y1 = _win(P); w, h = x1 - x0, y1 - y0
    if w <= 0 or h <= 0: return Ma(0, 0, np.zeros((1, 1)))
    k = k or (2 if w * h > 1.2e6 else 4 if w * h < 4e4 else 3); im = Image.new("L", (w * k, h * k)); ImageDraw.Draw(im).polygon([((x - x0) * k, (y - y0) * k) for x, y in P], fill=255); return Ma(x0, y0, np.asarray(im.resize((w, h), Image.BOX), np.float32) / 255)


def polys(L, smooth=False):
    """好几块并在一起。"""
    L = [np.array(spl([tuple(p) for p in P], True, 3)) if smooth else np.asarray(P, float) for P in L]; x0, y0, x1, y1 = _win(np.vstack(L)); w, h = x1 - x0, y1 - y0; k = 2 if w * h > 1.2e6 else 3
    if w <= 0 or h <= 0: return Ma(0, 0, np.zeros((1, 1)))
    im = Image.new("L", (w * k, h * k)); d = ImageDraw.Draw(im); [d.polygon([((x - x0) * k, (y - y0) * k) for x, y in P], fill=255) for P in L]; return Ma(x0, y0, np.asarray(im.resize((w, h), Image.BOX), np.float32) / 255)


def ell(cx, cy, rx, ry=None, rot=0.0, n=96):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False); ry = rx if ry is None else ry; c, s = math.cos(rot), math.sin(rot); x, y = rx * np.cos(t), ry * np.sin(t); return poly(np.stack([cx + x * c - y * s, cy + x * s + y * c], 1))


rect = lambda x0, y0, x1, y1: poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
rrect = lambda x0, y0, x1, y1, r: poly(np.vstack([np.stack([cx + r * np.cos(np.linspace(a, a + np.pi / 2, 9)), cy + r * np.sin(np.linspace(a, a + np.pi / 2, 9))], 1) for cx, cy, a in ((x1 - r, y1 - r, 0), (x0 + r, y1 - r, np.pi / 2), (x0 + r, y0 + r, np.pi), (x1 - r, y0 + r, 1.5 * np.pi))]))
arc = lambda cx, cy, rx, ry, a0, a1, n=24: np.stack([cx + rx * np.cos(np.radians(np.linspace(a0, a1, n))), cy + ry * np.sin(np.radians(np.linspace(a0, a1, n)))], 1)
curva = lambda P, d=3: np.array(spl([tuple(p) for p in P], False, d))


def stria(P, r, smooth=True, caps=True):
    """一道有宽窄的线。r 一个数或顺着走的几个数。"""
    P = curva(P, 3) if smooth and len(P) > 2 else np.asarray(P, float); n = len(P); R = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(r)), r) if np.ndim(r) else np.full(n, float(r)); m = R.max() + 1; x0, y0, x1, y1 = _win(np.vstack([P - m, P + m])); w, h = x1 - x0, y1 - y0
    if w <= 0 or h <= 0: return Ma(0, 0, np.zeros((1, 1)))
    k = 2 if w * h > 1.2e6 else 4; im = Image.new("L", (w * k, h * k)); d = ImageDraw.Draw(im); T, N = nrm(P); A, B = (P + N * R[:, None] - (x0, y0)) * k, (P - N * R[:, None] - (x0, y0)) * k; C = (P - (x0, y0)) * k
    for i in range(n - 1): d.polygon([tuple(A[i]), tuple(A[i + 1]), tuple(B[i + 1]), tuple(B[i])], fill=255)
    for i in range(0 if caps else 1, n if caps else n - 1): q = R[i] * k; d.ellipse([C[i, 0] - q, C[i, 1] - q, C[i, 0] + q, C[i, 1] + q], fill=255)
    return Ma(x0, y0, np.asarray(im.resize((w, h), Image.BOX), np.float32) / 255)


def tum(m, ramp, flat=1.0, L=LUX, amb=.08, key=.90, back=.10, R=None, soft=1.6, bump=0.0, bs=(16, 16), sd=3):
    """把剪影鼓起来打光。flat 鼓几分；R 给了就只有边上那一圈是弯的，中间平；bump 面上高低不平几分。"""
    a = np.pad(m.a, 3) > .5
    if not a.any(): return np.zeros((*m.a.shape, 3), np.float32)
    if R: d = ndi.distance_transform_edt(a); t = np.clip(d / R, 0, 1); h = np.sqrt(1 - (1 - t) ** 2) * R
    else: h = tumor(a, max(2, int(math.sqrt(a.sum()) / 70)))
    h = gau(h, soft) * flat
    if bump: g = np.random.default_rng(sd); n = gau(g.standard_normal(h.shape).astype(np.float32), (bs[1], bs[0])); h = h + n / (n.std() + 1e-9) * bump
    gy, gx = np.gradient(h); n = np.stack([-gx, -gy, np.ones_like(gx)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True); x = amb + key * np.clip(n @ np.asarray(L), 0, 1) + back * np.clip(n @ np.array([.6, .6, .2]), 0, 1); return grada(ramp, np.clip(x, 0, 1))[3:-3, 3:-3]


lin = lambda p0, p1, stops: (lambda X, Y: grada(stops, np.clip(((X - p0[0]) * (p1[0] - p0[0]) + (Y - p0[1]) * (p1[1] - p0[1])) / ((p1[0] - p0[0]) ** 2 + (p1[1] - p0[1]) ** 2), 0, 1)))
rad = lambda c, r, stops, q=1.0: (lambda X, Y: grada(stops, np.clip(np.hypot(X - c[0], (Y - c[1]) / q) / r, 0, 1)))
_NT = {k: (lambda z: z / z.std())(gau(np.random.default_rng(k).standard_normal((1024, 1024)).astype(np.float32), k, mode="wrap")) for k in (2, 5, 12, 30)}
noi = lambda X, Y, k=5, sx=1.0, sy=1.0, o=0: _NT[k][(np.asarray(Y) / sy + 37 * o).astype(int) % 1024, (np.asarray(X) / sx + 91 * o).astype(int) % 1024]            # 一张能接上的噪：k 一团多大，sx sy 拉长


def homo(P):
    """单位方块到四角 P (左上、右上、右下、左下) 的投影，回来的是反着算的那个：画布 → (u, v)。"""
    A = []; [A.extend([[u, v, 1, 0, 0, 0, -u * x, -v * x], [0, 0, 0, u, v, 1, -u * y, -v * y]]) for (u, v), (x, y) in zip(((0, 0), (1, 0), (1, 1), (0, 1)), P)]; h = np.linalg.solve(np.array(A, float), np.array(P, float).ravel()); M_ = np.append(h, 1).reshape(3, 3); I = np.linalg.inv(M_)
    def inv(X, Y): d = I[2, 0] * X + I[2, 1] * Y + I[2, 2]; return (I[0, 0] * X + I[0, 1] * Y + I[0, 2]) / d, (I[1, 0] * X + I[1, 1] * Y + I[1, 2]) / d
    def fwd(u, v): u, v = np.asarray(u, float), np.asarray(v, float); d = M_[2, 0] * u + M_[2, 1] * v + M_[2, 2]; return np.stack([(M_[0, 0] * u + M_[0, 1] * v + M_[0, 2]) / d, (M_[1, 0] * u + M_[1, 1] * v + M_[1, 2]) / d], -1)
    return inv, fwd


class Penna(Manus):
    """另外落的笔，记得自己是什么时候落的：后来铺上去的东西会把它盖住。top=True 的不管。"""
    def __init__(s, seed, te): super().__init__(seed); s.te = te

    def __call__(s, P, r, c, z, c2=None, neat=True, top=False, **k):
        q = np.asarray(P, float); n = 10 ** 9 if top else s.te.n
        if len(q) in (2, 3) and k.get("t", 0) >= .45 and r <= 6.5 and abs(q[0, 1] - q[-1, 1]) <= 3.2 and abs(q[-1, 0] - q[0, 0]) >= 14:            # 水上的一道反光：从当中往两头收尖
            m = q[1] if len(q) == 3 else (q[0] + q[1]) / 2
            for e in (q[0], q[-1]): super().__call__([m, m + (e - m) * .34, m + (e - m) * .68, e], r * 1.12, c, z, c2, neat, **{**k, "t": .96}); s.S[-1]["n"] = n
            return
        super().__call__(P, r, c, z, c2, neat, **k); s.S[-1]["n"] = n

    def visa(s):
        """剪掉让后来的东西盖住的那几段。"""
        I = s.te.ID; out = []
        for q in s.S:
            n = q.pop("n", 10 ** 9)
            if n >= s.te.n: out.append(q); continue
            P = np.asarray(q["p"], float); L = alen(P) if len(P) > 1 else np.array([0.0]); m = max(2, min(480, int(L[-1] / 4) + 2)); f = np.linspace(0, L[-1], m); X = np.stack([np.interp(f, L, P[:, c]) for c in (0, 1)], 1) if L[-1] > 0 else np.repeat(P[:1], m, 0); x, y = X[:, 0].astype(int), X[:, 1].astype(int); ok = (x < 0) | (y < 0) | (x >= W) | (y >= H) | (I[np.clip(y, 0, H - 1), np.clip(x, 0, W - 1)] <= n)
            if ok.all(): out.append(q); continue
            J = np.nonzero(ok)[0]
            if not len(J): continue
            for R in np.split(J, np.nonzero(np.diff(J) > 1)[0] + 1):
                if len(R) >= 2: out.append({**q, "p": X[R][np.unique(np.linspace(0, len(R) - 1, min(max(9, len(R) // 2 + 1), len(R))).astype(int))].round(1).tolist()})
        return out


class Tela:
    def __init__(s, bg="f6e6da", seed=1): s.T = np.broadcast_to(rgb(bg or "f6e6da"), (H, W, 3)).copy(); s.TH = np.zeros((H, W), np.float32); s.WT = np.zeros((H, W), bool); s.DT = np.zeros((H, W), np.float32); s.ID = np.zeros((H, W), np.int32); s.n = 0; s.A = None if bg else np.zeros((H, W), np.float32); s.g = np.random.default_rng(seed); s.M = Penna(seed, s)

    def lay(s, m, c, th=None, dt=None, tex=0.0, tk=5, tx=(1, 1), rim=0.0, rw=8.0, rc=None, a=1.0, nid=True):
        """铺一块。c 颜色、(X, Y) → 颜色、或跟遮罩一样大的一张；th 笔往哪边走；dt 多细 (0–1)；tex 掺几分噪；rim 边上暗几分、rw 多宽；a 透。"""
        x0, y0, x1, y1 = m.box; a0, b0, a1, b1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
        if a1 <= a0 or b1 <= b0: return m
        q = (slice(b0 - y0, b1 - y0), slice(a0 - x0, a1 - x0)); w = (slice(b0, b1), slice(a0, a1)); al = m.a[q] * a; X, Y = XX[w], YY[w]; C = rgb(c) if isinstance(c, str) else c(X, Y) if callable(c) else np.asarray(c, np.float32); C = C[q] if C.ndim == 3 and C.shape[:2] == m.a.shape else C; C = np.broadcast_to(C, (*al.shape, 3))
        if tex: C = C * (1 + tex * noi(X, Y, tk, *tx, o=s.n))[..., None]
        if rim: d = ndi.distance_transform_edt(m.a > .5)[q]; k = (np.exp(-d / rw) * rim)[..., None]; C = C * (1 - k) + (rgb(rc) if rc else C * .25) * k
        s.T[w] = s.T[w] * (1 - al[..., None]) + C * al[..., None]; b = al > .5
        if nid: s.n += 1; s.ID[w] = np.where(b, s.n, s.ID[w])
        if th is not None: t = th(X, Y) if callable(th) else th; t = t[q] if np.ndim(t) == 2 and t.shape == m.a.shape else t; s.TH[w] = np.where(b, t, s.TH[w]); s.WT[w] |= b
        elif nid: s.WT[w] &= ~b
        if dt is not None: s.DT[w] = np.where(al > .3, dt, s.DT[w])
        if s.A is not None: s.A[w] = np.maximum(s.A[w], al)
        return m

    def fond(s, c, th=None, dt=0.0): return s.lay(Ma(0, 0, np.ones((H, W))), c, th, dt)

    def umbra(s, m, dx=10, dy=12, blur=8, k=.4, c="3a2236", on=None):
        """落在底下的影子。"""
        q = m.shift(dx, dy).blur(blur) if blur else m.shift(dx, dy); q = q & on if on else q; f = q.full()[..., None] * k; s.T = s.T * (1 - f) + (s.T * .30 + rgb(c) * .35) * f; return s

    def glow(s, x, y, r, c, k=.6, q=1.0, p=2.0): f = (k * np.exp(-(np.hypot(XX - x, (YY - y) / q) / r) ** p))[..., None]; s.T = s.T + (255 - s.T) * f * (rgb(c) / 255.0); s.DT = np.maximum(s.DT, np.clip(f[..., 0] * .8, 0, .40) * (f[..., 0] > .03)); return s

    def velo(s, m, c, k=.4): f = (m.full() * k)[..., None]; s.T = s.T * (1 - f) + (rgb(c) if isinstance(c, str) else c) * f; return s

    def mult(s, m, c, k=1.0): f = (m.full() * k)[..., None]; s.T = s.T * (1 - f + f * rgb(c) / 255.0); return s

    def torno(s, cx, prof, ramp, tilt=0.0, tex=None, L=LUX, amb=.10, key=.72, spec=.0, dt=.6, a=1.0, smooth=1.2, back=.14, rim=0.0):
        """车出来的一样东西：prof 从上到下 (y, 半径)。tex(角度, y, 颜色, 明暗) 往上画花样。"""
        P = np.array(prof, float); y0, y1 = P[0, 0], P[-1, 0]; yy = np.arange(y0, y1 + .5, .5); rr = np.maximum(gau(np.interp(yy, P[:, 0], P[:, 1]), smooth * 2, mode="nearest"), .01); dr = np.gradient(rr, .5); m = float(P[:, 1].max()); wx = (int(cx - m) - 3, int(y0) - 2, int(cx + m) + 4, int(y1 + tilt * rr[-1]) + 4); X, Y = np.meshgrid(np.arange(wx[0], wx[2], dtype=np.float32), np.arange(wx[1], wx[3], dtype=np.float32)); r = np.interp(Y, yy, rr); yc = Y
        for _ in range(3 if tilt else 1): u = np.clip((X - cx) / r, -1, 1); yc = Y - tilt * r * np.sqrt(1 - u * u); r = np.interp(yc, yy, rr)
        d = r - np.abs(X - cx); u = np.clip((X - cx) / r, -1, 1); co = np.sqrt(1 - u * u); al = np.clip(d + .5, 0, 1) * np.clip(yc - y0 + 1, 0, 1) * np.clip(y1 - yc + 1, 0, 1); sl = np.interp(yc, yy, dr); n = np.stack([u, -sl, co], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True); hv = np.asarray(L) + [0, 0, 1]; hv = hv / np.linalg.norm(hv); x = amb + key * np.clip(n @ np.asarray(L), 0, 1) + back * np.clip(n @ np.array([.75, .3, .2]), 0, 1) + spec * np.clip(n @ hv, 0, 1) ** 46; C = grada(ramp, np.clip(x, 0, 1)); C = tex(np.arcsin(u), yc, C, x) if tex else C; m_ = Ma(wx[0], wx[1], al); s.lay(m_, C, th=np.zeros_like(X) if tilt == 0 else np.arctan(-tilt * u / np.maximum(co, .25)), dt=dt, a=a, rim=rim); return m_

    def disc(s, cx, cy, rx, ry, fn, rot=0.0, dt=.6, a=1.0, th=None):
        """圆盘：fn(半径 0–1, 角度) → 颜色。"""
        x0, y0, x1, y1 = int(cx - rx) - 2, int(cy - ry) - 2, int(cx + rx) + 3, int(cy + ry) + 3; X, Y = np.meshgrid(np.arange(x0, x1, dtype=np.float32), np.arange(y0, y1, dtype=np.float32)); u, v = (X - cx) / rx, (Y - cy) / ry; r = np.hypot(u, v); m = Ma(x0, y0, np.clip((1 - r) * min(rx, ry) + .5, 0, 1)); t = np.arctan2(v, u) - rot; s.lay(m, fn(np.minimum(r, 1), t), th=np.arctan2(u * ry, -v * rx) if th is None else th, dt=dt, a=a); return m

    def quad(s, P, fn, th=None, dt=.3, a=1.0, clip=None, tex=0.0):
        """透视里的一块平面：四角左上、右上、右下、左下；fn(u, v) → 颜色。回来的 fwd(u, v) 是画布上的点。"""
        inv, fwd = homo(P); m = poly(P); m = m & clip if clip else m; X, Y = m.xy(); u, v = inv(X, Y); t = (lambda e0, e1: math.atan2(e1[1] - e0[1], e1[0] - e0[0]))(fwd(.4, .5), fwd(.6, .5)) if th is None else (lambda d_: np.arctan2(d_[..., 1], d_[..., 0]).astype(np.float32))(fwd(np.clip(u, 0, 1), np.clip(v, 0, 1) + .01) - fwd(np.clip(u, 0, 1), np.clip(v, 0, 1))) if isinstance(th, float) and 1.0 < abs(th) < 1.68 else th; s.lay(m, fn(np.clip(u, 0, 1), np.clip(v, 0, 1)) if callable(fn) else fn, th=t, dt=dt, a=a, tex=tex); return fwd

    def tub(s, P, r, ramp, fn=None, smooth=True, dt=.5, a=1.0, amb=.10, key=.88, L=LUX, flat=1.0, tex=0.0, rim=0.0):
        """一根弯的圆东西。fn(顺着走多远, 横着 -1–1, 颜色, 明暗) 往上画花样。"""
        Q = curva(P, 2) if smooth and len(P) > 2 else resample(P, 2.0); n = len(Q); R = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(r)), r) if np.ndim(r) else np.full(n, float(r)); m = stria(Q, R, smooth=False); J = np.nonzero(m.a > 0)
        if not len(J[0]): return m
        X = np.stack([J[1] + m.x, J[0] + m.y], 1).astype(float); T, N = nrm(Q); i = cKDTree(Q).query(X)[1]; w = ((X - Q[i]) * N[i]).sum(1) / R[i]; w = np.clip(w, -1, 1) * flat; l = alen(Q)[i]; nn = np.concatenate([N[i] * w[:, None], np.sqrt(1 - np.clip(w, -1, 1) ** 2)[:, None]], 1); x = np.clip(amb + key * np.clip(nn @ np.asarray(L), 0, 1) + .10 * np.clip(nn @ np.array([.6, .6, .2]), 0, 1), 0, 1); c = grada(ramp, x); c = fn(l, w, c, x) if fn else c; C = np.zeros((*m.a.shape, 3), np.float32); C[J] = c; t = np.zeros(m.a.shape, np.float32); t[J] = np.arctan2(T[i, 1], T[i, 0]); s.lay(m, C, th=t, dt=dt, a=a, tex=tex, rim=rim); return m

    def specula(s, hy, y1=H, ramp="cfd8dc 6f98ac 3a6a86", tint=.42, comp=.95, amp=7.0, seed=5, wave=.05, m=None, dt=.12):
        """水面：把上头翻下来，揉一揉，罩一层水的颜色。"""
        hy = int(hy); n = int(y1) - hy; t = np.linspace(0, 1, n)[:, None]; yy = np.arange(n)[:, None] + 0.0; n1, n2 = strepitus(60, 4, seed)[:n], strepitus(170, 9, seed + 1)[:n]; dx = amp * (.4 + 2.2 * t) * (n1 + .6 * n2); sy = np.clip(hy - 1 - yy / comp - 2.5 * (.3 + 2 * t) * n2, 0, H - 1); sx = np.clip(XX[:n] + dx, 0, W - 1); R_ = np.stack([ndi.map_coordinates(s.T[..., k], [np.broadcast_to(sy, sx.shape), sx], order=1, mode="nearest") for k in range(3)], -1); C = grada(ramp, np.broadcast_to(t, (n, W))) * (1 + .05 * n2)[..., None]; k = tint * (.65 + .55 * t); C = R_ * (1 - k[..., None]) + C * k[..., None]; f = Ma(0, hy, np.ones((n, W))); f = f & m if m else f; s.lay(f, C, th=wave * np.sin(XX[:n] / 80 + YY[:n] / 10), dt=dt); return s

    def finis(s, base, K=1.0, R=(34, 19, 8.4, 3.9, 2.1), rough=1.0, cover=(2.6, 2.2, 2.2, 2.2, 2.3), hue=2.0, flow=0.0, extra=(), pages=True, ora=True):
        """找走向，一层一层落笔，出图。"""
        T = np.clip(s.T, 0, 255).astype(np.float32); q = T[::2, ::2] / 255; th, an = tensor(q, 1.6, 5.0); up = lambda a: np.asarray(Image.fromarray(a.astype(np.float32)).resize((W, H), Image.BILINEAR)); au = .5 * np.arctan2(up(np.sin(2 * th)), up(np.cos(2 * th))); co = up(an); df = flow + .22 * np.sin(XX / 410 + 1.3) + .16 * np.sin(YY / 170 + XX / 900); w = np.clip(co * 1.6, 0, 1); au = .5 * np.arctan2(w * np.sin(2 * au) + (1 - w) * np.sin(2 * df), w * np.cos(2 * au) + (1 - w) * np.cos(2 * df)); TH = np.where(s.WT, s.TH, au).astype(np.float32)
        G1 = np.sqrt(sum(gau(T[..., k], 1.3, order=(0, 1)) ** 2 + gau(T[..., k], 1.3, order=(1, 0)) ** 2 for k in range(3))); e = np.clip(gau(np.clip(G1 / 16, 0, 1), 3.5) * 1.5, 0, 1); e2 = np.clip(gau(np.clip(G1 / 22, 0, 1), 1.6) * 1.4, 0, 1); D = s.DT; I = s.ID; ed = np.zeros((H, W), bool); ed[1:] |= I[1:] != I[:-1]; ed[:, 1:] |= I[:, 1:] != I[:, :-1]; ed |= (G1 > 46) & (G1 >= ndi.maximum_filter(G1, 3) * .98); DB = ndi.distance_transform_edt(~ed).astype(np.float32); M_ = np.ones((H, W), np.float32) if s.A is None else (s.A > .5).astype(np.float32); W_ = (None, np.clip(1.05 - .55 * D, .2, 1), np.maximum(np.clip(.10 + .9 * D + .8 * e, 0, 1), (DB < 16) * .9), np.maximum(np.clip(1.25 * (D - .22) + 1.05 * e - .08, 0, 1), (DB < 8) * 1.0), np.maximum(np.clip(1.5 * (D - .62) + 1.0 * e2 - .22, 0, 1), (DB < 4.2) * 1.0)); S = []; tr = (100, 84, 58, 42, 32); ln = (270, 165, 62, 30, 15); vv = (.010, .013, .016, .015, .012)
        for j in range(5):
            if W_[j] is not None and W_[j].max() <= 0: continue
            S += pictura(T * (.975 if j == 0 else 1.0), TH, M_, R[j] * rough, ln[j] * rough, cover=cover[j], z=-1000 + 10 * j, seed=11 + j, hue=hue, val=vv[j], thr=tr[j], w=W_[j], g_=(.5, .42, .34, .25, .15)[j], d_=(.05, .08, .06, .03, .01)[j], l=(.8, .85, .95, 1.05, 1.1)[j], ids=s.ID, db=DB, a=(1, .78, 1, 1, 1)[j], sway=(.10, .08, .05, .02, 0)[j])
        if ora:                                                  # 收边：最后沿着轮廓再走一遍，只走上面那样东西自己的那一侧，底色不跟着绕
            gx, gy = gau(DB, 1.4, order=(0, 1)), gau(DB, 1.4, order=(1, 0)); ny = (np.hypot(gx, gy) > .30) & (DB < 7) & (I >= ndi.maximum_filter(I, 13)); TE = np.where(ny, np.arctan2(gy, gx) + np.pi / 2, TH).astype(np.float32); S += pictura(T, TE, M_, 2.5 * rough, 38 * rough, cover=2.8, z=-950, seed=16, hue=hue, val=.012, thr=46, w=(ny & (DB < 4.6)).astype(np.float32), g_=.15, d_=.01, l=1.1, ids=s.ID, db=DB)
        t = time.time(); S = sorted(S + s.M.visa() + list(extra), key=lambda v: v["z"]); im = oil(S, os.path.abspath(base + "-oil.png"), W, H, K); al = np.full((H, W), 1.0) if s.A is None else gau(ndi.grey_erosion(s.A, size=(3, 3)), .6); b = Image.fromarray((np.dstack([np.clip(T * .93, 0, 255), al * 255])).astype(np.uint8), "RGBA").resize(im.size, Image.BICUBIC); im = Image.alpha_composite(b, im.convert("RGBA")); im = solvo(im, 2.1 * K); im.save(base + ".png"); os.remove(base + "-oil.png"); os.path.exists(base + "-oil.js") and os.remove(base + "-oil.js"); bg = Image.new("RGB", im.size, (251, 241, 234)); bg.paste(im, (0, 0), im); bg.resize((W, H), Image.LANCZOS).save(base + ".jpg", quality=93); print(f"{os.path.basename(base)}: {len(S)} 笔 {time.time() - t:.0f} 秒"); return im


# ── 常用的几样 ──
def caelum(s, stops, hy=H, clouds=(), ramp="8f8c9e a79aa8 c8a9ac e6bdb2 f6d5c2 fdeedb fff8ec", seed=3, th=.05, fade=70, a=.97, hz=0.0):
    """天：从上到下的颜色，clouds [([(x, y, r), …], 底, 几个小圆)]。"""
    s.lay(Ma(0, 0, np.ones((int(min(H, hy)), W))), lambda X, Y: grada(stops, np.clip(Y / hy + .012 * noi(X, Y, 30, 3, 1), 0, 1)), th=lambda X, Y: th * np.sin(X / 420 + 1) - .08 * np.sin(X / 610) * Y / H, dt=0.0); g = np.random.default_rng(seed)
    for big, base, n in clouds: al, C, tc, _ = nubes(cumulus(big, g, n, up=(-175, -5)), base, [(i / (len(ramp.split()) - 1), c) for i, c in enumerate(ramp.split())], fade=fade, hz=hz); s.lay(Ma(0, 0, al), C, th=tc, dt=.15, a=a)
    return s


def stellae(s, n, y1=H, seed=4, c=("fff6dc", "ffe9b8", "e8f0ff"), r=(.9, 2.4), z=60, m=None):
    g = np.random.default_rng(seed)
    for _ in range(n):
        x, y = g.uniform(0, W), y1 * g.random() ** 1.2; q = r[0] + (r[1] - r[0]) * g.random() ** 3
        if m is not None and m[int(min(y, H - 1)), int(min(x, W - 1))] < .5: continue
        s.M([(x, y), (x + .3, y)], q, c[int(g.integers(len(c)))], z, l=1.3); q > 1.8 and [s.M([(x - q * 3.2 * a, y - q * 3.2 * b), (x + q * 3.2 * a, y + q * 3.2 * b)], .7, "fff3cf", z - .1, a=.6, t=.8) for a, b in ((1, 0), (0, 1))]


def luna(s, x, y, r, c="fbf1d8", d="cfc3b8", ph=0.0, halo=("fff0cf", .5, 3.2), seed=2):
    """月亮：ph 0 满月，±1 新月 (暗的在右／左)。"""
    if halo: s.glow(x, y, r * halo[2], halo[0], halo[1])
    def f(rr, t): X, Y = rr * np.cos(t), rr * np.sin(t); q = np.clip(.5 + .5 * noi(X * r, Y * r, 12, 1, 1, seed) * .55, 0, 1); C = grada(f"{d} {c} fffaf0", np.clip(.35 + .6 * q, 0, 1)); return C * (1 - .16 * rr[..., None] ** 4)
    m = s.disc(x, y, r, r, f, dt=.6)
    if ph: k = ell(x + r * 2 * (1 - abs(ph)) * np.sign(ph), y, r * 1.02); s.velo(m & k if abs(ph) > .5 else m - k, "2b2a4a", .82)
    return m


def frondes(s, P, r, cols, n=300, ln=(9, 18), wd=(2.4, 4.4), z=10, dirn=None, seed=5, L=(-.5, -.75), sp=1.0):
    """一团叶子：P [(x, y, 半径)] 几团，叶子一笔一片；cols 从暗到亮，迎光的亮。"""
    g = np.random.default_rng(seed); P = np.asarray(P, float); pr = P[:, 2] ** 2 / (P[:, 2] ** 2).sum(); K_ = len(cols)
    for i in range(n):
        c = P[g.choice(len(P), p=pr)]; a, q = g.uniform(0, 2 * np.pi), g.random() ** .5; x, y = c[0] + math.cos(a) * q * c[2] * sp, c[1] + math.sin(a) * q * c[2] * .92; lt = .5 + .42 * (math.cos(a) * L[0] + math.sin(a) * L[1]) * q + g.normal(0, .14) + .10 * (i / n); b = (dirn if dirn is not None else a + math.pi / 2) + g.normal(0, .7); l = g.uniform(*ln); d = np.array([math.cos(b), math.sin(b)]) * l / 2; s.M([(x - d[0], y - d[1]), (x + d[0] * .1, y + d[1] * .1 - l * .08), (x + d[0], y + d[1])], g.uniform(*wd), cols[int(np.clip(lt * K_, 0, K_ - 1))], z + .004 * i + lt * .5, t=.75)


def gramen(s, x0, x1, yf, n, cols, h=(14, 40), z=20, seed=6, lean=.2, w=(1.0, 2.2)):
    """一丛一丛的草：yf(x) 根在哪儿。"""
    g = np.random.default_rng(seed)
    for _ in range(n): x = g.uniform(x0, x1); y = yf(x) if callable(yf) else yf; l = g.uniform(*h); a = lean + g.normal(0, .28); s.M([(x, y), (x + math.sin(a) * l * .45, y - l * .55), (x + math.sin(a * 1.9) * l, y - l)], g.uniform(*w), cols[int(g.integers(len(cols)))], z + g.random(), t=.9)


def persona(s, x, y, h, robe="5a2436 9a3f58 d88a92 f8d4cc", woman=True, face=0, hair="0e0a14 241a28 4a3a4c", arm=None, z=30, hat=None, legs="1a1420 3a3040 5a5060", lean=0.0, skin="c08a6a e8bc98 fbe0c4", dt=.95, tunica=None, vult=True, nut=0.0, arm2=None):
    """一个小人，脚在 (x, y)，高 h。face 0 背影，±1 侧着朝哪边；arm 另一只手伸到哪儿 (照身高量)。tunica 男的穿短袍，给腰带的颜色；vult=False 不点眼睛嘴；nut 抬头 (负) 低头 (正)，高过 195 才管用；arm2 另外那只手，(肘, 手) 两点，不给就垂着。"""
    t = lambda P: np.array([(x + (a + lean * b) * h, y - b * h) for a, b in P]); m = lambda P, sm=True: poly(t(P), sm); f = face or 0; big = h > 120; rb = robe.split()
    if woman: b = m([(-.078, .80), (-.040, .838), (.040, .838), (.078, .80), (.070, .71), (.045, .615), (.078, .48), (.128, .25), (.190, .03), (.120, .004), (.060, .016), (0, .000), (-.060, .016), (-.120, .004), (-.190, .03), (-.128, .25), (-.078, .48), (-.045, .615), (-.070, .71)])
    else:
        for sg in (-1, 1): s.tub(t([(.044 * sg, .34), (.047 * sg, .245), (.051 * sg, .165), (.050 * sg, .075), (.050 * sg, .015)]), [.039 * h, .029 * h, .034 * h, .024 * h, .021 * h], legs, dt=dt); s.lay(ell(*t([(.054 * sg + f * .02, .008)])[0], .038 * h, .014 * h), legs.split()[0], dt=dt)
        up = curva(t([(-.126, .295), (-.096, .55), (-.114, .68), (-.108, .79), (-.050, .850), (.050, .850), (.108, .79), (.114, .68), (.096, .55), (.126, .295)]), 6); b = poly(np.vstack([up, t([(.088, .278), (.044, .290), (0, .276), (-.044, .290), (-.088, .278)])]), False)
    if not big: s.lay(b, tum(b, robe, flat=.8), dt=dt)
    else:                                                    # 衣褶：从腰往下一道一道张开，笔也顺着褶走
        X, Y = b.xy(); v = (y - Y) / h; V_, H_ = ((0, .22, .48, .615, .71, .84), (.190, .130, .080, .045, .070, .06)) if woman else ((0, .295, .55, .70, .85), (.16, .126, .096, .114, .08)); hw = np.interp(v, V_, H_); u = (X - x - lean * v * h) / h / np.maximum(hw, .02); dh = np.interp(v - .02, V_, H_) - np.interp(v + .02, V_, H_); wa = .60 if woman else .54; k = np.clip((wa - v) / (.30 if woman else .18), 0, 1) * (1.0 if woman or tunica else .45); fo = np.sin(u * (6.6 if woman else 11) + (.30 if woman else .9) * np.sin(v * 6 + 1) + (.5 if woman else 0)) * k; C = tum(b, robe, flat=.8); C = C * (1 - .34 * np.clip(-fo, 0, 1)[..., None]) + rgb(rb[0]) * (.34 * np.clip(-fo, 0, 1))[..., None]; q_ = (.42 * np.clip(fo, 0, 1) * np.clip(.75 - u * .5, .2, 1))[..., None]; C = C * (1 - q_) + rgb(rb[-1]) * q_
        s.lay(b, C, th=np.arctan2(.04, u * dh * 1.0).astype(np.float32), dt=dt)
        if woman: [s.M(curva(t([(q * .044, .585), (q * .072 + .004 * (-1) ** i, .44), (q * .122 - .004 * (-1) ** i, .24), (q * .180, .045 + .012 * (i % 2))]), 10), max(.8, (.0062, .0082)[i % 2] * h), (rb[0], rb[-1])[i % 2], z, a=(.34, .62)[i % 2], t=.15) for i, q in enumerate((-.80, -.56, -.30, -.06, .20, .44, .70))]; s.M(curva(t([(-.045, .612), (0, .600), (.045, .612)]), 6), max(.8, .0055 * h), rb[0], z, a=.55, t=.3); s.M(curva(t([(-.186, .040), (-.120, .016), (-.060, .028), (0, .012), (.060, .028), (.120, .016), (.186, .040)]), 6), max(.7, .0045 * h), rb[-1], z, a=.65, t=.2)
        elif tunica: s.M(curva(t([(-.098, .556), (0, .540), (.098, .556)]), 6), max(1.2, .012 * h), tunica, z, t=.05); s.M(t([(.030 * (f or 1), .545), (.036 * (f or 1), .45)]), max(.9, .008 * h), tunica, z, t=.4)
        elif f: s.M(curva(t([(.018 * f, .842), (.034 * f, .70), (.040 * f, .54), (.050 * f, .285)]), 6), max(.7, .005 * h), rb[0], z, a=.6, t=.2)
    for sg in (-1, 1):
        P = [(.082 * sg, .785), (.108 * sg, .64), (.098 * sg, .47)] if arm is None or sg != (f or 1) else [(.078 * sg, .785), ((.078 * sg + arm[0]) / 2 + .012 * sg, (.785 + arm[1]) / 2 - .02), arm]; P = [(.078 * sg, .785), arm2[0], arm2[1]] if arm2 is not None and sg != (f or 1) else P; q = t([P[-1]])[0]; r_ = [.029, .024, .027] if woman and big else [.030, .025, .020]
        d_ = np.array(P[2], float) - np.array(P[1], float); d_ = d_ / np.linalg.norm(d_); q = t([tuple(np.array(P[2]) + d_ * (.006 if big else 0))])[0]; s.tub(t([P[0], P[1], (P[1][0] * .14 + P[2][0] * .86, P[1][1] * .14 + P[2][1] * .86)]), [v_ * h for v_ in r_], robe, dt=dt); manus(s, q, math.atan2(-d_[1], d_[0]), .00058 * h, skin, sg if d_[1] < .3 else -sg, .25, z=z, pansa=.25) if h >= 195 else s.lay(ell(*q, .0155 * h, .020 * h, math.atan2(-d_[1], d_[0]) + math.pi / 2), skin.split()[1], dt=dt)
    s.lay(m([(-.022, .87), (.022, .87), (.024, .82), (-.024, .82)], False), skin.split()[0], dt=dt)
    if big and f: s.lay(m([(-.030, .842), (.034 * f + (0 if f > 0 else 0), .842), (.014 * f, .800)] if f > 0 else [(.030, .842), (-.034, .842), (-.014, .800)], False), skin.split()[1], dt=dt)
    hr = hair.split()
    if vult and f and h >= 195:                              # 大一点的小人，头照 vultus 画
        if woman and nut:                                    # 抬头低头的时候，长发照旧直直垂着
            b_ = m([(-.030 * f, .945), (-.062 * f, .915), (-.074 * f, .84), (-.078 * f, .72), (-.070 * f, .615), (-.044 * f, .595), (-.016 * f, .615), (-.012 * f, .72), (-.006 * f, .84), (.004 * f, .90)]); s.umbra(b_, 1, 3, 3, .25); s.lay(b_, tum(b_, hair), dt=dt); [s.M(curva(t([(-(.020 + .012 * i) * f, .90), (-(.028 + .012 * i) * f, .76), (-(.026 + .011 * i) * f, .62)]), 6), max(.8, .0048 * h), hr[-1] if i % 2 else hr[0], z, a=.6, t=.4) for i in range(4)]
        vultus(s, *t([(.004 * f, .914)])[0], .128 * h, f, skin, hair, "longa" if woman else "brevis", rot=nut * f, z=z + 1, coma=(-.25 if nut else 1.75) if woman else 0)
        if hat: q = m([(-.064, .948), (-.050, 1.002), (.0, 1.024), (.046, 1.004), (.062, .950)]); s.lay(q, tum(q, hat), dt=dt)
        return t
    hd = ell(*t([(.006 * f, .912)])[0], .045 * h, .057 * h); s.lay(hd, tum(hd, skin), dt=dt)
    if f and h > 170: ns = ell(*t([(.051 * f, .903)])[0], .0085 * h, .0075 * h); s.lay(ns, skin.split()[1], dt=dt)
    if woman: q = m([(-.056, .90), (-.046, .958), (0, .980), (.046, .958), (.056, .90), (.062, .76), (.050, .60), (-.050, .60), (-.062, .76)] if not f else [(-.066 * f, .88), (-.052 * f, .954), (-.004 * f, .981), (.034 * f, .967), (.050 * f, .940), (.032 * f, .937), (.008 * f, .934), (-.008 * f, .905), (-.012 * f, .86), (-.018 * f, .74), (-.030 * f, .62), (-.085 * f, .62), (-.080 * f, .78)]); s.lay(q, tum(q, hair), dt=dt); s.M(t([(-.026, .955), (-.034, .88), (-.030, .76)] if f == 0 else [(-.040 * f, .95), (-.052 * f, .86), (-.056 * f, .74)]), max(.7, .006 * h), hr[2], z + 1, a=.8, t=.7); big and [s.M(curva(t([(-(.020 + .014 * i) * (f or 1), .93), (-(.030 + .014 * i) * (f or 1), .82), (-(.036 + .013 * i) * (f or 1), .66)]), 6), max(.6, .0035 * h), hr[1] if i % 2 else hr[2], z + 1, a=.6, t=.6) for i in range(3)]
    else: q = m([(-.052, .91), (-.044, .962), (0, .980), (.044, .962), (.052, .91), (.040, .875), (-.040, .875)] if not f else [(-.052 * f, .90), (-.044 * f, .962), (0, .980), (.040 * f, .964), (.050 * f, .935), (.018 * f, .930), (.004 * f, .895), (-.020 * f, .870), (-.044 * f, .872)]); s.lay(q, tum(q, hair), dt=dt)
    if vult and f and h > 170:                               # 眼睛是闭着似的一道弧，不点光
        s.M(curva(t([(.018 * f, .919), (.027 * f, .9145), (.036 * f, .9185)]), 4), max(.9, .0042 * h), "2a1820", z + 2, t=.35); s.M(curva(t([(.016 * f, .9335), (.027 * f, .9365), (.037 * f, .933)]), 4), max(.6, .0028 * h), hr[0], z + 2, a=.7, t=.5); s.M(t([(.034 * f, .8835), (.043 * f, .8845)]), max(.9, .0045 * h), "c04a58", z + 2, a=.95, t=.4); s.M(t([(.020 * f, .899), (.026 * f, .899)]), .010 * h, "f09a90", z + 1.5, a=.35)
    if hat: q = m([(-.062, .945), (-.044, 1.0), (.0, 1.02), (.044, 1.0), (.062, .945)]); s.lay(q, tum(q, hat), dt=dt)
    return t


def vultus(s, x, y, h, f=1, skin="a86a54 e0a68c fbdcc4 fff2e4", hair="0e0a14 251a28 54405a", capil="longa", rot=0.0, z=44, oc="clausus", lip="c8505c", coma=0.0, barba=None, lb=.18):
    """一个侧面的头：额、鼻梁、嘴唇、下巴、耳朵都在。(x, y) 头的正中，h 从头顶到下巴；f 朝哪边；rot 抬头低头。
    capil 发式：longa 长直发齐刘海 (coma 垂多长，按 h 量)，nodus 顶上一个髻，chignon 脑后盘起来，brevis 短发，crispa 卷的。oc 眼睛：clausus 闭着，apertus 睁着。barba 胡子的颜色，lb 垂多长。"""
    c_, s_ = math.cos(rot), math.sin(rot); t = lambda P: np.array([(x + (a * c_ - b * s_) * h * f, y + (a * s_ + b * c_) * h) for a, b in P]); M = s.M; hr = hair.split(); sk = skin.split()
    er = lambda: (lambda e: (s.lay(e, tum(e, skin), dt=1), M(curva(t([(-.075, .02), (-.045, .045), (-.055, .10)]), 5), max(.8, .012 * h), sk[0], z, a=.7, t=.3)))(ell(*t([(-.065, .06)])[0], .042 * h, .068 * h, rot * f))
    if capil == "longa":                                     # 后头那一片先铺
        b = poly(t([(-.02, -.50), (-.26, -.50), (-.42, -.34), (-.47, -.05), (-.46, .30), (-.44, .55 + coma * .5), (-.40, .50 + coma), (-.12, .48 + coma), (-.07, .55 + coma * .5), (-.06, .30), (.0, .0)]), True); s.lay(b, tum(b, hair), dt=1); [M(curva(t([(-.40 + i * .075, -.30 + abs(i - 2) * .02), (-.42 + i * .078, .10), (-.40 + i * .070, .46 + coma)]), 8), max(.8, .012 * h), hr[-1] if i % 2 else hr[0], z - .5, a=.55, t=.5) for i in range(5)]
    fc = poly(curva(t([(.02, -.46), (.22, -.40), (.335, -.27), (.362, -.15), (.345, -.075), (.372, -.01), (.432, .078), (.424, .112), (.372, .132), (.378, .165), (.402, .196), (.366, .222), (.388, .252), (.372, .286), (.344, .306), (.366, .352), (.352, .420), (.290, .470), (.170, .455), (.02, .385), (-.09, .27), (-.14, .08), (-.16, -.14), (-.10, -.36)]), 5), False); s.lay(fc, tum(fc, skin), dt=1)
    s.velo(ell(*t([(.20, .16)])[0], .11 * h, .085 * h).blur(max(2, .05 * h)) & fc, "f08a86", .40)
    if oc == "clausus": M(curva(t([(.165, -.030), (.225, .002), (.300, -.022)]), 6), max(1.1, .022 * h), "2a1820", z + 1, t=.35); [M(t([(.235 + i * .026, -.004 - i * .006), (.252 + i * .032, .028 - i * .006)]), max(.6, .009 * h), "2a1820", z + 1, t=.6) for i in range(3)]
    else: e = poly(t([(.180, -.030), (.235, -.066), (.300, -.040), (.285, -.012), (.225, -.006)]), True); s.lay(e, "f4e8dc", dt=1); s.lay(ell(*t([(.262, -.036)])[0], .026 * h, .031 * h) & e.grow(1), "3a2420", dt=1); M(curva(t([(.165, -.026), (.230, -.072), (.306, -.044)]), 6), max(1, .020 * h), "2a1820", z + 1, t=.3)
    M(curva(t([(.155, -.128), (.235, -.165), (.325, -.138)]), 6), max(.8, .019 * h), hr[0], z + 1, a=.85, t=.5); M(t([(.392, .108), (.372, .118)]), max(.7, .012 * h), sk[0], z + 1, a=.7, t=.4)
    M(curva(t([(.320, .216), (.360, .196), (.396, .198)]), 5), max(1, .024 * h), lip, z + 1, t=.3); M(curva(t([(.326, .232), (.362, .248), (.384, .250)]), 5), max(1, .022 * h), lip, z + 1, a=.85, t=.3); M(t([(.312, .222), (.372, .224)]), max(.6, .009 * h), "8a2c38", z + 1.2, a=.8, t=.4)
    if barba:
        q = poly(t([(-.12, .06), (-.03, .14), (.02, .27), (.14, .315), (.27, .275), (.345, .292), (.395, .35), (.405, .46), (.36, .50 + lb), (.18, .53 + lb), (-.01, .47 + lb * .7), (-.12, .34)]), True); s.umbra(q, 2, 3, 3, .3); s.lay(q, tum(q, barba), dt=1); mo = poly(t([(.225, .235), (.285, .165), (.385, .142), (.415, .172), (.405, .200), (.335, .205), (.275, .250)]), True); s.lay(mo, tum(mo, barba), dt=1); bc = barba.split(); [M(curva(t([(.02 + i * .062, .33 + .02 * (i % 2)), (.04 + i * .058, .42 + lb * .4), (.07 + i * .050, .49 + lb * .9)]), 6), max(.8, .012 * h), bc[0] if i % 2 else bc[-1], z + 1, a=.55, t=.5) for i in range(6)]
    if capil == "longa": er(); q = poly(t([(-.44, -.12), (-.40, -.36), (-.22, -.52), (.04, -.545), (.26, -.47), (.365, -.33), (.385, -.195), (.315, -.180), (.20, -.176), (.09, -.170), (.055, -.05), (-.02, .02), (-.10, .06), (-.11, .30), (-.18, .40), (-.42, .40)]), True); s.lay(q, tum(q, hair), dt=1); [M(curva(t([(-.02 + i * .05, -.50 + i * .012), (.13 + i * .038, -.40), (.10 + i * .058, -.200)]), 7), max(.8, .010 * h), hr[-1], z + 1, a=.45, t=.5) for i in range(5)]
    elif capil in ("nodus", "chignon"):
        er(); q = poly(t([(-.13, .16), (-.30, .12), (-.41, -.06), (-.42, -.28), (-.28, -.47), (-.02, -.545), (.20, -.48), (.33, -.33), (.27, -.31), (.12, -.27), (.02, -.13), (-.02, .0), (-.12, .0)]), True); s.lay(q, tum(q, hair), dt=1); n_ = (-.04, -.63) if capil == "nodus" else (-.42, -.22); b = ell(*t([n_])[0], .165 * h, .155 * h); s.umbra(b, 1, 2, 2, .4); s.lay(b, tum(b, hair), dt=1); [M(curva(t([(.26 - i * .06, -.33 + i * .01), (.02 - i * .05, -.44 + i * .03), ((-.05, -.50) if capil == "nodus" else (-.32, -.26))]), 7), max(.8, .011 * h), hr[-1], z + 1, a=.5, t=.5) for i in range(5)]
    elif capil == "brevis": q = poly(t([(-.10, .20), (-.24, .22), (-.38, .05), (-.42, -.22), (-.30, -.45), (-.04, -.545), (.20, -.51), (.36, -.37), (.35, -.27), (.22, -.30), (.10, -.22), (.04, -.08), (-.02, -.02), (-.11, .0)]), True); s.lay(q, tum(q, hair), dt=1); er(); [M(curva(t([(.30 - i * .11, -.36 - (i > 0) * .06), (.12 - i * .10, -.36), (-.02 - i * .07, -.14)]), 6), max(.8, .012 * h), hr[-1], z + 1, a=.5, t=.5) for i in range(4)]
    elif capil == "tonsa":                                   # 贴着头皮的短鬈发
        q = poly(t([(-.13, .06), (-.24, .10), (-.36, -.02), (-.41, -.22), (-.30, -.43), (-.05, -.515), (.18, -.47), (.31, -.35), (.29, -.27), (.16, -.30), (.05, -.22), (-.01, -.08), (-.06, -.02)]), True); s.lay(q, tum(q, hair), dt=1); er(); g_ = np.random.default_rng(3); X, Y = q.xy(); ok = np.argwhere(q.a > .9)
        for j in g_.choice(len(ok), min(len(ok), 90), replace=False): p = np.array([X[tuple(ok[j])], Y[tuple(ok[j])]]); M([p, p + [.5, .3]], max(.9, .020 * h) * g_.uniform(.8, 1.3), hr[int(g_.integers(len(hr)))], z + 1, a=.85)
    elif capil == "crispa": [(lambda e: (s.lay(e, tum(e, hair), dt=1)))(ell(*t([(a, b)])[0], r * h, r * h)) for a, b, r in ((-.18, .16, .10), (-.30, .02, .12), (-.36, -.16, .13), (-.30, -.34, .14), (-.12, -.45, .14), (.08, -.46, .13), (.24, -.38, .10), (-.12, -.20, .15), (-.02, -.32, .13), (-.14, .0, .10), (.31, -.29, .06))]; er()
    return t


def laurea(s, t, h, r="1c3a24 3a6a3c 7aa854 d8e8a0", n=9, z=48):
    """一顶桂冠，戴在 vultus 的头上：t 是 vultus 回来的，h 头高。"""
    V = curva(t([(.37, -.27), (.20, -.40), (-.06, -.45), (-.30, -.34), (-.44, -.12)]), 10); L = len(V) - 1
    for i in range(n):
        p = V[int(i * L / (n - 1))]; q = V[min(L, int(i * L / (n - 1)) + 3)]; a = math.atan2(q[1] - p[1], q[0] - p[0]) if i < n - 1 else a
        for sg in (-1, 1): folium_auri(s, *p, a + math.pi + sg * .62, .19 * h, .28, r)


def flos(s, x, y, r, kind="bellis", z=30, k=1.0, g=None):
    """草地上的小花，几笔一朵。"""
    g = g or s.g; M = s.M; c = np.array([x, y], float); D = lambda a: np.array([math.cos(a), math.sin(a)])
    if kind == "bellis": [M([c + D(a) * r * .25, c + D(a) * r], r * .20, ("ffffff", "f6eee8")[i % 2], z, t=.3) for i, a in enumerate(np.linspace(0, 2 * np.pi, 10)[:-1] + g.uniform(0, 1))]; M([c, c + [.5, 0]], r * .32, "f2c040", z + .2)
    elif kind == "tulipa":
        h = ("c83a5c", "f08098", "ffd0d0") if k > .66 else ("d8782c", "f8b84c", "fff0b0") if k > .33 else ("8a4a9a", "c890d0", "f4dcf4"); [M([c + [a * r * .5, r * .5], c + [a * r * .75, -r * .2], c + [a * r * .42, -r * .95]], r * .36, h[i], z + .1 * i, t=.5) for i, a in enumerate((1, -1, 0))]
    elif kind == "narcissus": [M([c + D(a) * r * .2, c + D(a) * r], r * .26, ("fff4b8", "ffe880")[i % 2], z, t=.6) for i, a in enumerate(np.linspace(0, 2 * np.pi, 7)[:-1] + g.uniform(0, 1))]; M([c, c + [.5, 0]], r * .40, "f0962c", z + .2); M([c + [0, r * .06], c + [.5, r * .06]], r * .20, "b85a1c", z + .3)
    elif kind == "muscari": [M([c + [g.normal(0, r * .20), -j * r * .22], c + [g.normal(0, r * .20) + .5, -j * r * .22]], r * .22 * (1 - j * .07), ("4a5ac0", "7a8ae0", "a8b4f4")[int(g.integers(3))], z + j * .01) for j in range(9)]
    elif kind == "papaver": [M([c + D(a) * r * .1, c + D(a) * r * .62], r * .46, ("d8402c", "f0644c", "f88a6c", "c83020")[i % 4], z, t=.2) for i, a in enumerate((2.6, .5, 3.9, 5.4))]; M([c, c + [.5, 0]], r * .24, "2a1420", z + .2)
    elif kind == "viola": [M([c, c + D(a) * r * .8], r * .36, cl, z, t=.3) for a, cl in ((3.9, "6a4ab0"), (5.5, "6a4ab0"), (2.7, "a890e0"), (.45, "a890e0"), (1.57, "e8dcf8"))]; M([c, c + [.5, 0]], r * .16, "f2c040", z + .2)


def ovum(cx, cy, h, w, n=40, sh=.10):
    """蛋的剖面：顶在 cy-h/2，回来 torno 要的 (y, 半径)。"""
    t = np.linspace(-1, 1, n); return [(cy + h / 2 * v, max(.6, w / 2 * math.sqrt(max(0, 1 - v * v)) * (1 + sh * v))) for v in t]


def polypus(s, o, k, arms, ramp, sk="f8c8c4", eye="f0c85c", z=40, dt=.85, head=0.0, look=1, spots=None):
    """章鱼：外套膜、头、两只眼，八条腕足各走各的 (点照 o 量)；吸盘在 side 那一边。"""
    t = lambda P: [(o[0] + a * k, o[1] + b * k) for a, b in P]; M = s.M; g = np.random.default_rng(3); Rr = ramp.split()
    def brach(P, r0, side): Q = curva(t(P), 4); m = s.tub(t(P), [r0 * k, r0 * .86 * k, r0 * .62 * k, r0 * .38 * k, r0 * .16 * k, 1.2 * k], ramp, fn=lambda l, w, C, x: np.where((w * side > .52)[..., None], C * .45 + rgb(sk) * .55 * (.55 + .6 * x[..., None]), C), dt=dt); T, N = nrm(Q); L = alen(Q); l = 12 * k; n = len(Q); R = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, 6), [r0, r0 * .86, r0 * .62, r0 * .38, r0 * .16, 1.2]) * k; [None for _ in ()]; return Q, N, R, L, side
    B = [brach(P, r, sd) for P, r, sd, fr in arms if not fr]; md = poly(t([(-64, 10), (-86, -60), (-104, -150), (-88, -236), (-30, -286), (44, -280), (98, -228), (108, -146), (86, -60), (66, 10), (0, 44)]), True); s.umbra(md, 10 * k, 12 * k, 12 * k, .35); s.lay(md, tum(md, ramp, bump=2.2 * k, bs=(9 * k, 9 * k)), dt=dt, tex=.04); B += [brach(P, r, sd) for P, r, sd, fr in arms if fr]
    for Q, N, R, L, side in B:
        l = 16 * k
        while l < L[-1] - 6 * k: i = min(int(np.searchsorted(L, l)), len(Q) - 1); r = R[i] * .34; p = Q[i] + N[i] * side * R[i] * .74; r > 1.0 and (M([p, p + [.4, 0]], r * 1.25, Rr[1], z), M([p, p + [.4, 0]], r, "fff0e8", z + .1), M([p, p + [.4, 0]], r * .42, Rr[1], z + .2)); l += max(3.0, R[i] * .95)
    for i in range(46): a, b = g.uniform(-76, 80), g.uniform(-262, -40); M([(o[0] + a * k, o[1] + b * k), (o[0] + a * k + .4, o[1] + b * k)], g.uniform(2, 5.4) * k, (Rr[1], Rr[-1])[int(g.random() < .4)], z, a=.5)
    for sg in (-1, 1):
        e = np.array(t([(sg * 52, -20)])[0]); m = ell(*e, 27 * k, 24 * k); s.umbra(m, 2 * k, 5 * k, 4 * k, .4); s.lay(m, tum(m, ramp), dt=.95); q = ell(e[0], e[1], 17 * k, 15 * k); s.lay(q, tum(q, f"8a5a1c {eye} fff4c8"), dt=1); M([e + [-9 * k, 1 * k], e + [0, 3.4 * k], e + [9 * k, 1 * k]], 4.2 * k, "1a0a18", z + 5, t=.2); M([e + [-5 * k, -6 * k], e + [-4 * k, -6 * k]], 2.8 * k, "ffffff", z + 6); M([e + [-19 * k, -9 * k], e + [-8 * k, -19 * k], e + [8 * k, -19 * k], e + [20 * k, -8 * k]], 3.4 * k, Rr[1], z + 6, t=.6)
    sp = np.array(t([(74, 14)])[0]); m = ell(*sp, 15 * k, 11 * k, -.4); s.lay(m, tum(m, ramp), dt=.9); M([sp + [5 * k, 0], sp + [6 * k, 0]], 5 * k, Rr[0], z + 4); return t


def halo(s, x, y, r, c, k=.8, dt=.95):
    """一小圈光，笔细，不会糊成方块。"""
    R = int(r * 2.5) + 2; yy, xx = np.mgrid[-R:R + 1, -R:R + 1].astype(np.float32); s.lay(Ma(int(x) - R, int(y) - R, k * np.exp(-(np.hypot(xx, yy) / r) ** 2)), c, dt=dt, nid=False)


def vapor(s, P, r, c="fff4ec", k=.32, blur=9, dt=.45):
    """一缕热气、烟：P 走法，r 宽窄。"""
    m = stria(P, r).blur(blur); f = (m.full() * k)[..., None]; s.T = s.T * (1 - f) + rgb(c) * f; w = m.full() * k > .05; s.DT[w] = np.maximum(s.DT[w], dt)


def pilus(s, m, th, n=900, ln=(14, 30), w=(1.6, 3.4), z=30, var=.10, lift=1.0, seed=7, over=.35, cols=None, bias=None):
    """毛：在一块遮罩里照底下的颜色一笔一笔长出来，顺着 th(x, y)；边上的伸出去一点，毛茸茸的。"""
    g = np.random.default_rng(seed); J = np.nonzero(m.a > .5)
    if not len(J[0]): return
    I = g.choice(len(J[0]), size=min(n, len(J[0])), replace=False); X, Y = J[1][I] + m.x, J[0][I] + m.y; o = np.argsort(Y if bias is None else bias(X, Y)); T = np.clip(s.T, 0, 255)
    for i, k in enumerate(o):
        x, y = float(X[k]), float(Y[k]); a = float(th(x, y)) + g.normal(0, .16); l = g.uniform(*ln); d = np.array([math.cos(a), math.sin(a)]); c = T[int(np.clip(y, 0, H - 1)), int(np.clip(x, 0, W - 1))] * lift * (1 + g.normal(0, var)); c = c if cols is None else rgb(cols[int(g.integers(len(cols)))]); b = g.normal(0, .12) * l; p = np.array([x, y]) - d * l * over; s.M([p, p + d * l * .5 + np.array([-d[1], d[0]]) * b, p + d * l], g.uniform(*w), c, z + .0004 * i, t=.8)


def _la(cx, cy, rx, ry, a, b, n=12): return [(cx + rx * math.cos(math.radians(t)), cy + ry * math.sin(math.radians(t))) for t in np.linspace(a, b, n)]


LIT = {"A": [[(0, 1), (.5, 0), (1, 1)], [(.2, .64), (.8, .64)]], "B": [[(0, 1), (0, 0), (.5, 0)] + _la(.5, .25, .4, .25, -90, 90) + [(0, .5)], [(.5, .5)] + _la(.5, .75, .46, .25, -90, 90) + [(0, 1)]], "C": [_la(.55, .5, .52, .5, -50, -310, 18)], "D": [[(0, 1), (0, 0), (.4, 0)] + _la(.4, .5, .58, .5, -90, 90) + [(0, 1)]], "E": [[(.9, 0), (0, 0), (0, 1), (.9, 1)], [(0, .5), (.7, .5)]], "F": [[(.9, 0), (0, 0), (0, 1)], [(0, .5), (.7, .5)]], "G": [_la(.52, .5, .5, .5, -50, -350, 18) + [(1, .58), (.62, .58)]], "H": [[(0, 0), (0, 1)], [(1, 0), (1, 1)], [(0, .5), (1, .5)]], "I": [[(.5, 0), (.5, 1)]], "J": [[(.8, 0), (.8, .7)] + _la(.42, .7, .38, .3, 0, 170)], "K": [[(0, 0), (0, 1)], [(.95, 0), (0, .58)], [(.3, .42), (1, 1)]], "L": [[(0, 0), (0, 1), (.85, 1)]], "M": [[(0, 1), (.08, 0), (.5, .7), (.92, 0), (1, 1)]], "N": [[(0, 1), (0, 0), (1, 1), (1, 0)]], "O": [_la(.5, .5, .52, .5, 0, 360, 22)], "P": [[(0, 1), (0, 0), (.5, 0)] + _la(.5, .27, .42, .27, -90, 90) + [(0, .54)]], "Q": [_la(.5, .5, .52, .5, 0, 360, 22), [(.6, .7), (1, 1.08)]], "R": [[(0, 1), (0, 0), (.5, 0)] + _la(.5, .27, .42, .27, -90, 90) + [(0, .54)], [(.45, .54), (1, 1)]], "S": [_la(.5, .26, .42, .26, -30, -250, 14) + _la(.5, .75, .46, .25, -70, 150, 14)], "T": [[(0, 0), (1, 0)], [(.5, 0), (.5, 1)]], "U": [[(0, 0), (0, .6)] + _la(.5, .6, .5, .4, 180, 0) + [(1, 0)]], "V": [[(0, 0), (.5, 1), (1, 0)]], "W": [[(0, 0), (.22, 1), (.5, .3), (.78, 1), (1, 0)]], "X": [[(0, 0), (1, 1)], [(1, 0), (0, 1)]], "Y": [[(0, 0), (.5, .5), (1, 0)], [(.5, .5), (.5, 1)]], "Z": [[(0, 0), (1, 0), (0, 1), (1, 1)]],
       "0": [_la(.5, .5, .42, .5, 0, 360, 22)], "1": [[(.25, .2), (.55, 0), (.55, 1)]], "2": [_la(.5, .28, .42, .28, -170, 30) + [(.06, 1), (.95, 1)]], "3": [_la(.45, .26, .42, .26, -160, 90) + _la(.45, .75, .47, .25, -90, 160)], "4": [[(.72, 1), (.72, 0), (0, .68), (1, .68)]], "5": [[(.88, 0), (.16, 0), (.10, .45)] + _la(.46, .68, .45, .32, -110, 150)], "6": [[(.75, 0), (.16, .5)] + _la(.5, .70, .42, .30, -170, 190, 20)], "7": [[(0, 0), (.95, 0), (.35, 1)]], "8": [_la(.5, .26, .36, .26, 90, 450, 20), _la(.5, .75, .44, .25, -90, 270, 20)], "9": [[(.25, 1), (.84, .5)] + _la(.5, .30, .42, .30, 10, 370, 20)],
       "Σ": [[(.95, 0), (.05, 0), (.55, .5), (.05, 1), (.95, 1)]], "Λ": [[(0, 1), (.5, 0), (1, 1)]], "Π": [[(0, 1), (0, 0), (1, 0), (1, 1)]], "Γ": [[(.9, 0), (0, 0), (0, 1)]], "Δ": [[(0, 1), (.5, 0), (1, 1), (0, 1)]], "Ω": [[(0, 1), (.32, 1), (.10, .62)] + _la(.5, .42, .46, .42, 155, 385, 16) + [(.68, 1), (1, 1)]], "Θ": [_la(.5, .5, .52, .5, 0, 360, 22), [(.25, .5), (.75, .5)]], "Φ": [_la(.5, .5, .5, .32, 0, 360, 22), [(.5, 0), (.5, 1)]], ".": [[(.4, 1), (.5, 1)]], ",": [[(.5, .95), (.35, 1.2)]], "-": [[(.1, .55), (.8, .55)]], "&": [[(1, 1), (.2, .25)] + _la(.42, .2, .24, .2, 170, 380, 10) + [(.05, .62)] + _la(.42, .76, .38, .24, 200, 20, 12) + [(.95, .5)]], "'": [[(.5, 0), (.45, .25)]], ":": [[(.4, .3), (.5, .3)], [(.4, .95), (.5, .95)]], "/": [[(.8, 0), (.1, 1)]], "+": [[(.1, .55), (.9, .55)], [(.5, .15), (.5, .95)]], "?": [_la(.48, .27, .40, .27, -170, 60) + [(.5, .72)], [(.46, 1), (.54, 1)]]}

LIT.update({g: LIT[l] for g, l in zip("ΑΒΕΖΗΙΚΜΝΟΡΤΥΧ", "ABEZHIKMNOPTYX")})
LIT.update({g: LIT[l] for g, l in zip("АВЕКМНОРСТХ", "ABEKMHOPCTX")})

def littera(s, txt, x, y, h, c, r=None, z=50, w=.62, gap=.30, f=None, a=1.0, cen=False, top=False):
    """写几个字母：左上角 (x, y)，高 h。f 给一个 (u, v) → 画布 的函数，就写在那块平面上 (x y h 都照那块的单位)。"""
    r = r or h * .07; X = x - (cen * (len(txt) * (w + gap) - gap) * h / 2)
    for ch in txt:
        k = w * (.30 if ch in "IΙ.,:'1" else 1.18 if ch in "MWΩ" else 1.0)
        for P in LIT.get(ch, []): Q = np.array([(X + (u * k if ch not in "IΙ.,:'" else u * w * .30) * h, y + v * h) for u, v in P]); Q = f(Q) if f else Q; s.M(Q, r, c, z, a=a, t=.12, top=top)
        X += (k + gap) * h


def equus(s, x, y, k, c, f=1, mane="2a1a1c", z=30, dt=.9, walk=0.0, frenum=None):
    """一匹站着的马，侧面，蹄子踩在 y 上，肩高 100k。f 朝右 1 朝左 -1；walk 0–1 迈开几分；frenum 笼头的颜色。"""
    t = lambda P: np.array([(x + a * k * f, y + b * k) for a, b in P]); M = s.M; h = c.split(); w = walk * 9; ply = lambda P: poly(t(P), True); hi = h[-1] if len(h) > 3 else h[-2]; far = " ".join([h[0], h[0], h[1], h[min(2, len(h) - 1)]])
    def crus(P, r, ho, ramp):                                # 一条腿：几节，末了一只蹄子
        s.tub(t(P), [q * k for q in r], ramp, dt=dt); a, b = ho; q = poly(t([(a - 4.6, b - 7), (a + 3.4, b - 7.6), (a + 7.4, b), (a - 5.4, b)])); s.lay(q, tum(q, "0c080c 241a1c 4a3a38 7a6660", R=max(2, 4 * k)), dt=1); M(t([(a - 4.6, b - 7.4), (a + 3.2, b - 8)]), max(.8, 1.5 * k), h[min(2, len(h) - 1)], z, a=.7, t=.3)
    crus([(47, -60), (53 + w * .6, -46), (57 + w * 1.2, -28 - w * .4), (53 + w * 1.5, -10 - w * .3)], (9, 6.6, 4.6, 3.5), (54 + w * 1.6, -1 - w * .3), far); crus([(-40, -66), (-30 - w * .4, -50), (-43 - w * .9, -31), (-38 - w * 1.5, -10)], (13, 9.6, 5.2, 3.7), (-36 - w * 1.6, -1), far)
    g = np.random.default_rng(int(abs(x) + k * 100)); [M(curva(t([(-66, -86), (-78 - g.uniform(0, 5), -78 + i * .8), (-84 + g.uniform(-3, 4), -46), (-76 - i * .7 + g.uniform(-3, 3), -16 + g.uniform(-6, 6))]), 5), max(1, (3.0 - .06 * i) * k), (mane, h[1], mane)[i % 3], z - .2 + .01 * i, a=.95, t=.6) for i in range(12)]
    bd = ply([(30, -102), (8, -95), (-18, -93), (-42, -98), (-60, -91), (-69, -79), (-71, -66), (-64, -53), (-48, -49), (-32, -50), (-8, -44), (22, -43), (38, -48), (56, -57), (65, -71), (66, -84), (74, -102), (84, -116), (90, -110), (98, -101), (106, -92), (114, -88), (120, -92), (121, -98), (114, -108), (104, -126), (95, -141), (83, -148), (66, -138), (48, -118)]); s.lay(bd, tum(bd, c, bump=1.2 * k, bs=(9, 9)), dt=dt)
    crus([(43, -62), (41 - w * .4, -47), (42 - w * 1.0, -27), (38 - w * 1.7, -9)], (12, 8, 5.2, 3.9), (39.5 - w * 1.8, 0), c); crus([(-52, -72), (-43 + w * .3, -53), (-60 + w * .4, -31), (-55 + w * 1.0, -9)], (18, 12.5, 6.2, 4.1), (-52.5 + w * 1.1, 0), c)
    for P, r, col, al in (([(56, -92), (48, -76), (44, -58)], 3.4, h[0], .40), ([(36, -96), (30, -78), (36, -58)], 3.2, h[1], .40), ([(-36, -92), (-32, -72), (-38, -54)], 3.2, h[0], .35), ([(50, -88), (42, -74), (40, -58)], 4.2, hi, .40), ([(-58, -88), (-62, -74), (-56, -60)], 5.0, hi, .42), ([(20, -92), (-10, -86), (-34, -90)], 4.4, hi, .42), ([(60, -122), (54, -104), (52, -92)], 4.2, hi, .30), ([(-20, -50), (4, -49), (24, -48)], 3.6, h[0], .45), ([(42, -40), (43, -30)], 2.0, hi, .5), ([(-57, -42), (-60, -32)], 2.2, hi, .5)): M(curva(t(P), 6), max(1, r * k), col, z - .1, a=al, t=.8)
    [(lambda e_: (s.lay(e_, tum(e_, f"{h[0]} {h[1]} {h[min(2, len(h) - 1)]}"), dt=1)))(ply(P)) for P in ([(78, -144), (79, -156), (84, -164), (88, -154), (88, -145)], [(86, -145), (89, -157), (95, -163), (97, -153), (94, -143)])]; M(t([(90.5, -147), (93, -157)]), max(.8, 1.7 * k), h[0], z + .1, a=.7, t=.5)
    CR = curva(t([(32, -104), (48, -119), (66, -139), (82, -149)]), 9); n = len(CR)          # 鬃毛，一绺一绺搭到这边来
    for i in range(22): p = CR[int(i / 21 * (n - 1))]; d_ = np.array([-(6 + g.uniform(0, 5)) * f, 15 + g.uniform(-3, 7)]) * k; M(curva([tuple(p + [0, -1.4 * k]), tuple(p + d_ * [1.0, .45] + [-2.0 * f * k, 0]), tuple(p + d_)], 5), max(1, g.uniform(1.8, 2.9) * k), (mane, mane, h[1], hi)[int(g.integers(4)) if i % 3 else 0], z + .1 + .004 * i, a=.95, t=.6)
    [M(curva(t([(84, -148), (93 + i * 1.4, -143), (97 + i * 2.2, -132 + i * 1.4)]), 5), max(.9, 2.0 * k), (mane, h[1])[i % 2], z + .3, t=.6) for i in range(4)]
    M(curva(t([(97, -128.5), (100.4, -130.6), (103.6, -127.6)]), 4), max(.9, 1.7 * k), "120a0c", z + .4, t=.3); M(t([(100, -128), (101.4, -127.6)]), max(1, 2.6 * k), "1a1012", z + .39); M(curva(t([(95.5, -132), (100.5, -134), (105, -130.5)]), 4), max(.7, 1.1 * k), h[0], z + .4, a=.7, t=.5); M(curva(t([(116.4, -97.4), (118.6, -96.6), (118.4, -94)]), 4), max(.9, 1.9 * k), "1a0e12", z + .4, t=.4); M(curva(t([(108, -92), (113, -92.6), (118, -91.4)]), 4), max(.7, 1.1 * k), h[0], z + .4, a=.8, t=.5); M(curva(t([(92, -117), (90, -109), (97, -103)]), 5), max(.8, 1.4 * k), h[0], z + .4, a=.5, t=.7); M(curva(t([(103, -121), (110, -110), (115, -102)]), 5), max(.9, 2.2 * k), hi, z + .35, a=.6, t=.7)
    if frenum: [M(curva(t(P), 5), max(.9, 1.9 * k), frenum, z + .5, t=.1) for P in ([(105, -90.5), (109, -100), (112, -106)], [(92, -143), (89, -130), (92, -112)], [(92, -112), (100, -102), (106, -95)], [(92, -137), (98, -139), (102, -136)])]; [lapillus(M, t([p])[0], max(1.2, 2.2 * k), "f0cc78", z + .6, base="5a3a14") for p in ((106.5, -95.5), (91, -122))]
    return t


def piscis(s, x, y, k, c, a=0.0, f=1, z=30, bands=None):
    """一条小鱼。"""
    ca, sa = math.cos(a), math.sin(a); t = lambda P: [(x + (u * f * ca - v * sa) * k, y + (u * f * sa + v * ca) * k) for u, v in P]; h = c.split(); tl = poly(t([(-26, 0), (-44, -16), (-38, 0), (-44, 16)]), True); s.lay(tl, h[1], dt=1); fn = poly(t([(14, -12), (-2, -22), (-20, -12)]), True); s.lay(fn, h[1], dt=1); m = poly(t([(34, 0), (24, -10), (4, -15), (-18, -8), (-30, 0), (-18, 9), (4, 14), (24, 9)]), True); s.lay(m, tum(m, c), dt=1); bands and [s.M(t([(u, -12 + abs(u) * .2), (u - 2, 11 - abs(u) * .2)]), 2.2 * k, bands, z, t=.3) for u in (12, -2, -14)]; s.M(t([(24, -3), (24.5, -3)]), 2.6 * k, "fff8e0", z + 1); s.M(t([(24.6, -3), (25, -3)]), 1.4 * k, "0a0a14", z + 2)


# 写字用的字体。先找仓库根目录 fonts/ 里放的 <名字>.ttf/.otf/.ttc，再找系统里的；这一样没有就退到同类里有的那份
_FD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fonts"); _MA = "/System/Library/AssetsV2/com_apple_MobileAsset_Font8/*/AssetData/"; _SP = "/System/Library/Fonts/Supplemental/"
_CN = [_SP + "Songti.ttc", "/usr/share/fonts/**/NotoSerifCJK-Regular.ttc", "/usr/share/fonts/**/NotoSansCJK-Regular.ttc", "/usr/share/fonts/**/wqy*.ttc"]; _LA = [_SP + "Bradley Hand Bold.ttf", _SP + "SnellRoundhand.ttc", "/usr/share/fonts/**/*Italic*.ttf", "/usr/share/fonts/**/DejaVuSerif.ttf"]
_FS = {"li": [_MA + "Libian.ttc"] + _CN, "kai": [_MA + "Kaiti.ttc"] + _CN, "xing": [_MA + "Xingkai.ttc", _MA + "Kaiti.ttc"] + _CN, "song": _CN, "hand": _LA, "snell": [_SP + "SnellRoundhand.ttc"] + _LA}


class _Fnt(dict):
    def __missing__(s, k):
        import glob
        for q in [os.path.join(_FD, k + e) for e in (".ttf", ".otf", ".ttc")] + _FS.get(k, _CN):
            r = sorted(glob.glob(q, recursive=True))
            if r: s[k] = r[0]; return r[0]
        raise FileNotFoundError(f"写「{k}」这种字要一份字体：放一个 {k}.ttf 到仓库根目录的 fonts/ 里")


FNT = _Fnt()
_GL = {}


def _tenue(a):
    """削成一根线 (Zhang–Suen)。"""
    a = np.pad(a.astype(np.uint8), 1)
    while True:
        ch = 0
        for st in (0, 1):
            P = [np.roll(a, (-dy, -dx), (0, 1)) for dy, dx in ((-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1))]; B = sum(P); A = sum(((P[i] == 0) & (P[(i + 1) % 8] == 1)).astype(np.uint8) for i in range(8)); c1, c2 = (P[0] * P[2] * P[4], P[2] * P[4] * P[6]) if st == 0 else (P[0] * P[2] * P[6], P[0] * P[4] * P[6]); k = (a == 1) & (B >= 2) & (B <= 6) & (A == 1) & (c1 == 0) & (c2 == 0); ch += int(k.sum()); a[k] = 0
        if not ch: return a[1:-1, 1:-1]


def _signum(ch, font):
    """一个字拆成几笔：[(点, 半宽)]，都照字高 1 量。"""
    if (ch, font) in _GL: return _GL[ch, font]
    from PIL import ImageFont
    q = 128; im = Image.new("L", (q * 2, int(q * 1.6))); ImageDraw.Draw(im).text((q // 4, q // 6), ch, font=ImageFont.truetype(FNT[font], q), fill=255); a = np.asarray(im) > 110; d = ndi.distance_transform_edt(a); k = _tenue(a); S = {(int(x), int(y)) for y, x in zip(*np.nonzero(k))}; out = []; nb = lambda p: [(p[0] + i, p[1] + j) for i in (-1, 0, 1) for j in (-1, 0, 1) if (i or j) and (p[0] + i, p[1] + j) in S]
    while S:
        e = [p for p in S if len(nb(p)) == 1]; p = min(e or S, key=lambda p: p[0] + p[1] * .6); P = [p]; S.discard(p); v = None
        while True:
            n = nb(P[-1])
            if not n: break
            if len(P) > 4: v = np.subtract(P[-1], P[-5])
            p = n[0] if v is None else max(n, key=lambda r: float(np.dot(np.subtract(r, P[-1]), v)) / math.hypot(*np.subtract(r, P[-1])))
            if v is not None and np.dot(np.subtract(p, P[-1]), v) < 0: break
            P.append(p); S.discard(p)
        if len(P) > 5: Q = np.array(P, float); r = np.median([d[y, x] for x, y in P]); out.append((np.stack([(Q[:, 0] - q // 4) / q, (Q[:, 1] - q // 6) / q], 1)[np.unique(np.linspace(0, len(Q) - 1, max(2, min(9, len(Q) // 5))).astype(int))], r / q))
    _GL[ch, font] = (out, float(ImageDraw.Draw(im).textlength(ch, font=ImageFont.truetype(FNT[font], q))) / q); return _GL[ch, font]


def scriptum(s, txt, x, y, h, c, font="xing", z=50, wt=1.0, gap=.04, f=None, a=1.0, cen=False, top=False, vert=False, lim=0.9):
    """写字，中文英文都行：一笔一笔照字骨落。(x, y) 左上角，h 字高；f 把 (u, v) 搬到画布上。"""
    G = [_signum(ch, font) for ch in txt]; X, Y = x - (cen * sum(w + gap for _, w in G) * h / 2 if not vert else 0), y
    for g_, w in G:
        for P, r in g_: Q = np.stack([X + P[:, 0] * h, Y + P[:, 1] * h], 1); Q = f(Q) if f else Q; s.M(Q, max(lim, r * wt * (h if f is None else np.hypot(*(np.ptp(Q, 0))) / max(1e-6, np.hypot(*np.ptp(P, 0))))), c, z, a=a, t=.25, top=top)
        if vert: Y += h * 1.02
        else: X += (w + gap) * h


sors = lambda i, k=1.0: np.modf(np.abs(np.sin(np.asarray(i, np.float64) * 12.9898 * k + 4.1414 * k) * 43758.5453))[0].astype(np.float32)            # 每个整数一个 0–1 的随机数


def rosa(s, x, y, r, c, z=40, cor=None):
    """一朵层层裹起来的老玫瑰：外面大瓣往外翻，边上让光照着，越往里越小越深。"""
    g = np.random.default_rng(int(x * 3 + y)); m = ell(x, y, r * .96, r * .92); s.umbra(m, r * .08, r * .13, r * .14, .42); s.lay(m, c.split()[0], dt=.9)
    for j, (ro, ri, n) in enumerate(((1.0, .46, 6), (.84, .36, 6), (.66, .24, 5), (.48, .13, 4), (.32, .02, 3))):
        for i in range(n):
            q0 = 2 * math.pi * (i + .5 * (j % 2)) / n + g.normal(0, .10); hw = math.pi / n * 1.34; T = np.linspace(-1, 1, 15); w1, w2 = g.uniform(0, 6), g.uniform(.02, .05)
            e = ro * (1 - .20 * np.abs(T) ** 3.2 + w2 * np.sin(T * 5 + w1)) * g.uniform(.95, 1.04); O = [(x + math.cos(q0 + t * hw) * r * k, y + math.sin(q0 + t * hw) * r * k * .95) for t, k in zip(T, e)]; I = [(x + math.cos(q0 + t * hw * .8) * r * ri, y + math.sin(q0 + t * hw * .8) * r * ri * .95) for t in T[::-3]]
            q = poly(O + I, True); s.umbra(q, r * .015, r * .04, r * .055, .40); X, Y = q.xy(); d = np.hypot(X - x, (Y - y) / .95) / r; an = np.arctan2(Y - y, X - x); lit = np.clip((d - ri) / (ro - ri), 0, 1)
            s.lay(q, grada(c, np.clip(.16 + .66 * lit ** 1.25 - .17 * np.cos(an - .80) * (1.15 - .18 * j) - .03 * j + .035 * noi(X, Y, 5), 0, 1)), dt=1, th=an + math.pi / 2); s.M(np.array(O)[1:-1], r * .030, c.split()[-1], z + j * .2, a=.75, t=.7)
    s.M(curva([(x - r * .10, y + r * .02), (x - r * .02, y - r * .10), (x + r * .09, y - r * .02), (x + r * .02, y + r * .07), (x - r * .03, y)], 4), r * .045, cor or c.split()[0], z + 2, t=.4)


def iris(s, x, y, k, z=40):
    """一枝鸢尾：三瓣立着，三瓣垂着，垂瓣上一道黄须。"""
    t = lambda P: np.array([(x + a * k, y + b * k) for a, b in P]); UP, DN = "28307c 5a6cc8 a4b4f2 eef2ff", "1a1c5c 3a46a8 7484dc c4d0fa"
    for P, c, V in (([(-6, 2), (-34, -18), (-66, -50), (-78, -88), (-60, -106), (-36, -92), (-16, -48)], UP, [[(-12, -8), (-40, -46), (-60, -90)], [(-10, -12), (-32, -52), (-46, -92)]]), ([(6, 2), (34, -18), (66, -50), (78, -88), (60, -106), (36, -92), (16, -48)], UP, [[(12, -8), (40, -46), (60, -90)], [(10, -12), (32, -52), (46, -92)]]), ([(0, 6), (-26, -20), (-38, -62), (-26, -100), (-8, -112), (0, -104), (10, -114), (28, -98), (38, -60), (26, -20)], UP, [[(0, -4), (0, -92)], [(-6, -8), (-18, -84)], [(6, -8), (18, -84)]]),
                    ([(0, 0), (-32, -14), (-72, -4), (-104, 30), (-112, 66), (-92, 84), (-70, 66), (-44, 36), (-14, 18)], DN, [[(-24, 2), (-64, 14), (-92, 52)], [(-26, 8), (-58, 26), (-82, 62)]]), ([(0, 0), (32, -14), (72, -4), (104, 30), (112, 66), (92, 84), (70, 66), (44, 36), (14, 18)], DN, [[(24, 2), (64, 14), (92, 52)], [(26, 8), (58, 26), (82, 62)]]), ([(-14, 2), (14, 2), (34, 36), (42, 78), (26, 108), (4, 118), (-22, 110), (-42, 80), (-34, 36)], DN, [[(0, 20), (0, 98)], [(-10, 26), (-20, 88)], [(10, 26), (20, 88)]])):
        m = poly(t(P), True); s.umbra(m, 3 * k, 6 * k, 6 * k, .36); s.lay(m, tum(m, c, bump=2 * k, bs=(6 * k, 14 * k)), dt=1); [s.M(curva(t(v), 5), 1.7 * k, c.split()[0], z, a=.75, t=.7) for v in V]
    for P in ([(0, 6), (0, 46)], [(-10, 2), (-46, 12)], [(10, 2), (46, 12)]): s.M(t(P), 8 * k, "e89a24", z + 1, t=.5); s.M(t(P) + [0, -1.4 * k], 3.4 * k, "fff0a0", z + 1.2, t=.6)


def volutum(s, x, y, r, a0=0.0, turn=1.35, f=1, w=5.0, c="e8b850", hi="fff0b0", z=42):
    """一道卷草：从外往里卷，f 朝哪边卷。金的，上头压一道亮。"""
    P = np.array([(x + math.cos(a0 + f * q * 2 * math.pi * turn) * r * (1 - q) ** .8, y + math.sin(a0 + f * q * 2 * math.pi * turn) * r * (1 - q) ** .8) for q in np.linspace(0, .93, int(30 + r * 2.4))]); s.M(P, w, c, z, t=.35); s.M(P + [-.16 * w, -.30 * w], w * .34, hi, z + .3, a=.9, t=.5); return P


AU = "4a2a10 a8742c ecc060 fff0c0"


def listellum(s, P, w=8, z=42, c="c8902c", hi="fff0b0", lo="6a3c10", n=30, smooth=True):
    """一道镀金的线脚：底下一线暗，中间金，上头压一道亮。"""
    Q = np.asarray(curva(P, n) if smooth and len(P) > 2 else resample(np.asarray(P, float), 6.0), float); s.M(Q + [.10 * w, .26 * w], w * 1.06, lo, z - .4, a=.75, t=.05); s.M(Q, w, c, z, t=.05); s.M(Q + [-.06 * w, -.28 * w], w * .34, hi, z + .4, a=.9, t=.2); return Q


def folium_auri(s, x, y, a, l, w=.22, r=AU, bend=0.0):
    """一片镀金的叶子，从 (x, y) 朝 a 那边长出去。"""
    d = np.array([math.cos(a), math.sin(a)]); n = np.array([-d[1], d[0]]); p = np.array([x, y], float); q = poly([p, p + d * l * .30 + n * l * w, p + d * l * .70 + n * l * (w * .72 + bend), p + d * l + n * l * bend * 2, p + d * l * .70 - n * l * (w * .50 - bend), p + d * l * .30 - n * l * w * .85], True); s.umbra(q, l * .03, l * .06, l * .06, .35); s.lay(q, tum(q, r), dt=1); return q


def crista(s, x, y, k=1.0, c="4a0c24 b03a58 e88a9c ffd4d4 fff4ee", z=44, r=17, au=AU, v=("c8902c", "fff0b0"), up=1, wide=1.0):
    """椅背、柜子、画框顶上那一朵：中间一朵小玫瑰，两边叶子，外头一对卷草。up=-1 朝下。"""
    for sg in (-1, 1):
        for a, l in ((.18, 58 * wide), (-.42, 50 * wide), (-.98, 38)): folium_auri(s, x + sg * 7 * k, y, math.atan2(math.sin(a) * up, math.cos(a) * sg), l * k, .20, au, .05 * sg * up)
        volutum(s, x + sg * 66 * k * wide, y + 3 * k * up, 19 * k, math.pi if sg > 0 else 0, 1.45, sg * up, 5.4 * k, *v, z)
    rosa(s, x, y - 3 * k * up, r * k, c, z=z + 1) if c else (lambda m: s.lay(m, tum(m, au), dt=1))(ell(x, y - 2 * k * up, r * .8 * k))


def angulus(s, x, y, k, fx, fy, z=44, v=("c8902c", "fff0b0"), au=AU):
    """框子的一个角：两道往里卷的草，一片叶子。fx fy 朝框里那边是正。"""
    folium_auri(s, x - fx * 5 * k, y - fy * 5 * k, math.atan2(fy, fx), 30 * k, .30, au); volutum(s, x + fx * 25 * k, y - fy * 1 * k, 10 * k, math.pi if fx > 0 else 0, 1.2, fx * fy, 3.4 * k, *v, z); volutum(s, x - fx * 1 * k, y + fy * 25 * k, 10 * k, -math.pi / 2 if fy > 0 else math.pi / 2, 1.2, -fx * fy, 3.4 * k, *v, z)


def pes(s, x, y0, y1, f=1, w=15, r=AU):
    """弯腿：膝盖往外鼓，脚踝收细，脚尖往外卷。"""
    h = y1 - y0; s.tub([(x, y0), (x + .14 * h * f, y0 + .24 * h), (x + .06 * h * f, y0 + .58 * h), (x - .04 * h * f, y0 + .80 * h), (x + .16 * h * f, y1)], [w, w * .92, w * .52, w * .40, w * .62], r, dt=.95)


def libri(u, n, v, cols, o=0.0):
    """一格书架：u 0–1 横着放 n 本，v 0 顶 – 1 底；回来 (颜色, 书在不在)。"""
    i = np.floor(u * n); f = u * n - i; h = .08 + .26 * sors(i + o); C = np.stack([rgb(c) for c in cols])[(sors(i + o, 1.7) * len(cols) * .999).astype(int)]; sh = .55 + .6 * np.sin(np.clip(f, 0, 1) * math.pi) ** .6; bd = (np.abs((v - h) / (1 - h) - .18) < .035) | (np.abs((v - h) / (1 - h) - .80) < .030); C = C * sh[..., None]; C = np.where((bd & (sors(i + o, 2.3) > .4))[..., None], rgb("d8b060") * sh[..., None], C); return C, v > h


def squama(s, p, t, r, z, g, tint=("f0a8a4", "f8e8a0"), n=.13):
    """一片鳞：颜色照身上那一点取，梢上一道深的弧，迎光一道亮。t 是梢朝哪边。"""
    x, y = int(np.clip(p[0], 0, W - 1)), int(np.clip(p[1], 0, H - 1)); c = np.clip(s.T[y, x], 0, 255) * g.uniform(.90, 1.10); f = g.random(); c = c * .84 + rgb(tint[0]) * .16 if f < n else c * .86 + rgb(tint[1]) * .14 if f > 1 - n else c; m = np.array([-t[1], t[0]]); s.M([p - t * r * .55, p + t * r * .42], r * .80, np.clip(c, 0, 255), z, t=.05); E = np.array([p + t * r * .96 * math.cos(v) + m * r * .98 * math.sin(v) for v in np.linspace(-1.35, 1.35, 9)]); s.M(E, max(1.3, r * .13), np.clip(c * .44, 0, 255), z + .001, a=.85, t=.15); L_ = E[:5] if (E[1] - p) @ np.array([-.6, -.7]) > (E[7] - p) @ np.array([-.6, -.7]) else E[4:]; s.M(L_ - t * r * .20, max(1.0, r * .09), np.clip(c * .45 + rgb("fffbe0") * .55, 0, 255), z + .002, a=.75, t=.4)


def squamae_tub(s, P, R, r0, r1, z, g, sgn=1, w0=-.92, w1=.92, a0=0.0, a1=1.0):
    """顺着一根圆的 (脖子、尾巴、腿) 铺鳞。r0 r1 是两头鳞的大小；sgn=1 梢朝 P 的末尾，-1 朝开头。"""
    Q = curva(P, 5); T, N = nrm(Q); L = alen(Q); l, i = a0 * L[-1] + 6, 0
    while l < a1 * L[-1] - 4:
        f = l / L[-1]; j = min(len(Q) - 2, int(np.searchsorted(L, l))); R0 = np.interp(f, np.linspace(0, 1, len(R)), R); r = r0 + (r1 - r0) * f; n = max(2, int(math.pi * R0 / (r * 1.9)))
        for k in range(n + 1):
            th = (k + .5 * (i % 2)) / n
            if th > 1: continue
            w = -math.cos(math.pi * th); w0 < w < w1 and squama(s, Q[j] + N[j] * R0 * w * .95, T[j] * sgn, r * (.55 + .45 * math.sin(math.pi * th)), z + (.5 * f if sgn < 0 else .5 * (1 - f)), g)
        l += r; i += 1


def squamae(s, m, r, z, g, minus=None, sway=.12):
    """在 m 这一块上铺鳞，梢往下，从底下往上叠。"""
    A = m.grow(-7).full(); B = minus.full() if minus is not None else np.zeros((H, W)); y0, y1 = max(0, m.y), min(H - 1, m.y + m.a.shape[0])
    for i, y in enumerate(np.arange(y1, y0, -r * 1.02)):
        for x in np.arange(m.x + (i % 2) * r * .92, m.x + m.a.shape[1], r * 1.84):
            a, b = int(np.clip(x, 0, W - 1)), int(np.clip(y, 0, H - 1))
            if A[b, a] > .5 and B[b, a] < .3: q = 1.57 + sway * math.sin(x / 90); squama(s, np.array([x, y + 3 * math.sin(x / 40)]), np.array([math.cos(q), math.sin(q)]), r, z + .5 * (y1 - y) / (y1 - y0 + 1), g)


def plumae(s, m, d, r, z, g, edge="f0dcb0", minus=None, pale=.6, core=.8):
    """在 m 这一块上一片一片铺羽毛，从尾往头叠：芯子深，边上浅。d 是羽毛梢朝哪边；edge 边的颜色，pale 边有多浅，core 芯子有多深。"""
    d = np.array(d, float) / np.hypot(*d); n = np.array([-d[1], d[0]]); A = m.grow(-r * .45).full() > .5; B = minus.full() > .3 if minus is not None else np.zeros((H, W), bool); X, Y = m.xy(); u, v = X * d[0] + Y * d[1], X * n[0] + Y * n[1]; o = m.a > .5; u0, u1, v0, v1 = u[o].min(), u[o].max(), v[o].min(), v[o].max()
    for i, a in enumerate(np.arange(u1, u0, -r * .95)):
        for b in np.arange(v0 + (i % 2) * r * .85, v1, r * 1.7):
            p = d * a + n * b + g.normal(0, r * .06, 2); x, y = int(np.clip(p[0], 0, W - 1)), int(np.clip(p[1], 0, H - 1))
            if not A[y, x] or B[y, x]: continue
            c = np.clip(s.T[y, x], 0, 255) * g.uniform(.88, 1.12); zz = z + .8 * i / 60; s.M([p - d * r * .6, p + d * r * .45], r * .80, np.clip(c, 0, 255), zz, t=.05); core and s.M([p - d * r * .4, p + d * r * .40], r * .34, np.clip(c * .50, 0, 255), zz + .001, a=core, t=.4)
            E = np.array([p + d * r * .95 * math.cos(w) + n * r * .92 * math.sin(w) for w in np.linspace(-1.25, 1.25, 8)]); s.M(E, max(1.1, r * .15), np.clip(c * (1 - pale) + rgb(edge) * pale * (c.mean() / 150 + .25), 0, 255), zz + .002, a=.85, t=.35)


def remex(s, P, r, c, z, edge="f0e8dc", lo="1c1418"):
    """一根长的飞羽、尾羽：底下一道深的，身子，边上一道浅的。"""
    q = curva(P, 4); T, N = nrm(q); s.M(q + [0, r * .42], r * 1.24, lo, z, t=.35); s.M(q, r, c, z + .002, t=.35); s.M(q[::2] + N[::2] * r * .62 * (1 if N[len(N) // 2][1] < 0 else -1), max(.9, r * .24), edge, z + .004, a=.85, t=.4)


def manus(s, o, a, k, sk, f=1, curl=0.0, z=44, pansa=0.0):
    """一只手，指头朝 a。curl 指头弯几分，pansa 指头张开几分。"""
    ca, sa = math.cos(a), math.sin(a); h = lambda P: [(o[0] + (u * ca - v * f * sa) * k, o[1] + (u * sa + v * f * ca) * k) for u, v in P]; pl = poly(h([(-8, -22), (30, -36), (82, -42), (96, -20), (98, 8), (90, 34), (60, 40), (20, 30), (-8, 22)]), True); s.lay(pl, tum(pl, sk, flat=.8), dt=1)
    for (u0, v0), l, r in (((92, -34), 58, 9), ((96, -14), 74, 10), ((98, 7), 78, 10.4), ((92, 27), 68, 10)): s.tub(h([(u0, v0), (u0 + l * .45, v0 * (1 - .15 * curl + .45 * pansa) + 10 * curl), (u0 + l * (1 - .55 * curl), v0 * (1 - .3 * curl + 1.05 * pansa) + 26 * curl)]), [r * k, r * .92 * k, r * .74 * k], sk, dt=1)
    s.tub(h([(28, 32), (62, 58 + 12 * pansa), (92, 60 - 8 * curl + 26 * pansa)]), [13 * k, 11 * k, 8 * k], sk, dt=1)


def planta(s, o, a, k, sk, f=1):
    """一只绷着的光脚，脚尖朝 a，o 是脚踝。f 翻个面。"""
    ca, sa = math.cos(a), math.sin(a); h = lambda P: [(o[0] + (u * ca - v * f * sa) * k, o[1] + (u * sa + v * f * ca) * k) for u, v in P]; m = poly(h([(-16, -15), (-22, 6), (-16, 26), (0, 30), (22, 20), (56, 12), (92, 13), (116, 6), (122, -3), (108, -11), (70, -15), (30, -20), (4, -18)]), True); s.lay(m, tum(m, sk, flat=.85), dt=1); [s.M(h([(100 + 2 * i, -6 + 4.6 * i), (117 - 1.5 * i, -5 + 4.8 * i)]), max(.8, 2.0 * k), sk.split()[0], 44, a=.75, t=.4) for i in range(4)]


def abies(s, x, y, h, c=("0c1a28", "1c3444", "2e4e58", "4a6e70"), snow=("ffffff", "dfeaf6", "b8cce4"), z=8, g=None, nix=.62):
    """一棵雪压着的冷杉，树根在 (x, y)，高 h。枝子长短不齐，往下垂；雪一团一团压在枝子上，nix 压着几分。"""
    g = g or np.random.default_rng(int(x * 7 + h)); M = s.M; n = int(8 + h / 24); W_ = lambda f: h * .215 * (1 - f) ** .82 + h * .012; top = y - h
    s.lay(poly([(x - h * .017, y + 2), (x - h * .011, y - h * .2), (x + h * .011, y - h * .2), (x + h * .017, y + 2)]), "2a1c1c", dt=.95); sl = poly(np.vstack([[(x, top)], [(x + W_(f) * (.62 + .20 * (i % 2)), y - h * (.07 + .93 * (1 - 0) * f)) for i, f in enumerate(np.linspace(.97, .0, n * 2))], [(x - W_(f) * (.62 + .20 * (i % 2)), y - h * (.07 + .93 * f)) for i, f in enumerate(np.linspace(.0, .97, n * 2))]])); s.lay(sl, lambda X, Y: grada(f"{c[0]} {c[1]}", np.clip(.7 - (X - x) / (h * .3), 0, 1)), dt=.8)
    for j in range(n):
        f = j / (n - .4); yy = y - h * (.075 + .915 * f); w = W_(f); zz = z + f
        for sg in (-1, 1):
            for k in range(3):
                u = g.uniform(.62, 1.10) * (1 - .10 * k); dr = h * (.030 + .022 * u) * g.uniform(.8, 1.25); y0 = yy - h * .012 * k; P = np.array([(x + sg * w * .04, y0 - h * .020), (x + sg * w * u * .52, y0 + dr * .38), (x + sg * w * u * .88, y0 + dr), (x + sg * w * u, y0 + dr * .86)]); q = curva(P, 5); lit = 1 if sg < 0 else 0; M(q, h * .0135 + .7, c[min(3, 1 + lit + (k == 0) * int(g.random() < .5))], zz + .004 * k, t=.7)
                for _ in range(int(2 + w / 16)): i = min(len(q) - 1, int(g.uniform(.15, 1) * len(q))); l = h * g.uniform(.014, .034); M([q[i], q[i] + np.array([sg * l * .35, l])], max(.8, h * .0048), c[int(g.integers(0, 3)) + (lit and g.random() < .5)], zz + .006, t=.7)
                if g.random() < nix:
                    a, b = g.uniform(.10, .45), g.uniform(.55, 1.0); I = q[int(a * (len(q) - 1)):int(b * (len(q) - 1)) + 1]
                    if len(I) > 2: r_ = (h * .0115 + .5) * g.uniform(.65, 1.25); M(I + [0, r_ * .55], r_ * 1.05, snow[2], zz + .010, t=.45); M(I - [0, r_ * .35], r_, snow[0] if lit or g.random() < .3 else snow[1], zz + .012, t=.45)
        for k in range(int(1 + w / 26)):                       # 朝着我们垂下来的几枝
            a = g.uniform(-.55, .55); p = np.array([x + w * a, yy + h * .010]); M([p, p + np.array([w * a * .22, h * .030]), p + np.array([w * a * .32, h * .046])], h * .0125 + .5, c[1 + int(g.integers(0, 2)) + (a < 0)], zz + .02, t=.65); g.random() < nix and M([p + [-h * .010, -h * .004], p + [w * a * .16, h * .012], p + [h * .010, h * .014]], (h * .0105 + .5) * g.uniform(.7, 1.2), snow[0] if a < .1 else snow[1], zz + .024, t=.4)
    M([(x, top + h * .055), (x, top + h * .012), (x, top - h * .012)], h * .0085 + .5, c[1], z + 1.2, t=.8); M([(x - h * .006, top + h * .040), (x, top + h * .010)], h * .009 + .5, snow[0], z + 1.21, t=.6)


def pinea(s, x, y, r, g=None, z=22):
    """一片松针：一把一把往上张着，底下暗，尖上亮。r 半宽。"""
    g = g or np.random.default_rng(int(x * 3 + y)); M = s.M
    q = poly([(x + r * (1 + .09 * math.sin(5 * a_ + x) + g.uniform(-.05, .05)) * math.cos(a_), y + r * .30 * (1 + .12 * math.sin(4 * a_ + y) + g.uniform(-.06, .06)) * math.sin(a_)) for a_ in np.linspace(0, 2 * math.pi, 30)[:-1]], True); s.umbra(q, 6, 14, 12, .22, "4a5a50"); s.lay(q, tum(q, "122c2c 20483e 34684e"), dt=.6, a=.95); C_ = [(x + r * g.uniform(-1.0, 1.0) * .96, y + r * .27 * v_) for v_ in g.uniform(-1, 1, int(r * .62))]
    for k_, (a_, b_) in enumerate(sorted(C_, key=lambda p: p[1])):
        h_ = np.clip((b_ - y) / (r * .27), -1, 1); lt = -h_ * .5 + .5 + g.normal(0, .12)
        for w_ in np.linspace(-1.32, 1.32, 9): d_ = -math.pi / 2 + w_ + g.normal(0, .07); l = g.uniform(17, 29) * (1 - .16 * abs(w_)); e_ = (a_ + math.cos(d_) * l, b_ + math.sin(d_) * l * .86); c_ = ("16342f", "23503f", "3c7452", "6a9c62", "a8c87c")[int(np.clip(lt * 3.6 + .3, 0, 4))]; M([(a_, b_ + 2), ((a_ + e_[0]) / 2 + g.normal(0, .8), (b_ + e_[1]) / 2), e_], g.uniform(1.1, 1.7), "16342f" if lt < .35 else "2f6048", z + .02 * k_, c2=c_, t=.6)


def facies(s, x, y, h, rot=0.0, skin="a8684c e0a884 fbdcbc fff0dc", hair="0e0c14 2a2028 5a484c", z=47, lip="9a4038", capil="nodus", barba=True, cor="6a4210 b8842c ecc468 fff0c0", retro=True):
    """一张正脸，低着头闭着眼。(x, y) 头的正中，h 从头顶到下巴。capil nodus 顶上一个髻、cor 是冠的颜色；longa 直发齐刘海垂下来。barba 两撇一缕。retro=False 后头那片长发不画，身子先画好了的时候用。回来的函数把头上一点落到画布上。"""
    M = s.M; F = lambda P: [(x + (a_ * math.cos(rot) - c_ * math.sin(rot)) * h, y + (a_ * math.sin(rot) + c_ * math.cos(rot)) * h) for a_, c_ in P]; ply = lambda P: poly(P, True); sk, hr = skin.split(), hair.split(); w = h / 92
    if capil == "longa" and not retro: pass
    elif capil == "longa": b_ = ply(F([(-.40, -.10), (-.34, -.44), (0, -.56), (.34, -.44), (.40, -.10), (.43, .40), (.40, .98), (.20, 1.02), (-.20, 1.02), (-.40, .98), (-.43, .40)])); s.lay(b_, tum(b_, hair), dt=1); [M(curva(F([(sg * (.24 + .06 * i_), .10), (sg * (.27 + .055 * i_), .5), (sg * (.23 + .06 * i_), .98)]), 7), 1.5 * w, hr[-1] if i_ % 2 else hr[0], z - 1, a=.6, t=.5) for sg in (-1, 1) for i_ in range(3)]
    else: b_ = ply(F([(-.36, .08), (-.40, -.20), (-.26, -.46), (0, -.54), (.26, -.46), (.40, -.20), (.36, .08), (.2, .2), (-.2, .2)])); s.lay(b_, tum(b_, hair), dt=1); [(lambda e_: s.lay(e_, tum(e_, skin), dt=1))(ell(*F([(sg * .335, .06)])[0], .050 * h, .092 * h, sg * .1 + rot)) for sg in (-1, 1)]
    fc = ply(F([(-.30, -.18), (-.318, .04), (-.275, .24), (-.17, .39), (0, .455), (.17, .39), (.275, .24), (.318, .04), (.30, -.18), (.18, -.37), (0, -.41), (-.18, -.37)])); s.umbra(fc, 2, 5, 5, .3); s.lay(fc, tum(fc, skin), dt=1); [s.velo(ell(*F([(sg * .19, .19)])[0], .10 * h, .075 * h).blur(4 * w) & fc, "f08a86", .30) for sg in (-1, 1)]; s.velo(ply(F([(.02, -.06), (.10, .04), (.07, .20), (.02, .22)])).blur(2) & fc, sk[0], .30)
    if capil == "longa": t_ = ply(F([(-.365, .30), (-.40, -.16), (-.27, -.46), (0, -.575), (.27, -.46), (.40, -.16), (.365, .30), (.315, .28), (.305, -.06), (.27, -.125), (.09, -.105), (-.09, -.105), (-.27, -.125), (-.305, -.06), (-.315, .28)])); s.lay(t_, tum(t_, hair), dt=1); [M(curva(F([(-.24 + .08 * i_, -.125), (-.20 + .066 * i_, -.34), (-.06 + .02 * i_, -.52)]), 6), 1.4 * w, hr[-1] if i_ % 2 else hr[0], z, a=.55, t=.5) for i_ in range(7)]
    else:
        t_ = ply(F([(-.335, .02), (-.365, -.20), (-.25, -.45), (0, -.555), (.25, -.45), (.365, -.20), (.335, .02), (.295, -.13), (.21, -.27), (.07, -.335), (0, -.30), (-.07, -.335), (-.21, -.27), (-.295, -.13)])); s.lay(t_, tum(t_, hair), dt=1); [M(curva(F(P_), 5), 1.6 * w, hr[-1], z, a=.6, t=.5) for P_ in ([(-.05, -.34), (-.10, -.44), (-.04, -.53)], [(.08, -.35), (.12, -.44), (.05, -.53)], [(-.24, -.26), (-.24, -.38), (-.10, -.50)], [(.25, -.25), (.24, -.38), (.10, -.50)])]
        bn = ell(*F([(0, -.64)])[0], .15 * h, .13 * h); s.lay(bn, tum(bn, hair), dt=1)
        if cor: cw = ply(F([(-.12, -.55), (-.13, -.66), (0, -.74), (.13, -.66), (.12, -.55), (0, -.52)])); s.umbra(cw, 1, 3, 3, .4); s.lay(cw, tum(cw, cor), dt=1); M(F([(-.27, -.645), (.27, -.615)]), 2.4 * w, "f8f0dc", z + 1, t=.1); [M(F([(-.06 + .06 * i_, -.56), (-.05 + .05 * i_, -.70)]), 1.1 * w, cor.split()[0], z + 1, t=.2) for i_ in range(3)]
    for sg in (-1, 1): M(curva(F([(sg * .065, -.045), (sg * .15, -.088), (sg * .245, -.050)]), 6), 2.0 * w, hr[1], z, a=.9, t=.5); M(curva(F([(sg * .070, .048), (sg * .150, .086), (sg * .238, .040)]), 6), 2.2 * w, "2a1820", z, t=.3); [M(F([(sg * (.13 + .035 * i_), .080 - .006 * i_), (sg * (.135 + .043 * i_), .110 - .008 * i_)]), .9 * w, "2a1820", z, t=.6) for i_ in range(3)]
    M(curva(F([(.030, .03), (.044, .13), (.030, .185)]), 5), 1.5 * w, "b0745a", z, a=.8, t=.4); M(curva(F([(-.045, .196), (0, .216), (.048, .194)]), 5), 1.6 * w, sk[0], z, t=.4); M(curva(F([(-.012, .03), (-.014, .15)]), 4), 1.8 * w, "fff4e4", z, a=.7, t=.5); M(curva(F([(-.078, .300), (0, .312), (.078, .298)]), 5), 1.8 * w, lip, z, t=.4); M(curva(F([(-.045, .328), (0, .338), (.045, .327)]), 5), 1.8 * w, "d88074", z, a=.8, t=.4)
    if barba:
        for sg in (-1, 1): [M(curva(F([(sg * .018, .256 + .008 * i_), (sg * .085, .272 + .012 * i_), (sg * (.150 + .01 * i_), .350 + .02 * i_)]), 5), 1.3 * w, hr[1], z + .5, a=.85, t=.6) for i_ in range(2)]
        [M(curva(F([(-.045 + .022 * i_, .405), (-.040 + .021 * i_, .50), (-.022 + .012 * i_, .62 - .02 * abs(i_ - 2))]), 5), 1.4 * w, hr[1 + i_ % 2], z + .5, a=.9, t=.6) for i_ in range(5)]
    return F


_TERRAE = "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"          # 陆地，半度一格 (Natural Earth 110m，公有领域)


def orbis(s, x, y, R, la0=16.0, lo0=-88.0, tilt=-24.0, z=39, nub=1.0, L=(-.50, -.46, .73)):
    """一颗真的地球：海岸线、沙漠、林子、冰，一缕一缕的云。la0 lo0 朝着我们的那一点的纬度经度，tilt 地轴歪几度。回来的函数把纬度经度落到画布上，和它朝不朝着我们。"""
    import base64, zlib
    TE = np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(_TERRAE)), np.uint8)).reshape(360, 720).astype(np.float32); TE[208:226, 4:200] = 0; TS = ndi.gaussian_filter(TE, .7); TW = ndi.gaussian_filter(TE, 5); M = s.M; F0, L0, TL = math.radians(la0), math.radians(lo0), math.radians(tilt); g = np.random.default_rng(int(abs(la0 * 7 + lo0 * 3)) + 422); kp = R / 128
    at = lambda T, la, lo: ndi.map_coordinates(T, [np.clip((90 - la) * 2, 0, 359), np.clip((lo + 180) * 2, 0, 719)], order=1)
    def globus(a, b): a, b = np.asarray(a, float), np.asarray(b, float); u, v = a * math.cos(TL) + b * math.sin(TL), -(-a * math.sin(TL) + b * math.cos(TL)); q = np.sqrt(np.clip(1 - u * u - v * v, 0, 1)); la = np.arcsin(np.clip(v * math.cos(F0) + q * math.sin(F0), -1, 1)); lo = L0 + np.arctan2(u, q * math.cos(F0) - v * math.sin(F0)); return np.degrees(la), (np.degrees(lo) + 180) % 360 - 180, np.clip(.10 + .98 * np.clip(a * L[0] + b * L[1] + np.sqrt(np.clip(1 - a * a - b * b, 0, 1)) * L[2], 0, 1), 0, 1)
    def locus(la, lo): la, lo = math.radians(la), math.radians(lo) - L0; u = math.cos(la) * math.sin(lo); v = math.sin(la) * math.cos(F0) - math.cos(la) * math.sin(F0) * math.cos(lo); q = math.sin(la) * math.sin(F0) + math.cos(la) * math.cos(F0) * math.cos(lo); return np.array([x + R * (u * math.cos(TL) + v * math.sin(TL)), y + R * (u * math.sin(TL) - v * math.cos(TL))]), q
    def terra(r, t):
        la, lo, l = globus(r * np.cos(t), r * np.sin(t)); ld = np.clip((at(TS, la, lo) - .38) * 5, 0, 1)[..., None]; sh = np.clip(at(TW, la, lo) * 1.6, 0, 1)[..., None]; C = grada("04103a 12408c 2f7cc8 7cc0ec", l) * (1 - .35 * sh) + grada("0a2a4a 2a7a9c 6cc4cc c4f0e8", l) * .35 * sh; bl = lambda a, b, c, d: np.exp(-((la - a) / b) ** 2 - ((lo - c) / d) ** 2)
        de = bl(30, 11, -109, 11) + np.exp(-((la - 23) / 9) ** 2) * (lo > -20) * (lo < 62) + bl(38, 8, 62, 14) + bl(42, 6, 98, 18) + 1.2 * bl(33, 5, 88, 12) + bl(-25, 9, 133, 13) + np.exp(-((lo + 69) / 5) ** 2) * (la < 2) * (la > -40) + .8 * (la < -36) * (la > -56) * (lo < -50); ic = np.clip((la - 66) / 6, 0, 1) + np.clip((-la - 62) / 5, 0, 1) + ((lo > -58) & (lo < -18) & (la > 60)); no = np.clip((la - 40) / 26, 0, .7)[..., None]; de, ic = np.clip(de, 0, 1)[..., None], np.clip(ic, 0, 1)[..., None]
        K = (grada("0e2418 2a5a30 5c9048 b0cc7c", l) * (1 - no) + grada("2a2c1c 5e6a3c 9ca068 dcd8a4", l) * no) * (1 - de) + grada("3a2414 8a5a30 d0a060 f8e0a8", l) * de; K = K * (1 - ic) + grada("4a5a8a a8bcdc f0f8ff ffffff", l) * ic; return C * (1 - ld) + K * ld
    s.disc(x, y, R, R, terra, dt=.95)
    for k_ in range(int(2600 * min(1, kp ** 1.2))):          # 细笔照着海岸线再走一遍
        q, u = g.uniform(0, 2 * math.pi), math.sqrt(g.random()) * .985; c = terra(np.array([u]), np.array([q]))[0]; d = np.array([math.cos(TL + .1), math.sin(TL + .1)]) * (1 - .5 * u ** 3) * g.uniform(2.6, 4.6) * max(.42, kp); p = np.array([x + u * math.cos(q) * R, y + u * math.sin(q) * R]); M([p - d, p + d], max(.7, g.uniform(1.2, 2.0) * kp ** .6), np.clip(c * (1 + g.normal(0, .04)), 0, 255), z + .0002 * k_, t=.5)
    def nubes(la, lo, P, w, n=26, al=.8, wd=(.7, 1.7), ln=(3, 6)):
        for _ in range(int(n * nub * max(.3, min(1, kp)))):
            o1, o2 = g.normal(0, w, 2); i = int(g.integers(0, max(1, len(P) - 2))); Q = [locus(la + a + o1, lo + b + o2) for a, b in P[i:i + int(g.integers(*ln))]]; Q = [q[0] for q in Q if q[1] > .20]
            if len(Q) < 3: continue
            q = np.array(Q); m = q[len(q) // 2]; l = float(globus((m[0] - x) / R, (m[1] - y) / R)[2]); M(curva(q, 4), max(.55, g.uniform(*wd) * kp ** .7), grada("4a5a8a a8bcdc f4f8ff ffffff", np.array([l]))[0], z + .8, a=al * g.uniform(.45, 1), t=.8)
    sp = lambda r0, n=30, tw=7.6, sg=1: [(r0 * (1 - j / n) ** .8 * math.sin(sg * tw * j / n), 1.3 * r0 * (1 - j / n) ** .8 * math.cos(sg * tw * j / n)) for j in range(n)]
    for la, dl, r0 in ((45, -58, 15), (42, 44, 15), (-44, -28, 17), (-40, 54, 12), (18, 32, 6)): nubes(la, lo0 + dl, sp(r0, sg=1 if la > 0 else -1), r0 * .11, 62)
    for dl in (-72, -59, -50, -33, -24, -8, 0, 14, 30, 41, 53): nubes(6 + 2 * math.sin(dl), lo0 + dl, [(1.5 * math.sin(j * .8), j * 1.7 - 6) for j in range(8)], 1.9, 9, .8, (.8, 2.2), (3, 5))
    for la, w, n in ((-58, 3.4, 60), (60, 3.0, 26), (27, 3.4, 14), (-20, 4.0, 26)): nubes(la, 0, [(3 * math.sin(l / 11), l) for l in np.arange(lo0 - 80, lo0 + 80, 4)], w, n, .7, (.6, 1.5))
    M(arc(x, y, R + 1.5 * kp, R + 1.5 * kp, 140, 318, 40), max(.8, 2.6 * kp), "c8ecff", z + 1, a=.8, t=.9); M(arc(x, y, R + 5 * kp, R + 5 * kp, 160, 300, 40), max(1, 3.4 * kp), "6ab0f0", z - .1, a=.45, t=.9); return locus
