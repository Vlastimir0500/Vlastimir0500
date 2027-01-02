"""Composite the black hole, landscape and title; write PNG frames for encoding."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from blackhole import H, LOOP, W, Renderer, tonemap

FPS = 15


def title(font):
    S = 4
    im = Image.new("L", (W * S, H * S)); d = ImageDraw.Draw(im)
    f = ImageFont.truetype(str(font), 106 * S); f.set_variation_by_axes([800])
    d.text((50 * S, 164 * S), "Vlastimir", font=f, fill=255, anchor="ls")
    g = ImageFont.truetype(str(font), 27 * S); g.set_variation_by_axes([500])
    d.text((57 * S, 200 * S), "Computational Engineer & Student Researcher", font=g, fill=255, anchor="ls")
    return np.asarray(im.resize((W, H), Image.LANCZOS), np.float32) / 255


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("land", type=Path); ap.add_argument("out", type=Path); ap.add_argument("font", type=Path)
    ap.add_argument("--frames", type=int, nargs="*")
    a = ap.parse_args(); a.out.mkdir(parents=True, exist_ok=True)
    R, T = Renderer(), title(a.font)
    halo = cv2.GaussianBlur(T, (0, 0), 9) * .55
    yy = np.arange(H, dtype=np.float32)[:, None, None]
    for f in a.frames if a.frames else range(int(FPS * LOOP)):
        bh = R.frame(f / FPS)
        land = cv2.imread(str(a.land / f"{f:04d}.png"), -1).astype(np.float32) / 65535
        al = land[..., 3:]
        rgb = np.where(land[..., :3] <= .04045, land[..., :3] / 12.92, ((land[..., :3] + .055) / 1.055) ** 2.4)[..., ::-1]
        # faint forward-scattered glow just above the skyline separates the ranges from space
        haze = cv2.GaussianBlur((1 - al[..., 0]) * bh.mean(-1), (0, 0), 26)[..., None] * np.array([.10, .09, .20], np.float32)
        im = bh * (1 - al) + rgb * al * 1.0 + haze * al * .30
        im = tonemap(im) * (1 - halo[..., None])
        im = im * (1 - T[..., None]) + T[..., None]
        cv2.imwrite(str(a.out / f"{f:04d}.png"), (np.clip(im[..., ::-1], 0, 1) * 255 + .5).astype(np.uint8))


if __name__ == "__main__":
    main()
