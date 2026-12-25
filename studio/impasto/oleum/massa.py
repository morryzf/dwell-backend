"""一块一块鼓起来的形：给一圈轮廓就有体积。石头、动物的身子、果子，凡是光滑的一整团都走这条。

    m = Massa(F, "iaspis", to=lambda p: 画布坐标)
    m.add([(x, y), ...], z=40, th=.6)                 # 一块：轮廓，垫多高，鼓几分
    m.crease([(x, y), ...], w=3, d=2.5)               # 刻一道槽；负的 d 是起一道棱
    m.close(blur=2.5)                                 # 合起来，磨圆，写进 F
笔由 ictus 落：顺着形的等高线走，走到别的块就停。
"""
from ictus import *
from scipy import sparse
from scipy.sparse.linalg import spsolve


def tumor(m, q=4):
    """一块平的轮廓鼓成什么样：圆的鼓成半球，长的鼓成一条。m 是遮罩，回来的是高 (像素)。"""
    ys, xs = np.nonzero(m); y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1; a = np.pad(m[y0:y1, x0:x1], q * 2).astype(np.float32); h, w = a.shape; H, W = -(-h // q), -(-w // q); a = np.pad(a, ((0, H * q - h), (0, W * q - w))); c = a.reshape(H, q, W, q).mean((1, 3)) > .5; id_ = -np.ones((H, W), int); n = int(c.sum()); id_[c] = np.arange(n); Y, X = np.nonzero(c); R, C, V = [np.arange(n)], [np.arange(n)], [np.full(n, 4.0)]
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)): j = id_[np.clip(Y + dy, 0, H - 1), np.clip(X + dx, 0, W - 1)]; ok = j >= 0; R.append(np.nonzero(ok)[0]); C.append(j[ok]); V.append(np.full(int(ok.sum()), -1.0))
    u = np.zeros((H, W)); u[c] = spsolve(sparse.csr_matrix((np.concatenate(V), (np.concatenate(R), np.concatenate(C))), shape=(n, n)), np.full(n, 4.0)); u = ndi.zoom(u, q, order=1)[: a.shape[0], : a.shape[1]] * q * q; u = np.sqrt(np.clip(u, 0, None)); d = ndi.distance_transform_edt(a > .5); u = np.minimum(np.where(a > .5, np.maximum(u, .1), 0), 3.2 * np.sqrt(d * max(1.0, u.max()) * .5) + .5); o = np.zeros(m.shape, np.float32); s = u[q * 2:q * 2 + y1 - y0, q * 2:q * 2 + x1 - x0]; o[y0:y0 + s.shape[0], x0:x0 + s.shape[1]] = s; return o * m


