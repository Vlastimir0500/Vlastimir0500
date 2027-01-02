"""Frames -> animated AVIF (AV1) and WebP, desktop and mobile. Also labels the model tiles and rebuilds in-between landscape frames.

encode.py models NAME FRAMES_DIR | encode.py banner FRAMES_DIR | encode.py inbetween LAND_DIR
"""
import argparse
import os
import subprocess
import tempfile
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
MONO, SANS = ROOT / "assets/fonts/PlexMono-Medium.ttf", ROOT / "assets/fonts/Figtree.ttf"
LABEL = dict(physics=("Computational", "Physics"), neuro=("Neuroscience",), quantum=("Quantum", "Computing"), hardware=("Hardware", "Engineering"), crypto=("Cryptography",), verify=("Formal", "Verification"))
FPS = 15
ONLY = [".avif", ".webp"]


def text_mask(w, h, lines, size, y, lead=1.15, S=4):
    im = Image.new("L", (w * S, h * S)); d = ImageDraw.Draw(im); f = ImageFont.truetype(str(MONO), size * S)
    for k, s in enumerate(lines): d.text((w * S / 2, (y + k * size * lead) * S), s, font=f, fill=255, anchor="mm")
    return np.asarray(im.resize((w, h), Image.LANCZOS), np.float32)[..., None] / 255


def webp(frames, p, fps, quality):
    """Every frame complete. Partial frames skip small differences, and what they skip adds up to a jump when the loop restarts."""
    at = [round(k * 1000 / fps) for k in range(len(frames) + 1)]; im = [Image.fromarray(f[..., ::-1]) for f in frames]
    im[0].save(p, save_all=True, append_images=im[1:], duration=[b - a for a, b in zip(at, at[1:])], loop=0, quality=quality, method=4, kmin=0, kmax=1)


def seamless(frames, p, fps, cq):
    """AVIF for slow scenes full of texture. An ordinary encode spends least on the first and last frames and blends the keyframe with its
    successors, so the two meet with a visible jump. render/loopenc.c (needs a C compiler and libaom) makes both ends the most exact part."""
    h, w = frames[0].shape[:2]; ff = imageio_ffmpeg.get_ffmpeg_exe()
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); subprocess.run(["cc", "-O2", "-Wall", str(ROOT / "render/loopenc.c"), "-o", str(t / "loopenc"), "-laom"], check=True)
        subprocess.run([ff, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-pix_fmt", "yuv420p10le", "-f", "rawvideo", str(t / "in.yuv")], input=b"".join(f.tobytes() for f in frames), check=True)
        with open(t / "in.yuv", "rb") as i, open(t / "out.ivf", "wb") as o: subprocess.run([str(t / "loopenc"), *map(str, (w, h, fps, len(frames), cq, 1, 12, 20, 4))], stdin=i, stdout=o, check=True)
        subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(t / "out.ivf"), "-c", "copy", "-loop", "0", str(p)], check=True)


