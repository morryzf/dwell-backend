"""睡前故事书页的纸纹：生成两张能无缝铺开的 512×512 纸（白天、夜里），放进 Assets 的 PaperDay / PaperNight（按 @2x 用）。
跑法：python ios/tools/paper_texture.py（要 numpy、Pillow）。改了参数重跑一次就行，app 里直接用图。"""
import os
import numpy as np
from PIL import Image
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Dwell", "Assets.xcassets")
N = 512
def band(lo, hi, seed):
    r = np.random.default_rng(seed)
    f = np.fft.fft2(r.standard_normal((N, N)))
    ky, kx = np.meshgrid(np.fft.fftfreq(N), np.fft.fftfreq(N), indexing='ij')
    k = np.hypot(kx, ky) * N
    m = np.exp(-(k / hi) ** 2) * (1 - np.exp(-(k / max(lo, 1e-3)) ** 2))
    out = np.real(np.fft.ifft2(f * m)); return out / out.std()
# fibers: stretched noise
def fibers(seed):
    r = np.random.default_rng(seed)
    f = np.fft.fft2(r.standard_normal((N, N)))
    ky, kx = np.meshgrid(np.fft.fftfreq(N), np.fft.fftfreq(N), indexing='ij')
    k = np.hypot(kx * 0.25, ky * 1.6) * N
    m = np.exp(-(k / 40) ** 2) * (1 - np.exp(-(k / 8) ** 2))
    out = np.real(np.fft.ifft2(f * m)); return out / out.std()
mott = band(0.5, 6, 1)          # big soft blotches
cloud = band(4, 30, 2)          # medium
grain = band(60, 260, 3)        # fine tooth
fib = fibers(4)
for name, base, amp in [("day", (243, 232, 215), 1.0), ("night", (44, 37, 33), 0.55)]:
    L = 0.011 * mott + 0.007 * cloud + 0.012 * grain + 0.008 * fib
    spots = np.clip(band(3, 22, 5) - 2.6, 0, None) * 0.03  # faint foxing
    b = np.array(base, np.float32) / 255
    warm = np.array([0.0, 0.25, 0.75]) if name == "day" else np.array([0.0, 0.3, 0.6])
    img = b[None, None] * (1 + amp * L[..., None]) - amp * spots[..., None] * (0.6 + warm)[None, None]
    Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).save(os.path.join(OUT, f"Paper{name.title()}.imageset", f"paper-{name}.png"), optimize=True)
print("ok")
