"""一张石膏面具：照一张十六岁的脸的尺寸 (毫米) 堆出来，闭着眼，嘴角往上。"""
import math

import numpy as np
from scipy import ndimage as ndi
from scipy.interpolate import PchipInterpolator

G = lambda x, y, sx, sy: np.exp(-(x / sx) ** 2 / 2 - (y / sy) ** 2 / 2); st = lambda a, b, v: (lambda t: t * t * (3 - 2 * t))(np.clip((v - a) / (b - a), 0, 1))


def lerp(v, a, b): return PchipInterpolator(a, b)(np.clip(v, a[0], a[-1]))


Y0, Y1 = -101.0, 118.0; YW = [-101, -99.4, -96, -90, -80, -62, -40, -15, 15, 45, 68, 86, 98, 107, 113, 116.6, 118]; WD = [1.5, 15, 27.5, 39, 51.5, 64.5, 72, 75.5, 75, 68, 58, 46, 35.5, 25, 15.5, 8, 1.5]


def ambitus(y): return lerp(np.asarray(y, float), YW, WD)          # 面具的外形，半宽


RISUS = 5.0          # 嘴角往上几毫米
yM = lambda x: 72.0 - RISUS * (np.abs(x) / 24) ** 1.9 + .8 * np.exp(-(x / 4.5) ** 2); yU = lambda x: np.where(np.abs(x) < 5, 63.6 + 1.3 * (1 - (x / 5) ** 2), 63.6 + (yM(24.5 + 0 * x) - 63.6) * np.clip((np.abs(x) - 5) / 19.5, 0, 1) ** 1.3); yL = lambda x: yM(x) + 9.2 * np.clip(1 - (x / 23) ** 2, 0, 1) ** .62
yLid = lambda x: 11.2 + 3.4 * np.clip(1 - ((np.abs(x) - 31) / 16) ** 2, 0, 1) - .06 * (np.abs(x) - 31)          # 合着的那道眼缝
yHair = lambda x: lerp(np.abs(x), [0, 6, 18, 32, 46, 57, 64, 69, 90], [-65, -62, -56, -48, -35, -16, 14, 44, 90])          # 发际


def facies_z(x, y, clausi=True):
    """这一点有多高 (毫米)。clausi 眼睛合着；睁着的时候不刻眼缝，眼珠另外画。"""
    ax = np.abs(x); z = 6 - 33 * (ax / 64) ** 2.45 - 11 * np.clip((-y - 18) / 62, 0, 2) ** 2 - 7 * np.clip((y - 62) / 50, 0, 2) ** 2
    z -= 7.4 * G(ax - 30, y - .5, 15, 9.0) + 3.2 * G(ax - 14.5, y - 3, 4.6, 7)          # 眼窝
    r2 = ((ax - 31) / 21) ** 2 + ((y - 7.6) / 15.5) ** 2; z += 7.4 * np.clip(1 - r2, 0, 1) ** 1.6          # 眼球
    ins = st(1.16, .80, np.abs(ax - 31) / 16.5); arch = np.clip(1 - ((ax - 31) / 17) ** 2, 0, 1); z -= ins * (.95 * np.exp(-((y - (-1.6 - 3.2 * arch)) / 1.5) ** 2) + (1.45 if clausi else 0) * np.exp(-((y - yLid(x)) / .95) ** 2)); z += (ins if clausi else 0) * .55 * np.exp(-((y - yLid(x) + 2.3) / 1.5) ** 2)          # 双眼皮，眼缝
    br = lerp(ax, [0, 6, 14, 30, 44, 56, 90], [-9, -11, -16, -21.5, -19.5, -12, 4]); z += 2.5 * np.exp(-((y - br) / 5.6) ** 2) * st(3, 14, ax) * st(62, 44, ax)          # 眉骨
    n = lerp(y, [-40, -16, -8, 0, 12, 26, 37, 43, 47, 51, 55, 59.5, 66], [0, .3, 1.5, 3.0, 7.0, 12.4, 17.2, 19.0, 18.2, 13.2, 6.4, 1.8, 0]); w = lerp(y, [-40, -16, 0, 14, 30, 42, 50, 60], [8, 7.6, 6.2, 6.0, 6.7, 8.2, 8.6, 9]); z += n * np.exp(-(ax / w) ** 2.15)          # 鼻子
    z += 6.4 * G(ax - 11.4, y - 46.4, 4.2, 4.5) - 1.9 * G(ax - 17.2, y - 43.5, 2.2, 5.5) - 3.0 * G(ax - 6.2, y - 52.6, 2.6, 1.6)
    z += 6.0 * G(x, y - 72, 23, 17) + 5.8 * G(ax - 37, y - 36, 16, 15) - 1.5 * G(ax - 26.5, y - 58, 4.2, 9)          # 嘴这一带鼓起来；脸颊
    z += -1.0 * G(x, y - 60, 2.4, 3.6) + .5 * G(ax - 4.6, y - 60, 1.8, 3.8)          # 人中
    k = np.clip(1 - (x / 24.5) ** 2, 0, 1) ** .6; tu = np.clip((y - yU(x)) / np.maximum(yM(x) - yU(x), 1e-3), 0, 1); tl = np.clip((y - yM(x)) / np.maximum(yL(x) - yM(x), 1e-3), 0, 1); z += k * (3.1 * np.sin(np.pi * tu) ** .95 * (.80 + .20 * np.exp(-(x / 4) ** 2)) + 4.3 * np.sin(np.pi * tl) ** .9 * (1 - .10 * np.exp(-(x / 3) ** 2))) - 2.3 * np.exp(-((y - yM(x)) / .95) ** 2) * st(25.5, 21, ax)          # 嘴唇
    z -= 2.3 * G(ax - 25.6, y - 66.4, 2.4, 2.7) - .9 * G(ax - 30, y - 62, 4, 5) + 3.1 * G(x, y - 88.5, 12, 4.4) - 6.2 * G(x, y - 101.5, 12.5, 8.6)          # 嘴角、下巴
    return z