def encode(frames, out, fps, crf, quality, fine=False):
    """frames: list of uint8 BGR arrays. Single keyframe AVIF keeps the loop seamless and small. WebP is the fallback, at half the frame rate."""
    if fine:
        out.parent.mkdir(parents=True, exist_ok=True)
        if ".avif" in ONLY: seamless(frames, out.with_suffix(".avif"), fps, crf + int(os.environ.get("CRF_SHIFT", 0)))
        if ".webp" in ONLY: webp(frames[::2], out.with_suffix(".webp"), fps / 2, quality)
        print(out.stem, *(f"{out.with_suffix(e).stat().st_size / 1e6:.2f} MB{e}" for e in ONLY), flush=True); return
    h, w = frames[0].shape[:2]; out.parent.mkdir(parents=True, exist_ok=True); ff = imageio_ffmpeg.get_ffmpeg_exe(); raw = b"".join(f.tobytes() for f in frames)
    src = [ff, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-"]
    color = ["-vf", "scale=out_color_matrix=bt709:out_range=tv", "-color_primaries", "bt709", "-color_trc", "iec61966-2-1", "-colorspace", "bt709"]
    jobs = [src + color + ["-c:v", "libaom-av1", "-pix_fmt", "yuv420p", "-cpu-used", "4", "-crf", str(crf + int(os.environ.get("CRF_SHIFT", 0))), "-b:v", "0", "-g", "9999", "-row-mt", "1", "-tiles", "2x1", "-threads", "8", "-loop", "0", str(out.with_suffix(".avif"))],
            src + ["-vf", f"select=not(mod(n\\,2)),setpts=N/({fps / 2}*TB)", "-r", str(fps / 2), "-c:v", "libwebp_anim", "-pix_fmt", "yuv420p", "-quality", str(quality), "-compression_level", "3", "-loop", "0", str(out.with_suffix(".webp"))]]
    jobs = [j for j in jobs if Path(j[-1]).suffix in ONLY]
    ps = [subprocess.Popen(j, stdin=subprocess.PIPE) for j in jobs]
    import threading
    th = [threading.Thread(target=lambda p=p: (p.stdin.write(raw), p.stdin.close())) for p in ps]; [t.start() for t in th]
    [t.join() for t in th]
    if any(p.wait() for p in ps): raise SystemExit(f"Encoding failed: {out}")
    print(out.stem, *(f"{out.with_suffix(e).stat().st_size / 1e6:.2f} MB{e}" for e in (".avif", ".webp")), flush=True)


def read(d, files=None): return [cv2.imread(str(p)) for p in (files or sorted(Path(d).glob("*.png")))]


def models(name, d, out):
    fr = read(d); big, small = [], []; W, H = 600, 344; lab = text_mask(W, H, [" ".join(LABEL[name])], 25, 322); MW, MH = 360, 268; ml = text_mask(MW, MH, LABEL[name], 31, 248 if len(LABEL[name]) == 1 else 211)
    amber = np.array([60, 180, 255], np.float32)
    for f in fr:
        # black point: the background must be exactly black beside its neighbours
        f = np.clip((f.astype(np.float32) - 3) * (255 / 252), 0, 255); c = np.zeros((H, W, 3), np.float32); c[2:302] = f; yy = np.ones((H, 1, 1), np.float32); yy[292:302, 0, 0] = np.linspace(1, 0, 10); c *= yy
        big.append((c * (1 - lab) + amber * lab + .5).astype(np.uint8))
        s = cv2.resize(f[:, 50:550], (MW, 216), interpolation=cv2.INTER_AREA); m = np.zeros((MH, MW, 3), np.float32); k = 192 if len(LABEL[name]) == 2 else 216; m[:k] = s[:k] if k == 216 else cv2.resize(s, (MW, 216))[12:204]
        small.append((m * (1 - ml) + amber * ml + .5).astype(np.uint8))
    encode(big, out / name, FPS, 34, 40); encode(small, out / f"{name}-mobile", FPS, 34, 32)


def banner(d, out):
    fr = read(d); encode(fr, out / "singularity", FPS, 20, 38, fine=True)
    # mobile: a tighter crop with its own title, so the name stays legible at 340 CSS pixels
    small = [cv2.resize(f, (720, 259), interpolation=cv2.INTER_AREA) for f in fr]; encode(small, out / "singularity-mobile", FPS, 20, 50, fine=True)


def inbetween(d):
    """Fill missing frames from path-traced keyframes: dense flow between neighbours (motion is under a pixel), then a motion-compensated blend."""
    d = Path(d); N = 300; keys = sorted(int(p.stem) for p in d.glob("*.png") if int(p.stem) % 4 == 0); assert keys == list(range(0, N, 4)), len(keys)
    im = {k: cv2.imread(str(d / f"{k:04d}.png"), -1).astype(np.float32) for k in keys}; dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    g = {k: (np.clip((v[..., :3].mean(-1) / 65535) ** .6 * .85 + v[..., 3] / 65535 * .15, 0, 1) * 255).astype(np.uint8) for k, v in im.items()}; h, w = g[0].shape; yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); big = 0
    for a in keys:
        b = (a + 4) % N; f, r = dis.calc(g[a], g[b], None), dis.calc(g[b], g[a], None); big = max(big, float(np.percentile(np.hypot(*np.moveaxis(f, -1, 0)), 99)))
        f, r = (cv2.GaussianBlur(np.clip(q, -4, 4), (0, 0), 3) for q in (f, r))
        for s in (1, 2, 3):
            t = s / 4; A = cv2.remap(im[a], xx - t * f[..., 0], yy - t * f[..., 1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE); B = cv2.remap(im[b], xx - (1 - t) * r[..., 0], yy - (1 - t) * r[..., 1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
            cv2.imwrite(str(d / f"{a + s:04d}.png"), np.clip(A * (1 - t) + B * t, 0, 65535).astype(np.uint16))
    print(f"filled; 99th percentile motion between keyframes {big:.2f} px")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what"); ap.add_argument("args", nargs="+"); ap.add_argument("--out", type=Path, default=ROOT / "assets"); ap.add_argument("--only", choices=ONLY[:]); a = ap.parse_args()
    if a.only: ONLY[:] = [a.only]
    if a.what == "models": models(a.args[0], a.args[1], a.out / "models")
    elif a.what == "banner": banner(a.args[0], a.out / "banner")
    else: inbetween(a.args[0])
