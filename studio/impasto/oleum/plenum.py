"""整幅景的成稿收进一个夹：原图、看稿、放进书里三张、程序。

    python3 -I plenum.py <前缀> <出到哪个夹> <篇名> <程序.py>
"""
import os
import shutil
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__)); BOX = {"合着": (120, 420, 1278, 825), "摊开": (120, 420, 1886, 988), "夜里": (120, 420, 1886, 988)}


def plenum(im, which):
    """照书里 photo 那一类放：铺满那一格，多出来的裁掉。"""
    b = Image.open(f"{HERE}/书页-{which}.jpg").convert("RGB"); x0, y0, x1, y1 = BOX[which]; w, h = x1 - x0, y1 - y0; k = max(w / im.width, h / im.height); q = im.convert("RGB").resize((round(im.width * k), round(im.height * k)), Image.LANCZOS); a, c = (q.width - w) // 2, (q.height - h) // 2; b.paste(q.crop((a, c, a + w, c + h)), (x0, y0)); return b


if __name__ == "__main__":
    src, out, name, prog = sys.argv[1:5]; os.makedirs(out, exist_ok=True); im = Image.open(src + ".png").convert("RGB"); im.save(f"{out}/{name}.png"); im.resize((2640, 930), Image.LANCZOS).save(f"{out}/看稿.jpg", quality=95, subsampling=0); shutil.copy(prog, os.path.join(out, "画.py"))
    for n, h in (("合着", 1240), ("摊开", 1700), ("夜里", 1700)): p = plenum(im, n); p.crop((0, 0, p.width, min(h, p.height))).save(f"{out}/放进书里 {n}.jpg", quality=93)
    print(name, im.size)
