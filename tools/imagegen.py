#!/usr/bin/env python3
"""给 Dwell 做美化素材用的生图小工具：Claude 在云端会话或本机 Claude Code 里直接调。

    python3 tools/imagegen.py models jiushi                # 这家有哪些像是能出图的模型
    python3 tools/imagegen.py draw openrouter google/gemini-3.1-flash-image "gold vine ..." -n 2
    python3 tools/imagegen.py draw jumeng gpt-image-1 "..." --ref sketch.png
    python3 tools/imagegen.py cutout out.png --color B08A3E -o vine-day.png

两种接口：
- images：OpenAI 的 /images/generations（带参考图时走 /images/edits）。大多数中转站兼容。
- chat：/chat/completions 让模型回图片（OpenRouter 的出图模型、中转站上的 Gemini 出图模型）。
不写 --api 时按服务和模型名猜；猜错了就写明。

密钥：
- 云端会话里存在环境的「网络密钥」里，代理在请求时自己带上，脚本这边只放一个占位值。
- 本机用时设环境变量：JIUSHI_API_KEY、JUMENG_API_KEY、OPENROUTER_API_KEY。
密钥不写进仓库、不打印。

画出来的图默认放在 imagegen-out/（不进仓库），旁边一个同名 .json 记着服务、模型、提示词。
"""

import argparse
import base64
import io
import json
import mimetypes
import os
import re
import sys
import time
from pathlib import Path

import requests

PROVIDERS = {
    "jiushi": {"base": "https://api-1.jiushi.xin/v1", "env": "JIUSHI_API_KEY", "api": "images"},
    "jumeng": {"base": "https://api.jumengai.net/v1", "env": "JUMENG_API_KEY", "api": "images"},
    "openrouter": {"base": "https://openrouter.ai/api/v1", "env": "OPENROUTER_API_KEY", "api": "chat"},
}
# 云端会话里真密钥由代理换上；这里只要格式像个密钥。
PLACEHOLDER_KEY = "sk-from-network-secret"
IMAGE_HINTS = ("image", "dall", "flux", "banana", "imagen", "seedream", "kolors", "recraft",
               "ideogram", "midjourney", "mj", "sd3", "sdxl", "stable-diffusion", "hidream", "qwen-image", "wan")
CHAT_HINTS = ("gemini", "banana", "gpt-5", "gpt-4o-image")
TIMEOUT = 300


def provider(name: str) -> dict:
    if name in PROVIDERS:
        return PROVIDERS[name]
    if name.startswith("http"):
        return {"base": name.rstrip("/"), "env": "IMAGEGEN_API_KEY", "api": "images"}
    sys.exit(f"不认识的服务：{name}（可选 {', '.join(PROVIDERS)}，或者直接给 https://…/v1）")


def headers(p: dict) -> dict:
    key = os.environ.get(p["env"]) or PLACEHOLDER_KEY
    h = {"Authorization": f"Bearer {key}"}
    if "openrouter.ai" in p["base"]:
        h["X-Title"] = "Dwell imagegen"
    return h


def fail(response: requests.Response):
    text = response.text[:800]
    sys.exit(f"HTTP {response.status_code}: {text}")


# ---------- models ----------

def cmd_models(args):
    p = provider(args.provider)
    r = requests.get(p["base"] + "/models", headers=headers(p), timeout=60)
    if not r.ok:
        fail(r)
    items = r.json().get("data") or []
    for m in sorted(items, key=lambda m: m.get("id", "")):
        mid = m.get("id", "")
        outs = (m.get("architecture") or {}).get("output_modalities") or []
        looks = "image" in outs or any(h in mid.lower() for h in IMAGE_HINTS)
        if args.all or looks:
            print(mid)


# ---------- draw ----------

def pick_api(p: dict, model: str, forced: str | None) -> str:
    if forced:
        return forced
    if p["api"] == "chat":
        return "chat"
    return "chat" if any(h in model.lower() for h in CHAT_HINTS) else "images"


