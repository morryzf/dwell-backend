"""画室里的收尾，跟他的程序在同一种沙盒里跑：画出来的图在这里拆，不进主程序。

    python -I finish.py shape|proof|final     # 从 /job/out 里的 p-形.png 或 p.png 出三样
    python -I finish.py --check               # 画室里的东西齐不齐、网断没断

出：look.jpg（给他看的，垫着纸色）、draft.jpg（页面上画着的时候显示的那张）、
art.webp（试看稿和成稿才有：透明底，放进故事页）。
"""
import json
import os
import socket
import subprocess
import sys

OUT = "/job/out"
PAPER = (251, 241, 234)          # 跟 oleum/config.py 的 PAPER_DAY 一样
MAX_PIXELS = 8000 * 3000


def check() -> None:
    missing = []
    for module in ("numpy", "scipy", "PIL", "matplotlib"):
        try:
            __import__(module)
        except Exception:
            missing.append("python:" + module)
    try:
        run = subprocess.run(["node", "-e", "require('/studio/pen/node_modules/sharp')"],
                             capture_output=True, text=True, timeout=60)
        if run.returncode:
            tail = (run.stderr.strip().splitlines() or [""])[-1][:200]
            missing.append("node:sharp " + tail)
    except (FileNotFoundError, PermissionError):
        missing.append("node")
    if not any(item.startswith("node") for item in missing):
        probe = ("import {renderCanvas} from '/studio/pen/render-canvas.mjs';"
                 "const png = await renderCanvas({code: 'function draw(c){c.fillRect(0,0,2,2)}', width: 4, height: 4});"
                 "console.log(png.length)")
        try:
            run = subprocess.run(["node", "--input-type=module", "-e", probe],
                                 capture_output=True, text=True, timeout=90)
            if run.returncode:
                tail = (run.stderr.strip().splitlines() or [""])
                missing.append("chrome " + " ".join(line.strip() for line in tail[:2])[:200])
        except subprocess.TimeoutExpired:
            missing.append("chrome（90 秒没画出一张小图）")
    network = False
    try:
        socket.create_connection(("1.1.1.1", 80), 2).close()
        network = True
    except OSError:
        pass
    print(json.dumps({"missing": missing, "network": network,
                      "fast": os.path.exists("/studio/oleum/kuw.so")}))


def finish(stage: str) -> None:
    from PIL import Image

    Image.MAX_IMAGE_PIXELS = MAX_PIXELS
    name = "p-形.png" if stage == "shape" else "p.png"
    path = os.path.join(OUT, name)
    if not os.path.exists(path):
        sys.exit(f"没找到画出来的 {name}：程序要照 examples/first_leaf.py 那样收尾，"
                 "K<=0 时 visus(F).save(前缀 + \"-形.png\")，否则 pinge(F, 前缀, K, ...)")
    image = Image.open(path)
    image.load()
    image = image.convert("RGBA")
    paper = Image.new("RGB", image.size, PAPER)
    paper.paste(image, (0, 0), image)
    look = paper.copy()
    look.thumbnail((1568, 1568), Image.LANCZOS)
    look.save(os.path.join(OUT, "look.jpg"), quality=85)
    draft = paper.copy()
    draft.thumbnail((1400, 1400), Image.LANCZOS)
    draft.save(os.path.join(OUT, "draft.jpg"), quality=82)
    if stage != "shape":
        art = image.copy()
        art.thumbnail((2112, 2112), Image.LANCZOS)
        art.save(os.path.join(OUT, "art.webp"), quality=86, method=4)
    print(json.dumps({"size": list(image.size)}))


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        check()
    elif len(sys.argv) == 2 and sys.argv[1] in ("shape", "proof", "final"):
        finish(sys.argv[1])
    else:
        sys.exit("用法: finish.py shape|proof|final | --check")
