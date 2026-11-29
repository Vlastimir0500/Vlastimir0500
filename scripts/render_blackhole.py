"""Offline thin-disk image synthesis using a tabulated Schwarzschild null orbit.

The orbit is spherical. Disk rotation, emission, thickness and the asymmetric
transfer function are artistic approximations, not a Kerr spacetime solver.
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "assets/astrophysics"
SETTINGS = json.loads((ROOT / "config/optics.json").read_text())
COLORS = json.loads((ROOT / "config/theme.json").read_text())["colors"]
W, H = SETTINGS["black_hole"]["size"]
NFRAMES = SETTINGS["black_hole"]["frames"]
TAU = math.tau


def ray_table():
    """Integrate u'' + u = 1.5 u² in Schwarzschild-radius units, using RK4."""
    b = np.linspace(0.015, 18, 6800)
    dphi = 0.004
    u = np.full_like(b, 1 / 180.0)
    v = np.sqrt(1 / b**2 - u**2 + u**3)
    table = []
    active = np.ones_like(b, dtype=bool)
    for _ in range(1600):
        table.append(np.where(active, u, -1.0).astype(np.float32))
        a1 = -u + 1.5 * u**2
        u2 = u + dphi * v / 2
        a2 = -u2 + 1.5 * u2**2
        u3 = u + dphi * (v + dphi * a1 / 2) / 2
        a3 = -u3 + 1.5 * u3**2
        u4 = u + dphi * (v + dphi * a2 / 2)
        a4 = -u4 + 1.5 * u4**2
        u += dphi * (v + dphi * (a1 + a2 + a3) / 6)
        v += dphi * (a1 + 2 * a2 + 2 * a3 + a4) / 6
        active &= (u > 0) & (u < 1.001)
        u[~active] = v[~active] = 0
    return np.stack(table), b, dphi


def disk_intersections():
    """Trace the primary and strongly bent secondary images through disk layers."""
    y, x = np.mgrid[:H, :W]
    screen_x = (x - W * 0.50) / 27.6
    screen_y = (H * 0.455 - y) / 27.6
    roll = np.deg2rad(SETTINGS["roll_degrees"])
    sx = screen_x * np.cos(roll) + screen_y * np.sin(roll)
    sy = -screen_x * np.sin(roll) + screen_y * np.cos(roll)
    impact = np.hypot(sx, sy).clip(0.02)
    ex, ey = sx / impact, sy / impact
    incl = np.deg2rad(SETTINGS["camera_inclination_degrees"])
    nz, ny = np.cos(incl), np.sin(incl)
    phi = np.arctan2(nz, -ny * ey)
    amplitude = np.hypot(nz, ny * ey)
    table, b, dphi = ray_table()
    at_b = ((impact - b[0]) / (b[1] - b[0])).clip(0, len(b) - 2)
    ib = at_b.astype(int)
    fb = at_b - ib
    sheets = []
    for winding, weight in [(0, 1.0), (1, 0.39)]:
        for opening, fraction in [(-0.035, 0.19), (-0.015, 0.20), (0, 0.24),
                                  (0.015, 0.20), (0.035, 0.17)]:
            angle = phi + winding * np.pi - np.arcsin(opening / amplitude)
            at_p = np.clip(angle / dphi, 0, len(table) - 2)
            ip = at_p.astype(int)
            fp = at_p - ip
            inv = ((table[ip, ib] * (1 - fb) + table[ip, ib+1] * fb) * (1 - fp)
                   + (table[ip+1, ib] * (1 - fb) + table[ip+1, ib+1] * fb) * fp)
            radius = 1 / np.maximum(inv, 0.01)
            valid = (radius > 2.73) & (radius < 15.8)
            z = np.cos(angle)
            dx = ex * np.sin(angle)
            dy = nz * ey * np.sin(angle) - ny * z
            theta = np.arctan2(dy, dx)
            r = radius[valid].astype(np.float32)
            t = theta[valid].astype(np.float32)
            # The near side obscures the secondary image at the disk crossing.
            depth = np.where((winding == 1) & (ey[valid] < -0.32), 0.22, 1)
            taper = (1 - np.exp(-2.7 * (r-2.73))) * np.clip((15.8-r)/3, 0, 1)**2
            velocity = 0.72 / np.sqrt(r)
            boost = (1 / (1 + velocity * np.cos(t) * ny))**2.9
            strength = (weight * fraction * depth * taper * (3.2/r)**1.60 * boost)
            sheets.append((np.flatnonzero(valid), r, t, strength.astype(np.float32)))
    return sheets, impact, ex


def plasma(r, theta, phase):
    """Closed orbital modes at integer temporal frequencies, sheared in radius."""
    lnr = np.log(r)
    wind = theta + 3.1 * lnr
    ripple = (0.62*np.sin(3*theta - phase + 1.9*lnr)
              + 0.27*np.sin(7*theta - 2*phase - 2.4*lnr)
              + 0.12*np.sin(13*theta - 3*phase + 4*lnr))
    warp = 1.55*ripple + 0.68*np.sin(5*lnr + theta)
    filaments = (0.52*np.sin(23*lnr + 3*wind - phase + warp)
                 + 0.33*np.sin(53*lnr + 5*wind - 2*phase + 2.5*warp)
                 + 0.20*np.sin(99*lnr + 7*wind - 2*phase + 3.1*warp)
                 + 0.10*np.sin(178*lnr + 8*wind - 3*phase + 4.2*warp))
    # Additional inner modes rotate faster and fade into slower outer material.
    inner = np.exp(-0.48 * (r-2.73))
    streak = np.maximum(0, np.sin(7*theta-3*phase+5.6*lnr + warp))**13
    sparks = (np.maximum(0, np.cos(19*theta-3*phase+9*lnr+warp))**38
              * np.maximum(0, np.sin(46*lnr+warp))**11)
    return np.exp(0.80*filaments + 0.33*ripple) * (1+0.45*inner*streak+0.86*sparks)


def starfield(impact, ex):
    rng = np.random.default_rng(500)
    sky = np.zeros((H, W, 3), dtype=np.float32)
    sky[:] = [2, 3, 5]
    for x, y, luminosity in zip(rng.uniform(0, W, 390), rng.uniform(0, H, 390),
                                 rng.uniform(0, 1, 390)**4):
        # Small radial displacements stretch the field near the apparent shadow.
        cx, cy = W*0.50, H*0.455
        r = max(1, np.hypot(x-cx, y-cy))
        angle = np.arctan2(y-cy, x-cx)
        r = 0.5*(r+np.sqrt(r*r+4*40**2))
        px, py = round(cx+r*np.cos(angle)), round(cy+r*np.sin(angle))
        if 1 < px < W-1 and 1 < py < H-1 and impact[py, px] > 2.67:
            sky[py, px] += np.array([99, 112, 133])*(0.10+luminosity)
            sky[py, px-1:px+2] += np.array([8, 11, 15])*luminosity
    return sky


def overlay(image):
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default
    label = "V L A S T I M I R"
    draw.text((W//2, 335), label, anchor="mt", font=font(size=34), fill=COLORS["ivory"],
              stroke_width=0)
    draw.text((W//2, 381), "RESEARCH  ·  COMPUTATION  ·  INTELLIGENCE", anchor="mt",
              font=font(size=15), fill=COLORS["secondary"])
    draw.line((25,24,46,24), fill=COLORS["copper"], width=2)
    draw.text((55, 17), "ILLUSTRATIVE OPTICS", font=font(size=15), fill=COLORS["secondary"])
    draw.text((W-25, 17), f'i = {SETTINGS["camera_inclination_degrees"]}°',
              anchor="rt", font=font(size=15), fill=COLORS["secondary"])
    for x, shift in [(13, 1), (W-14, -1)]:
        for y in range(70, 315, 20):
            tick = 7 if (y-70) % 80 == 0 else 3
            draw.line((x, y, x+shift*tick, y), fill=COLORS["border"])
    return image


def render(index, sheets, impact, ex, sky):
    phase = TAU * index / NFRAMES
    flux = np.zeros(W*H, np.float32)
    for indices, r, theta, strength in sheets:
        flux[indices] += strength * plasma(r, theta, phase)
    flux = flux.reshape(H, W)
    # Condensed higher-order images near the critical impact parameter.
    ring = np.exp(-((impact - 2.60) / 0.030)**2) * (0.08+0.11*(1-ex))
    flux += ring
    grain = (np.sin(12.831*np.arange(W)[None,:]+33.198*np.arange(H)[:,None])*437.1) % 1
    warmth = np.stack([1-np.exp(-2.45*flux), 1-np.exp(-1.12*flux**1.13),
                       1-np.exp(-0.52*flux**1.26)], axis=-1)
    hot = np.uint8(255*np.clip(warmth, 0, 1))
    glow = Image.fromarray(hot)
    near = np.asarray(glow.filter(ImageFilter.GaussianBlur(3)), dtype=np.float32)
    far = np.asarray(glow.filter(ImageFilter.GaussianBlur(15)), dtype=np.float32)
    field = (sky * np.exp(-3*flux[:,:,None]) + hot + near*0.17 + far*0.35 + grain[:,:,None]*0.9)
    # Preserve a photographic black at the centre; direct foreground disk still emits.
    field[(impact < 2.54) & (flux < .0001)] *= 0.13
    return overlay(Image.fromarray(np.uint8(np.clip(field, 0, 255))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--poster", action="store_true", help="Only render frame zero")
    args = parser.parse_args()
    DEST.mkdir(parents=True, exist_ok=True)
    sheets, impact, ex = disk_intersections()
    sky = starfield(impact, ex)
    first = render(0, sheets, impact, ex, sky)
    first.save(DEST / "singularity.png", optimize=True)
    if args.poster:
        return
    palette = first.quantize(colors=224, method=Image.Quantize.MEDIANCUT)
    frames = [first.quantize(palette=palette, dither=Image.Dither.NONE)]
    for i in range(1, NFRAMES):
        frame = render(i, sheets, impact, ex, sky)
        frames.append(frame.quantize(palette=palette, dither=Image.Dither.NONE))
    frames[0].save(DEST / "singularity.gif", save_all=True, append_images=frames[1:],
                   loop=0, duration=SETTINGS["black_hole"]["frame_ms"], disposal=1, optimize=True)


if __name__ == "__main__":
    main()
