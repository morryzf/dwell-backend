"""配置演示：一朵玫瑰，摆在画布正中央，坐标跟着 config.CANVAS_W/CANVAS_H 走。
不是六个正式示例之一，是用来证明「画布尺寸、显示高度」真的只用改 config.py 就行：
改 config.py 的 CANVAS_W / CANVAS_H / DISPLAY_HEIGHT，重跑这份，笔触照样粗细得当。

    python3 -I examples/size_demo_rose.py <前缀> <K>
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "oleum"))
from ictus import *
from config import CANVAS_W, CANVAS_H

materia("rosa", "4a1420 7c2442 b2486c da809a efabba f9ced5 fffafa", ink="3a0e1a", gloss=.18, lift=.03, soft=.75)
lin = np.linspace
CX, CY = CANVAS_W / 2, CANVAS_H / 2


def build():
    F = Forma((CX - CANVAS_H * .55, CY - CANVAS_H * .55, CX + CANVAS_H * .55, CY + CANVAS_H * .55)); M = Manus(3); g = np.random.default_rng(5)
    stem = np.array([(CX, CY + CANVAS_H * .42), (CX - 6, CY + CANVAS_H * .10), (CX + 4, CY - CANVAS_H * .06)])
    F.tube(stem, [CANVAS_H * .018, CANVAS_H * .014, CANVAS_H * .010], "stem", z=-20, grain=(10, 3))
    for side, L in ((-1, CANVAS_H * .20), (1, CANVAS_H * .16)):
        sp = np.array([(CX, CY + CANVAS_H * .16), (CX + side * L * .5, CY + CANVAS_H * .05), (CX + side * L, CY - CANVAS_H * .02)])
        folium(F, sp, [CANVAS_H * .01, CANVAS_H * .10, CANVAS_H * .01], z=-10, curl=.5 * side)
    rosa(F, (CX, CY, 0), (0, 0, 1), CANVAS_H * .30, g, mat="rosa")
    return F, M


if __name__ == "__main__":
    F, M = build()
    pinge(F, sys.argv[1], float(sys.argv[2]), extra=M.S)
