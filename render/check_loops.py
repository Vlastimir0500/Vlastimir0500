"""Decode the finished animations: frame count, black corners, and a seam no larger than an ordinary step. check_loops.py [NAME...]"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1] / "assets"
MODELS = ("physics", "neuro", "quantum", "hardware", "crypto", "verify")


def frames(p):
    with Image.open(p) as im:
        for k in range(im.n_frames): im.seek(k); yield np.asarray(im.convert("RGB"), np.float32)


def check(p, count, size):
    first = prev = None; steps = []; n = 0; err = []
    for f in frames(p):
        if first is None: first = f
        else: steps.append(float(np.abs(f - prev).mean()))
        prev = f; n += 1
    seam = float(np.abs(prev - first).mean()); big = max(steps); h, w = first.shape[:2]
    if n != count: err.append(f"{n} frames instead of {count}")
    if (w, h) != size: err.append(f"{w}x{h} instead of {size}")
    if seam > 1.35 * big + .15: err.append(f"visible seam {seam:.2f}, largest step {big:.2f}")
    if np.median(steps) < .02: err.append("no motion")
    if "models" in str(p) and max(first[:6, :6].max(), first[:6, -6:].max()) > 6: err.append("background is not black")
    print(f"{p.name:26} {n:3} frames  {w}x{h}  seam {seam:.2f}  median step {np.median(steps):.2f}  largest {big:.2f}  {'; '.join(err) or 'ok'}", flush=True)
    return [f"{p.name}: {e}" for e in err]


if __name__ == "__main__":
    names = sys.argv[1:] or [*MODELS, "singularity"]; bad = []
    for n in names:
        d, c, sizes = ("banner", 300, ((1280, 460), (720, 259))) if n == "singularity" else ("models", 180, ((600, 344), (360, 268)))
        for suffix, size in zip(("", "-mobile"), sizes):
            bad += check(ROOT / d / f"{n}{suffix}.avif", c, size) + check(ROOT / d / f"{n}{suffix}.webp", c // 2, size)
    sys.exit("\n".join(bad) if bad else 0)