def capilli(x, y):
    """头发：中间分开，顺着脸往后梳。回来的是哪儿有头发、鼓多高。"""
    d = yHair(x) - y; m = st(-1.4, 1.8, d); v = np.arctan2(np.abs(x) + 1e-3, y + 106); ph = d * .62 + 3.0 * np.sin(v * 5 + .6) + .9 * np.sin(np.abs(x) * .21 + 1); wv = .95 * np.sin(ph) + .5 * np.sin(ph * 2.3 + 1.2); lift = 6.0 * (1 - np.exp(-np.clip(d, 0, 60) / 5.5)) + 3.0 * np.exp(-((d - 13) / 9) ** 2); return m, m * (lift + wv - 3.8 * np.exp(-(x / 1.6) ** 2) * st(-60, -68, y))


def larva(nu=460, nv=340, clausi=True):
    """面具的曲面：头一个下标从额头往下巴走。回来 X Y Z (毫米) 和头发的多少。"""
    t = .5 - .5 * np.cos(np.linspace(.03, 1 - .03, nu) * np.pi); t = .55 * t + .45 * np.linspace(0, 1, nu); y = Y0 + .4 + (Y1 - Y0 - .8) * (t - t[0]) / (t[-1] - t[0]); w = np.maximum(ambitus(y), 1.2); s = np.linspace(-1, 1, nv); s = np.sign(s) * np.abs(s) ** .92; Yy, S = np.meshgrid(y, s, indexing="ij"); X = S * w[:, None]
    z = ndi.gaussian_filter(facies_z(X, Yy, clausi), (1.3, 1.3)); m, h = capilli(X, Yy); z = z + h; e = np.minimum((1 - np.abs(S)) * w[:, None], np.minimum(Yy - Y0, Y1 - Yy) * 1.2); z = z - 7 * np.clip(1 - e / 5, 0, 1) ** 2.0; return X, Yy, z, m


def verte(X, Y, Z, yaw=0.0, roll=0.0):
    """转头、歪头。"""
    a, r = math.radians(yaw), math.radians(roll); x = X * math.cos(a) + Z * math.sin(a); z = -X * math.sin(a) + Z * math.cos(a); y = Y - 8; return x * math.cos(r) - y * math.sin(r), x * math.sin(r) + y * math.cos(r), z


def forma_cava(n=430, w=104.0, h0=-132.0, h1=146.0):
    """模子：一大块旧石膏，里头凹着同一张脸，左右反着。"""
    v = np.linspace(-1, 1, int(n * 1.3)); u = np.linspace(-1, 1, n); V, U = np.meshgrid(v, u, indexing="ij"); wd = w * (1 - .10 * np.abs(V) ** 3.2) * (1 + .018 * np.sin(V * 7 + 1)); X = U * wd; Yy = (h0 + h1) / 2 + (h1 - h0) / 2 * V * (1 - .07 * np.abs(U) ** 3.0) + 2.0 * np.sin(U * 5 + 2) * np.abs(V) ** 4
    m, h = capilli(X, Yy); z = facies_z(X, Yy) + h; d = ambitus(np.clip(Yy, Y0, Y1)) - np.abs(X); d = np.where((Yy < Y0) | (Yy > Y1), -9, d); ins = st(-1.0, 4.0, d); q = -ins * (np.clip(z + 44, 0, 99) * 1.05 + 5); q = ndi.gaussian_filter(q, 1.1); e = np.minimum((1 - np.abs(U)) * w, (1 - np.abs(V)) * (h1 - h0) / 2); return X, Yy, q - 46 * np.clip(1 - e / 13, 0, 1) ** 1.8, ins