class Massa:
    def __init__(s, F, mat, to=lambda p: p): s.F, s.mat, s.to, s.P, s.C, s.D, s.kw = F, mat, to, [], [], {}, {}

    def add(s, poly, z=0.0, th=.6, line=True, smooth=True, via=None):
        """via 这一块上笔往哪儿走：几条引线；不给就顺着这一块长的那一头。"""
        P = s.to(np.asarray(poly, float)); P = np.array(spl([tuple(p) for p in P], True, 2)) if smooth else P; s.P.append((P, z, th, line)); s.D[len(s.P)] = [np.array(spl([tuple(p) for p in s.to(np.asarray(v, float))], False, 6)) for v in via] if via else None; return s

    def crease(s, pts, w=2.5, d=2.0, tip=.8): s.C.append((np.array(spl([tuple(p) for p in s.to(np.asarray(pts, float))], False, 1.5)), w, d, tip)); return s

    def close(s, blur=2.0, tone=None, q=None, mat2=None, inner=.0):
        F = s.F; k = F.k; h, w = F.h, F.w; Z = np.full((h, w), -1e6, np.float32); I = np.zeros((h, w), np.int32)
        for i, (P, z, th, line) in enumerate(s.P):
            im = Image.new("1", (w, h)); ImageDraw.Draw(im).polygon([tuple(v) for v in (P - F.box[:2]) * k], fill=1); m = np.asarray(im); t = z + tumor(m) / k * th; b = m & (t > Z); Z[b] = t[b]; I[b] = i + 1
        a = Z > -1e5; f = a.astype(np.float32); g = ndi.gaussian_filter; Zf = np.where(a, Z, 0); lo = g(f, blur * k); Zs = np.where(a, g(Zf, blur * k) / np.maximum(lo, 1e-3), -1e6); cut = np.zeros((h, w), np.float32)
        for P, wd, d, tip in s.C:                          # 刻的槽：两头浅
            q_ = resample(P, .8); n = len(q_); u = np.linspace(0, 1, n); f_ = np.clip(np.minimum(u, 1 - u) / max(1e-3, .5 * tip), 0, 1) ** .6 if tip else np.ones(n); im = Image.new("F", (w, h)); dr = ImageDraw.Draw(im)
            for a_, b_, v in zip(q_[:-1], q_[1:], f_): dr.line([tuple((a_ - F.box[:2]) * k), tuple((b_ - F.box[:2]) * k)], fill=float(v), width=max(1, int(round(wd * k * .5))))
            cut = cut + g(np.asarray(im), wd * k * .35) * d
        Zs = np.where(a, Zs - cut, Zs); gy, gx = np.gradient(np.where(a, Zs, 0) if False else g(np.where(a, Zs, 0), .6) / np.maximum(g(f, .6), 1e-3), 1 / k); n = np.stack([-gx, -gy, np.ones_like(gx)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True); F.id += 1; me = F.id; b = a.ravel() & (Zs.ravel() > F.Z); km = NAMES.index(s.mat); F.Z[b] = Zs.ravel()[b]; F.N[b] = n.reshape(-1, 3)[b]; F.I[b] = me; F.M[b] = km; F.M2[b] = NAMES.index(mat2) if mat2 else km
        yy, xx = np.mgrid[0:h, 0:w]; X = np.stack([xx / k + F.box[0], yy / k + F.box[1]], -1); F.Q[b] = (q(X, n) if q else np.zeros((h, w))).ravel()[b]; F.T[b] = (tone(X, n) if tone else np.zeros((h, w))).ravel()[b]; F.S[b] = 0; s.me, s.I, s.Zs, s.n, s.a = me, I, Zs, n, a; F.mas = getattr(F, "mas", []) + [s]; return s

    def ictus(s, seed=1, r=10.0, l=84.0, lay=((1.7, .84, 1.2, 1.0), (1.0, 1.0, 1.0, 1.25), (.46, 1.0, .50, 0)), hue=.014, z=0.0, fine=900, dif=.13, turn=None):
        """化成笔：顺着等高线走，走出这一块、或者明暗差得多了就停。末一层小笔只落在细处。turn(X, part) 可以另给走向 (弧度)。"""
        F = s.F; k = int(F.k); g = np.random.default_rng(seed); If = F.If[::k, ::k]; I = s.I[::k, ::k]; ok = If == s.me; cf = F.cf[::k, ::k]; xf = F.xf[::k, ::k]; Z = np.where(s.a, s.Zs, 0)[::k, ::k]; h, w = ok.shape; G_ = ndi.gaussian_filter; f = s.a[::k, ::k].astype(np.float32); out = []; th = np.zeros((h, w))
        for i in np.unique(I[ok]):                         # 每一块自己的走向：引线的切向，近的说了算
            yy, xx = np.nonzero(ok & (I == i)); p = np.stack([xx, yy], 1) + F.box[:2]; G = s.D.get(int(i))
            if G is None: c_ = p.mean(0); e = np.linalg.svd((p[:: max(1, len(p) // 3000)] - c_), full_matrices=False)[2][0]; th[yy, xx] = math.atan2(e[1], e[0]); continue
            Q = np.vstack([q[:-1] for q in G]); T = np.vstack([np.diff(q, axis=0) for q in G]); A2 = 2 * np.arctan2(T[:, 1], T[:, 0]); d2 = ((p[:, None] - Q[None]) ** 2).sum(-1) + 60.0; W_ = 1 / d2 ** 1.5; th[yy, xx] = .5 * np.arctan2((W_ * np.sin(A2)).sum(1), (W_ * np.cos(A2)).sum(1))
        if turn is not None: th = turn(th, I, np.stack(np.meshgrid(np.arange(w) + F.box[0], np.arange(h) + F.box[1]), -1))
        cx, sy = np.cos(th), np.sin(th); Y, X = np.nonzero(ok); lum = xf; d_ = np.zeros((h, w), np.float32); rk = {}
        for i in np.unique(I[ok]): a_ = I == i; q_ = ndi.distance_transform_edt(a_ & ok); d_ = np.where(a_, q_, d_); rk[int(i)] = s.P[int(i) - 1][1]
        D = np.hypot(*np.gradient(G_(np.where(ok, xf, 0), .8))) * ok * (d_ > 2); D = np.clip(D - .012, 0, .12)
        def via(x, y, L, R_=0.0):
            P = [(x, y)]
            for sg in (1, -1):
                px, py = float(x), float(y); dx, dy = cx[y, x] * sg, sy[y, x] * sg; i0, l0 = I[y, x], lum[y, x]; Q = []
                for _ in range(int(L / 2 / 4)):
                    px, py = px + dx * 4, py + dy * 4; ix, iy = int(px), int(py)
                    if not (0 <= ix < w and 0 <= iy < h) or not ok[iy, ix] or I[iy, ix] != i0 or abs(lum[iy, ix] - l0) > dif or d_[iy, ix] < min(R_ * .72, d_[y, x] * .9): break
                    Q.append((px, py)); nx, ny = cx[iy, ix], sy[iy, ix]; c_ = nx * dx + ny * dy; dx, dy = (nx, ny) if c_ >= 0 else (-nx, -ny)
                P = P + Q if sg > 0 else Q[::-1] + P
            return np.array(P)
        for li, (rf, dk, lf, dn) in enumerate(lay):
            R0, L0 = r * rf, l * lf; n = int(len(X) / (L0 * .52 * R0 * 1.15) * dn) if dn else fine
            if dn: J = g.permutation(len(X))[:n * 3]; kp = []; occ = np.zeros((h // max(1, int(R0 * .9)) + 2, w // max(1, int(L0 * .36)) + 2), bool)
            if dn:
                for j in J:
                    a, b = int(Y[j] / max(1, int(R0 * .9))), int(X[j] / max(1, int(L0 * .36)))
                    if occ[a, b]: continue
                    occ[a, b] = True; kp.append(j)
                J = kp[:n]
            else: pr = D[Y, X].astype(float); J = g.choice(len(X), size=min(n, int((pr > 0).sum())), replace=False, p=pr / pr.sum()) if pr.sum() > 0 else []
            for j in J:
                x, y = int(X[j]), int(Y[j]); R_ = min(R0 * g.uniform(.8, 1.2), max(1.4, float(d_[y, x]) * 1.05)); P = via(x, y, L0 * g.uniform(.7, 1.3), R_)
                if len(P) < 2: P = np.array([[x - cx[y, x] * 2, y - sy[y, x] * 2], [x + cx[y, x] * 2, y + sy[y, x] * 2]])
                P = P[np.unique(np.linspace(0, len(P) - 1, min(9, len(P))).astype(int))]; ix, iy = np.clip(P[:, 0].astype(int), 0, w - 1), np.clip(P[:, 1].astype(int), 0, h - 1); c = cf[iy, ix].mean(0); xx = float(xf[iy, ix].mean()); c = c * dk * (1 + g.normal(0, .02)) + g.normal(0, hue, 3) * [1, .7, 1.1]; c2 = c * 1.05 if g.random() < .3 else None
                out.append(dict(p=(P + F.box[:2]).round(1).tolist(), r=round(float(R_), 2), c=(np.clip(c, 0, 1) * 255).round().tolist(), c2=None if c2 is None else (np.clip(c2, 0, 1) * 255).round().tolist(), z=z + li * 2 + .012 * rk[int(I[y, x])] + .3 * xx + g.uniform(0, .2), l=round(.7 + .55 * float(np.clip(xx, 0, 1)), 2), m=s.mat, g=.10, d=.01, j=.008))
        # 沿着每一块的边
        dy, dx = np.gradient(ndi.gaussian_filter(d_, 1.5)); ey, ex = np.nonzero(ok & (d_ > 2.4) & (d_ < 4.6))
        for j in g.permutation(len(ex))[: int(len(ex) / 2.2 / 30 * 2.2)]:
            x, y = int(ex[j]), int(ey[j]); P = [(x, y)]; i0 = I[y, x]
            for sg in (1, -1):
                px, py = float(x), float(y); Q = []; t0 = None
                for _ in range(int(g.uniform(14, 30) / 4)):
                    ix, iy = int(px), int(py); t = np.array([-dy[iy, ix], dx[iy, ix]]); n_ = np.linalg.norm(t)
                    if n_ < 1e-4: break
                    t = t / n_ * sg; t = t if t0 is None or t @ t0 >= 0 else -t; t0 = t; px, py = px + t[0] * 4, py + t[1] * 4; ix, iy = int(px), int(py)
                    if not (0 <= ix < w and 0 <= iy < h) or I[iy, ix] != i0 or abs(lum[iy, ix] - lum[y, x]) > dif or d_[iy, ix] < 1.6: break
                    Q.append((px, py))
                P = P + Q if sg > 0 else Q[::-1] + P
            if len(P) < 3: continue
            P = np.array(P); ix, iy = np.clip(P[:, 0].astype(int), 0, w - 1), np.clip(P[:, 1].astype(int), 0, h - 1); c = cf[iy, ix].mean(0) + g.normal(0, hue * .7, 3); out.append(dict(p=(P + F.box[:2]).round(1).tolist(), r=round(float(g.uniform(2.6, 3.6)), 2), c=(np.clip(c, 0, 1) * 255).round().tolist(), c2=None, z=z + 5 + .012 * rk[int(i0)] + g.uniform(0, .2), l=1.0, m=s.mat, g=.05, d=0, j=.006))
        return out

    def lineae(s, M, z=0.0, r=1.0, dk=.60, lt=.75):
        """刻的线落成笔：槽是一道暗挨一道亮，棱反过来。"""
        F = s.F; k = F.k; sh = np.array([1.0, 1.25])
        for P, w, d, tip in s.C:
            q = resample(P, 5.0) if alen(P)[-1] > 12 else P; ix, iy = [np.clip(((q[:, c] - F.box[c]) * k).astype(int), 0, (F.w, F.h)[c] - 1) for c in (0, 1)]; c_ = F.cf[iy, ix].mean(0) * 255; a = min(1.0, .45 + .12 * abs(d)); rr = max(.8, w * .34 * r); n = len(q); t = .55 if tip else 0
            for u, v in ((0, n),) if not tip or n < 8 else ((0, n // 2 + 2), (n // 2 - 1, n)):
                p = q[u:v]; p = p[::-1] if tip and u == 0 and n >= 8 else p
                if len(p) < 2: continue
                D, L = (c_ * dk * np.array([1.0, .95, .92]), c_ + (255 - c_) * lt)
                if d > 0: M(p + sh * rr * .9, rr * .8, L, z + .1, a=a * .9, t=t, l=1.2); M(p, rr, D, z + .2, a=a, t=t)
                else: M(p + sh * rr * .8, rr, D, z + .1, a=a * .6, t=t); M(p - sh * rr * .3, rr * 1.1, L, z + .2, a=a * .9, t=t, l=1.25)