def data_url(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "image/png"
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()


def fetch(src: str) -> bytes:
    if src.startswith("data:"):
        return base64.b64decode(src.split(",", 1)[1])
    r = requests.get(src, timeout=120)
    if not r.ok:
        fail(r)
    return r.content


def draw_images(p, args) -> tuple[list[bytes], str]:
    if args.ref:
        files = [("image[]" if len(args.ref) > 1 else "image", (Path(f).name, Path(f).read_bytes(),
                  mimetypes.guess_type(f)[0] or "image/png")) for f in args.ref]
        data = {"model": args.model, "prompt": args.prompt, "n": str(args.n)}
        if args.size:
            data["size"] = args.size
        if args.quality:
            data["quality"] = args.quality
        r = requests.post(p["base"] + "/images/edits", headers=headers(p), data=data, files=files, timeout=TIMEOUT)
    else:
        body = {"model": args.model, "prompt": args.prompt, "n": args.n}
        if args.size:
            body["size"] = args.size
        if args.quality:
            body["quality"] = args.quality
        if args.background:
            body["background"] = args.background
        r = requests.post(p["base"] + "/images/generations", headers=headers(p), json=body, timeout=TIMEOUT)
    if not r.ok:
        fail(r)
    out = []
    for item in r.json().get("data") or []:
        if item.get("b64_json"):
            out.append(base64.b64decode(item["b64_json"]))
        elif item.get("url"):
            out.append(fetch(item["url"]))
    return out, ""


IMG_IN_TEXT = re.compile(r"(data:image/[a-z+]+;base64,[A-Za-z0-9+/=]+|https?://[^\s)\"']+\.(?:png|jpe?g|webp)(?:\?[^\s)\"']*)?)")


def draw_chat(p, args) -> tuple[list[bytes], str]:
    content = [{"type": "text", "text": args.prompt}]
    for f in args.ref or []:
        content.append({"type": "image_url", "image_url": {"url": data_url(Path(f))}})
    out, words = [], []
    for _ in range(args.n):
        body = {"model": args.model, "messages": [{"role": "user", "content": content}],
                "modalities": ["image", "text"]}
        if args.size and "openrouter.ai" in p["base"]:
            w, _, h = args.size.partition("x")
            if w and h:
                body["image_config"] = {"aspect_ratio": aspect(int(w), int(h))}
        r = requests.post(p["base"] + "/chat/completions", headers=headers(p), json=body, timeout=TIMEOUT)
        if not r.ok:
            fail(r)
        msg = ((r.json().get("choices") or [{}])[0]).get("message") or {}
        for img in msg.get("images") or []:
            url = (img.get("image_url") or {}).get("url") if isinstance(img, dict) else None
            if url:
                out.append(fetch(url))
        text = msg.get("content")
        if isinstance(text, list):
            for part in text:
                if part.get("type") == "image_url":
                    out.append(fetch((part.get("image_url") or {}).get("url", "")))
                elif part.get("type") == "text":
                    words.append(part.get("text", ""))
        elif isinstance(text, str) and text:
            if not msg.get("images"):
                out.extend(fetch(m) for m in IMG_IN_TEXT.findall(text))
            words.append(IMG_IN_TEXT.sub("[图]", text))
    return out, "\n".join(w for w in words if w.strip())


def aspect(w: int, h: int) -> str:
    from math import gcd
    g = gcd(w, h)
    return f"{w // g}:{h // g}"


def cmd_draw(args):
    p = provider(args.provider)
    api = pick_api(p, args.model, args.api)
    images, words = (draw_chat if api == "chat" else draw_images)(p, args)
    if not images:
        sys.exit("没拿到图。" + (f"模型说：{words}" if words else "换 --api 试试，或者确认这个模型能出图。"))
    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    slug = re.sub(r"[^A-Za-z0-9]+", "-", args.name or args.model.split("/")[-1]).strip("-")[:40]
    for i, raw in enumerate(images, 1):
        path = outdir / f"{stamp}-{slug}-{i}.png"
        save_png(raw, path)
        meta = {"provider": args.provider, "model": args.model, "api": api, "prompt": args.prompt,
                "size": args.size, "refs": args.ref or [], "made": stamp}
        path.with_suffix(".json").write_text(json.dumps(meta, ensure_ascii=False, indent=2))
        print(path)
    if words:
        print("模型的话：" + words)


def save_png(raw: bytes, path: Path):
    try:
        from PIL import Image
        Image.open(io.BytesIO(raw)).save(path)
    except Exception:
        path.write_bytes(raw)


# ---------- cutout ----------

def cmd_cutout(args):
    """把纯色底去掉，变成透明底；--color 给了就把线条整块换成那种颜色（比如书里的金色）。"""
    import numpy as np
    from PIL import Image

    img = np.asarray(Image.open(args.image).convert("RGB")).astype(float)
    if args.bg == "auto":
        edge = np.concatenate([img[0], img[-1], img[:, 0], img[:, -1]])
        bg = np.median(edge, axis=0)
    else:
        bg = np.array([int(args.bg.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)], float)
    dist = np.sqrt(((img - bg) ** 2).sum(axis=2))
    alpha = np.clip((dist - args.tol) / max(1.0, args.soft), 0, 1)
    if args.color:
        c = np.array([int(args.color.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)], float)
        rgb = np.broadcast_to(c, img.shape)
    else:
        # 去掉底色混进来的那部分，边缘才不会带一圈底色
        a = np.maximum(alpha, 1e-3)[..., None]
        rgb = np.clip((img - bg * (1 - a)) / a, 0, 255)
    out = np.dstack([rgb, alpha * 255]).astype("uint8")
    result = Image.fromarray(out, "RGBA")
    if args.trim:
        box = result.getbbox()
        if box:
            result = result.crop(box)
    result.save(args.output)
    print(args.output)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    m = sub.add_parser("models", help="列出模型（默认只列像是能出图的）")
    m.add_argument("provider")
    m.add_argument("--all", action="store_true")
    m.set_defaults(fn=cmd_models)

    d = sub.add_parser("draw", help="画图")
    d.add_argument("provider")
    d.add_argument("model")
    d.add_argument("prompt")
    d.add_argument("-n", type=int, default=1)
    d.add_argument("--size", help="比如 1024x1024、1024x1536")
    d.add_argument("--quality", help="images 接口的 quality（low / medium / high）")
    d.add_argument("--background", help="images 接口的 background（transparent / opaque）")
    d.add_argument("--ref", nargs="+", help="参考图（照着改、照着画）")
    d.add_argument("--api", choices=["images", "chat"])
    d.add_argument("--name", help="文件名里用的短名字")
    d.add_argument("-o", "--out", default="imagegen-out")
    d.set_defaults(fn=cmd_draw)

    c = sub.add_parser("cutout", help="纯色底去掉变透明，可以顺便换色")
    c.add_argument("image")
    c.add_argument("-o", "--output", required=True)
    c.add_argument("--bg", default="auto", help="底色 #rrggbb，默认看四边")
    c.add_argument("--tol", type=float, default=18, help="离底色多近算底")
    c.add_argument("--soft", type=float, default=60, help="边缘过渡的宽度")
    c.add_argument("--color", help="线条整块换成这个颜色 #rrggbb")
    c.add_argument("--trim", action="store_true", help="裁掉四周透明的边")
    c.set_defaults(fn=cmd_cutout)

    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