def tenuis(F, M, me, n, g, r=(1.8, 3.2), ln=(9, 20), z=110, box=None, base=.0, lo=.94, hi=1.07):
    """照着明暗补一层细笔：哪儿有起伏往哪儿多落，笔顺着那一处的走向。me 是那张皮的号。"""
    I = F.I.reshape(F.h, F.w) == me; c = ndi.gaussian_filter(F.cf, (1.2, 1.2, 0)); L = ndi.gaussian_filter(F.cf.mean(-1), 2.2); gy, gx = np.gradient(ndi.gaussian_filter(L, 3)); W = np.abs(L - ndi.gaussian_filter(L, 11)); W = W / (np.percentile(W[I], 97) + 1e-6); W = (np.clip((W - .16) / .84, 0, 1) ** 1.1 + base) * ndi.binary_erosion(I, iterations=5); jx, jy = ndi.gaussian_filter(gx * gx - gy * gy, 9), ndi.gaussian_filter(2 * gx * gy, 9); th = .5 * np.arctan2(jy, jx) + np.pi / 2
    if box: b = [(box[0] - F.box[0]) * F.k, (box[1] - F.box[1]) * F.k, (box[2] - F.box[0]) * F.k, (box[3] - F.box[1]) * F.k]; k = np.zeros_like(W); k[int(b[1]):int(b[3]), int(b[0]):int(b[2])] = 1; W = W * k
    p = W.ravel() / W.sum(); J = g.choice(p.size, n, p=p)
    for j in J:
        y, x = divmod(int(j), F.w); a = th[y, x]; l = g.uniform(*ln) * F.k; P = [(x, y)]; fx, fy, s_ = float(x), float(y), 0
        for _ in range(4):
            b = th[int(np.clip(fy, 0, F.h - 1)), int(np.clip(fx, 0, F.w - 1))]; b = b + np.pi if math.cos(b - a) < 0 else b; a = b; fx, fy = fx + math.cos(b) * l / 4, fy + math.sin(b) * l / 4
            if not (0 <= fx < F.w and 0 <= fy < F.h and I[int(fy), int(fx)]): break
            P.append((fx, fy))
        if len(P) < 3: continue
        q = P[len(P) // 2]; col = c[int(q[1]), int(q[0])] * 255 * g.uniform(lo, hi) + g.normal(0, 2.5, 3); M([np.array([a_ / F.k + F.box[0], b_ / F.k + F.box[1]]) for a_, b_ in P], g.uniform(*r), np.clip(col, 0, 255), z + g.random(), t=.35)


def ora(F, M, P, cols, g, z=112, r=(2.6, 4.2), dk=1.0):
    """靠边那一条，顺着边走几道。P 是落在画布上的那张网 (nu, nv, 2)。"""
    for j in cols:
        C = P[:, j]; n = len(C); a = int(g.uniform(0, 8))
        while a < n - 14:
            b = min(n - 1, a + int(g.uniform(16, 40))); Q = C[a:b + 1:4]; m = C[(a + b) // 2]; ix, iy = int(np.clip((m[0] - F.box[0]) * F.k, 0, F.w - 1)), int(np.clip((m[1] - F.box[1]) * F.k, 0, F.h - 1)); a = b - 3
            if F.I.reshape(F.h, F.w)[iy, ix] == 0 or len(Q) < 3: continue
            M(Q, g.uniform(*r), np.clip(F.cf[iy, ix] * 255 * dk * g.uniform(.9, 1.1), 0, 255), z + g.random(), t=.25)


def caput(s, o, k, yaw=0.0, roll=0.0, cutis="5a3028 9a6050 cc927a e8b89c f6d6c0 fdeadc fff6ee", coma="040306 0a080c 120f16 1e1924 2e2834 463e4e 6c6476", clausi=True, risus=5.0, tag="", gr=None):
    """把这张脸画进一整幅景里 (s 是 scaena 的 Tela)。o 鼻梁那一点落在哪儿，k 一毫米几个点。回来的函数把脸上一点 (毫米) 落到画布上，眉眼嘴唇照它另外落笔。"""
    global RISUS
    from forma import Forma, materia
    from scaena import Ma
    RISUS = risus; X, Y, Z, m = larva(clausi=clausi); A, B, C = verte(X, Y, Z, yaw, roll); q = np.stack([o[0] + A * k, o[1] + B * k, C * k], -1); x0, y0 = np.floor(q[..., :2].reshape(-1, 2).min(0)).astype(int) - 3; x1, y1 = np.ceil(q[..., :2].reshape(-1, 2).max(0)).astype(int) + 3
    materia("cutis" + tag, cutis, gloss=.04, soft=.7); materia("coma" + tag, coma, gloss=.08); F = Forma((x0, y0, x1, y1)); F.patch(q, "cutis" + tag, "coma" + tag, q=np.clip((m - .35) / .3, 0, 1), tone=.02 - .02 * m, grain=(12, 10), ga=.01); c, al, _, _ = F.paint(); c = np.clip(c * 255, 0, 255); s.lay(Ma(x0, y0, al), gr(c) if gr else c, dt=1)
    def p(x, y): x, y = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(y, float)); u, v, _ = verte(x, y, facies_z(x, y, clausi), yaw, roll); return np.stack([o[0] + u * k, o[1] + v * k], -1)
    return p
