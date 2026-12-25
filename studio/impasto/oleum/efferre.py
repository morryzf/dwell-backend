"""成稿收进一个夹：透明底的原图、看稿、细看几块、程序。

    python3 -I efferre.py <前缀> <出到哪个夹> <篇名> <程序.py> 鸟=70,30,740,580 四季=210,670,2400,910 …
    细看那几块写整张画布坐标 (左,上,右,下)，画布大小见 config.CANVAS_W/CANVAS_H。

想看「放进页面里」的样子，另外跑 cum_textu.py（见 README）。
"""
import os
import shutil
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import CANVAS_W, CANVAS_H, PAPER_DAY
from ictus import Image, cut

src, out, name, prog = sys.argv[1:5]
for d in ("细看", "程序"): os.makedirs(os.path.join(out, d), exist_ok=True)
im = Image.open(src + ".png").convert("RGBA"); k = im.width / CANVAS_W; c = cut(im, 6); c.save(f"{out}/{name}.png"); print(name, c.size, f"{c.width / c.height:.2f}:1")
bg = Image.new("RGBA", im.size, (*PAPER_DAY, 255)); bg.alpha_composite(im); bg = bg.convert("RGB"); bg.resize((CANVAS_W, CANVAS_H), Image.LANCZOS).save(out + "/看稿.jpg", quality=95, subsampling=0)
for a in sys.argv[5:]: n, b = a.split("="); q = bg.crop(tuple(int(float(v) * k) for v in b.split(","))); s = max(1, 1100 / q.width); q.resize((round(q.width * s), round(q.height * s)), Image.LANCZOS).save(f"{out}/细看/{n}.jpg", quality=94)
shutil.copy(prog, os.path.join(out, "程序", "画.py"))
