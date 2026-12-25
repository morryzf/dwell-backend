"""化开笔丝，快的那一份：算法跟 ictus.solve 一样，里头那一圈用 C 走 (kuw.c)。编不出来的机器走 ictus.solve，慢几秒。"""
import ctypes
import math
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ictus import solve, tensor

HERE = os.path.dirname(os.path.abspath(__file__))


def _lib():
    """kuw.c 头一次用的时候编一份，放在 ~/Library/Caches，改过再编。只在 Mac 上编；别的系统、没有 clang 的时候回 None。

    Dwell 改：Linux 上不在画的时候现编（画室里没有编译器、也写不了这个目录），
    用部署时编好放在旁边的 kuw.so（deploy.sh 里 cc -O3 -shared -fPIC ... -lm 那一步）；没有就走纯 Python。"""
    if sys.platform.startswith("linux"):
        o = os.path.join(HERE, "kuw.so")
        return ctypes.CDLL(o) if os.path.exists(o) and os.path.getmtime(o) >= os.path.getmtime(os.path.join(HERE, "kuw.c")) else None
    if sys.platform != "darwin": return None
    c = os.path.join(HERE, "kuw.c"); d = os.path.expanduser("~/Library/Caches/impasto"); o = os.path.join(d, "kuw.dylib")
    if not os.path.exists(o) or os.path.getmtime(o) < os.path.getmtime(c): os.makedirs(d, exist_ok=True); subprocess.run(["clang", "-arch", "x86_64", "-arch", "arm64", "-O3", "-ffast-math", "-shared", "-o", o, c], check=True, capture_output=True)
    return ctypes.CDLL(o)


try: L = _lib()
except (OSError, subprocess.CalledProcessError): L = None
FP = ctypes.POINTER(ctypes.c_float)
if L: L.init(); L.kuw.argtypes = [FP, FP, FP, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_float, ctypes.c_int, ctypes.c_int, FP]


def kuw(c, th, an, R, n=6):
    c, th, an = [np.ascontiguousarray(a, np.float32) for a in (c, th, an)]; h, w = th.shape; o = np.empty((h, w, 3), np.float32); p = lambda a: a.ctypes.data_as(FP); e = np.linspace(0, h, n * 4 + 1).astype(int)
    with ThreadPoolExecutor(n) as ex: list(ex.map(lambda j: L.kuw(p(c), p(th), p(an), h, w, int(math.ceil(R * 1.6)), float(R), int(e[j]), int(e[j + 1]), p(o)), range(n * 4)))
    return o


def solvo(im, R=2.6, mix=.72, n=6):
    if L is None: print("没有 C 编译器，这一步走纯 Python，慢几秒"); return solve(im, R, mix)
    a = np.asarray(im, np.float32) / 255; al = a[..., 3]; i = ndi.distance_transform_edt(al < .05, return_distances=False, return_indices=True); c = a[..., :3][i[0], i[1]]; ys, xs = np.nonzero(al > .02); y0, y1, x0, x1 = max(0, ys.min() - 12), ys.max() + 12, max(0, xs.min() - 12), xs.max() + 12; q = c[y0:y1, x0:x1]; th, an = tensor(q, 1.2, 4.0); k = kuw(q, th, an, R, n); c = c.copy(); c[y0:y1, x0:x1] = q * (1 - mix) + k * mix; return Image.fromarray((np.dstack([c, al]).clip(0, 1) * 255 + .5).astype(np.uint8), "RGBA")
