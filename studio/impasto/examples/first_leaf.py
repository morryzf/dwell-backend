"""最短的一份：一片叶子、一颗露水。要写新的，从这份抄起。

    python3 -I examples/first_leaf.py <前缀> <K>
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "oleum"))
from minutiae import *          # 笔、曲面、零件一次全进来

# 1. 料子：七个颜色从暗到亮。新料子要给笔定粗细：RAD 笔宽、SEG 一笔多长、TIP 笔头（不给就是 8 和 60）
materia("folium_novum", "1e4632 2f6a48 4f9264 7fb884 b2d8a6 dcf0cc f8fdf0", ink="1e3a2c", gloss=.12, lift=.05)
RAD["folium_novum"] = 12; SEG["folium_novum"] = 86; TIP["folium_novum"] = dict(g=.08, d=.02)


def build(M):
    # 2. 一块地方：整张画布的坐标，左上角是 (0, 0)，x 往右、y 往下、z 朝着人
    F = Forma((300, 100, 2300, 860))
    # 3. 曲面：大的形体。S_ 把几个点连成圆的线；弯的东西取点要密，边才不出棱角
    F.tube(S_([(420, 760), (760, 640), (1060, 566)], d=20), [15, 12, 8], "stem", z=0)
    C = S_([(1040, 575), (1500, 330), (2080, 420)], d=12); N = nrm(C)[1]                # 叶子当中那道脊，和它的横向
    f = lin(0, 1, len(C)); w = 118 * np.sin(np.pi * f ** .8) ** .85 + 2                   # 从根到梢一路多宽
    v = lin(-1, 1, 25); P = np.zeros((len(C), 25, 3))                                       # 一片面：(顺着走, 横着走, xyz)。笔顺着头一个下标落
    P[..., :2] = C[:, None] + N[:, None] * (v * w[:, None])[..., None]
    P[..., 2] = w[:, None] * .5 * np.sin(np.pi * np.abs(v))                                 # 两半各鼓起来一点，光就有了
    F.patch(P, "folium_novum"); lev(F, 20)                                                  # lev 写死它排在第几层，谁压谁就不会乱
    # 4. 另外落的笔：细的东西。M(一串点, 半宽, 颜色, 第几层)，要比底下那片高二十层以上
    M(C[::6], 3.2, "2f6a48", 60); M(C[::6] - [1, 2], 1.2, "e4f6cc", 60.2)
    for k in range(4, len(C) - 8, 8):
        for s in (-1, 1): e = min(k + 9, len(C) - 1); M([C[k], (C[k] + C[e]) / 2 + N[k] * s * w[k] * .42, C[e] + N[e] * s * w[e] * .82], 1.5, "4f9264", 59, a=.8)
    gutta(M, (1990, 462), 30, 90)
    return F


if __name__ == "__main__":
    M = Manus(5); F = build(M); K = float(sys.argv[2])
    os.makedirs(os.path.dirname(os.path.abspath(sys.argv[1])), exist_ok=True)
    if K <= 0: visus(F).save(sys.argv[1] + "-形.png")          # K 写 0：只看外形，几秒，不落笔
    else: pinge(F, sys.argv[1], K, extra=M.S, sub=umbra(K, [(400, 760, 792, 6, 60)]))
