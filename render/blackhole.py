"""Schwarzschild black hole with a thin, differentially rotating accretion disk.

Every pixel's photon orbit is integrated (u'' = -u + 3/2 rs u^2, units rs = 1).
The orbit is planar, so its intersections with the disk plane happen at known
orbital angles; the direct, secondary and photon-ring images follow without
approximation. Colour and brightness of the gas are artistic: the redshift and
Doppler factor are computed, then softened so both sides of the disk stay visible.
"""
import argparse
from pathlib import Path

import cv2
import numpy as np
from numba import njit, prange

W, H, SS = 1280, 460, 2
LOOP = 20.0                       # seconds
CENTER = (995.0, 193.0)           # shadow centre, from the layout reference
SHADOW = 92.0                     # shadow radius in pixels
DIST = 40.0                       # observer distance in rs
ELEV, ROLL = np.radians(6.5), np.radians(18.5)
R_IN, R_OUT = 2.25, 21.0
FOCAL = SHADOW / (2.598 / DIST)


@njit(parallel=True, fastmath=True, cache=True)
def trace(w, h, ss, cx, cy, f, dist, elev, roll, r_in, r_out):
    hits = np.zeros((h, w, 3, 4), np.float32)        # crossing k: r, phi, g, path length
    sky = np.zeros((h, w, 3), np.float32)            # escaped direction, w=0 if captured
    ce, se, cr, sr = np.cos(elev), np.sin(elev), np.cos(roll), np.sin(roll)
    # camera on +x axis, looking to -x; disk normal tilted in the (x, up) plane and rolled.
    nx, ny, nz = se, -ce * sr, ce * cr
    # disk basis
    ax, ay, az = ce, se * sr, -se * cr                # toward the camera, in the disk
    bx, by, bz = ny * az - nz * ay, nz * ax - nx * az, nx * ay - ny * ax
    for j in prange(h):
        for i in range(w):
            px = ((i + .5) / ss - cx) / f
            py = -((j + .5) / ss - cy) / f
            n = np.sqrt(1 + px * px + py * py)
            dx, dy, dz = -1 / n, px / n, py / n
            s = np.sqrt(dy * dy + dz * dz) + 1e-9     # sine of the angle from the radial
            ty, tz = dy / s, dz / s                   # transverse unit vector
            # position(phi) = r (cos phi X + sin phi T), b = D s / sqrt(1 - 1/D)
            b = dist * s / np.sqrt(1 - 1 / dist)
            u, v = 1 / dist, np.sqrt(max(0., 1 / (b * b) - (1 - 1 / dist) / dist ** 2))
            A, B = nx, ty * ny + tz * nz
            pc = np.arctan2(-A, B)
            while pc <= 0: pc += np.pi
            phi, k, dphi = 0., 0, .02
            esc = False
            while phi < 14.:
                step = dphi
                cross = phi + step >= pc
                if cross: step = pc - phi
                k1u, k1v = v, 1.5 * u * u - u
                u2, v2 = u + .5 * step * k1u, v + .5 * step * k1v
                k2u, k2v = v2, 1.5 * u2 * u2 - u2
                u3, v3 = u + .5 * step * k2u, v + .5 * step * k2v
                k3u, k3v = v3, 1.5 * u3 * u3 - u3
                u4, v4 = u + step * k3u, v + step * k3v
                k4u, k4v = v4, 1.5 * u4 * u4 - u4
                un = u + step / 6 * (k1u + 2 * k2u + 2 * k3u + k4u)
                vn = v + step / 6 * (k1v + 2 * k2v + 2 * k3v + k4v)
                if un <= 0:
                    phi += step * u / (u - un); esc = True
                    break
                u, v = un, vn
                phi += step
                if u > 1: break
                if cross:
                    r = 1 / u
                    if r_in < r < r_out and k < 3:
                        c, sn = np.cos(phi), np.sin(phi)
                        X, Y, Z = r * c, r * sn * ty, r * sn * tz
                        pa = X * ax + Y * ay + Z * az
                        pb = X * bx + Y * by + Z * bz
                        # Keplerian Doppler and gravitational shift
                        om = np.sqrt(.5 / r ** 3)
                        # angular momentum of the photon along the disk axis: L = X x T * b
                        lz = -b * (-tz * ny + ty * nz)
                        g = np.sqrt(max(1e-4, 1 - 1.5 / r)) / (1 - om * lz)
                        hits[j, i, k, 0] = r
                        hits[j, i, k, 1] = np.arctan2(pb, pa)
                        hits[j, i, k, 2] = g
                        drdp = -v / (u * u)
                        mu = abs(r * (c * B - sn * A)) / np.sqrt(drdp * drdp + r * r)
                        hits[j, i, k, 3] = (.30 / max(mu, .06)) ** .60
                        k += 1
                    pc += np.pi
            if esc:
                c, sn = np.cos(phi), np.sin(phi)
                sky[j, i, 0], sky[j, i, 1], sky[j, i, 2] = c, sn * ty, sn * tz
    return hits, sky


def periodic_noise(h, w, cy, cx, rng):
    """Gaussian noise, periodic in x, with chosen correlation lengths."""
    n = rng.standard_normal((h, w)).astype(np.float32)
    fy, fx = np.fft.fftfreq(h)[:, None], np.fft.rfftfreq(w)[None]
    f = np.fft.irfft2(np.fft.rfft2(n) * np.exp(-2 * np.pi ** 2 * ((fy * cy) ** 2 + (fx * cx) ** 2)), (h, w))
    return ((f - f.mean()) / f.std()).astype(np.float32)


def disk_texture(seed, h=1024, w=2048):
    rng = np.random.default_rng(seed)
    t = (.50 * periodic_noise(h, w, 1.6, 150, rng) + .45 * periodic_noise(h, w, 5, 210, rng)
         + .45 * periodic_noise(h, w, 20, 120, rng) + .22 * periodic_noise(h, w, .9, 60, rng))
    return np.exp(.80 * t - .15).astype(np.float32)


@njit(parallel=True, fastmath=True, cache=True)
def shade(hits, tex, ramp, t, loop, cycles, r_in, r_out, specks):
    h, w = hits.shape[:2]
    th, tw = tex.shape[1:]
    out = np.zeros((h, w, 4), np.float32)             # rgb and remaining transmission
    lr0, lr1 = np.log(r_in), np.log(r_out)
    T = loop / cycles
    for j in prange(h):
        for i in range(w):
            trans = 1.
            for k in range(3):
                r = hits[j, i, k, 0]
                if r == 0: break
                phi, g = hits[j, i, k, 1], hits[j, i, k, 2]
                q = (np.log(r) - lr0) / (lr1 - lr0)
                om = .62 * (3. / r) ** 1.5
                d = 0.
                for m in range(2):                     # two cross-faded advection phases
                    p = (t / T + .5 * m) % 1.
                    wt = .5 - .5 * np.cos(2 * np.pi * p)
                    a = (phi + om * (p - .5) * T + .9 * np.log(r)) / (2 * np.pi)
                    x, y = (a % 1.) * tw, q * (th - 1)
                    x0, y0 = int(x), int(y)
                    fx, fy = x - x0, y - y0
                    x1, y1 = (x0 + 1) % tw, min(y0 + 1, th - 1)
                    x0 %= tw
                    d += wt * ((tex[m, y0, x0] * (1 - fx) + tex[m, y0, x1] * fx) * (1 - fy)
                               + (tex[m, y1, x0] * (1 - fx) + tex[m, y1, x1] * fx) * fy)
                edge = min(1., (r - r_in) / .35) * max(0., 1 - q) ** .95
                pulse = 1 + .05 * np.sin(2 * np.pi * (2 * t / loop) + phi)
                em = d * edge * (2.4 / r) ** 1.22 * 1.55 * pulse
                for s in range(specks.shape[0]):       # clumps spiralling to the inner edge
                    life = (t / loop * 2 + specks[s, 0]) % 1.
                    rs = 9.5 - 7.1 * life ** 1.3
                    if abs(r - rs) < .25:
                        ps = specks[s, 1] - 2 * np.pi * (1.5 * life + 1.6 * life ** 3)
                        dp = (phi - ps + np.pi) % (2 * np.pi) - np.pi
                        if 0 < dp < .5:
                            em += 2.2 * np.exp(-((r - rs) / .045) ** 2 - dp * 9) * np.sin(np.pi * life)
                em *= max(.25, g) ** 1.7 * hits[j, i, k, 3]
                c = min(.999, q * .92 + .10 * (1. - g)) * 255
                c = max(0., c)
                c0 = int(c); fc = c - c0
                for ch in range(3):
                    out[j, i, ch] += trans * em * (ramp[c0, ch] * (1 - fc) + ramp[min(255, c0 + 1), ch] * fc)
                trans *= np.exp(-.55 * d * edge)
            out[j, i, 3] = trans
    return out


def ramp():
    stops = [(0, (.92, .86, 1.0)), (.14, (.70, .62, 1.0)), (.32, (.56, .40, 1.0)),
             (.55, (.50, .25, .95)), (.78, (.30, .20, .80)), (1, (.13, .13, .52))]
    x = np.linspace(0, 1, 256)
    return np.stack([np.interp(x, [s[0] for s in stops], [s[1][c] for s in stops]) for c in range(3)], 1).astype(np.float32)


class Sky:
    """Star field and nebula on the image plane at infinity, sampled through the lens."""
    def __init__(self, sky, seed=5):
        # direction -> plate coordinate (stereographic, so strongly bent rays stay continuous)
        self.scale, self.pad = 2, 260
        self.mask = (sky != 0).any(-1)
        d = np.minimum(1 - sky[..., 0], 2)
        rho = np.hypot(sky[..., 1], sky[..., 2])
        k = np.minimum(2 / np.maximum(d, 1e-3), 8 / np.maximum(rho, 1e-3))
        x, y = sky[..., 1] * k * FOCAL + CENTER[0], -sky[..., 2] * k * FOCAL + CENTER[1]
        self.x, self.y = ((v + self.pad) * self.scale for v in (x, y))
        nx, ny = x[40 * SS, 770 * SS], y[40 * SS, 770 * SS]   # plate point seen at the nebula's place
        h, w = (H + 2 * self.pad) * self.scale, (W + 2 * self.pad) * self.scale
        rng = np.random.default_rng(seed)
        stars = np.zeros((h, w, 3), np.float32)
        n = 7600
        ys, xs = rng.integers(3, h - 3, n), rng.integers(3, w - 3, n)
        mag = .05 + .30 * rng.pareto(2.1, n).clip(0, 7)
        tint = np.array([[.62, .74, 1.], [.82, .84, 1.], [.78, .62, 1.], [1, .9, .85]])[rng.choice(4, n, p=[.4, .3, .22, .08])]
        for y, x, m, c in zip(ys, xs, mag, tint):
            stars[y, x] += m * c * 3.0
            if m > 1.2: stars[y, x+1] += m * c * .8
        stars = cv2.GaussianBlur(stars, (0, 0), 1.0) * 1.7
        # nebula around (655, 40) in the layout
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        gx, gy = (xx / self.scale - self.pad - nx) , (yy / self.scale - self.pad - ny)
        u, v = gx * .86 - gy * .5, gx * .5 + gy * .86
        env = np.exp(-(u / 170) ** 2 - (v / 95) ** 2)
        fb = sum(periodic_noise(h, w, s, s, rng) * a for s, a in ((90, .8), (38, .6), (16, .42), (7, .25)))
        fb2 = periodic_noise(h, w, 60, 60, rng)
        cloud = env * np.exp(.75 * fb - .5)
        hue = 1 / (1 + np.exp(-2 * fb2))[..., None]
        neb = cloud[..., None] * (hue * np.array([.52, .20, .50]) + (1 - hue) * np.array([.17, .18, .62])) * .62
        m = 2600
        sy = (self.pad + ny + rng.normal(0, 42, m)) * self.scale; sx = (self.pad + nx + rng.normal(0, 100, m)) * self.scale
        ok = (sy > 2) & (sy < h - 3) & (sx > 2) & (sx < w - 3); sy, sx = sy[ok].astype(int), sx[ok].astype(int)
        knots = np.zeros_like(stars); knots[sy, sx] = (rng.pareto(2.2, len(sy)).clip(0, 6)[:, None] * np.array([.75, .62, 1.]) * 1.6)
        knots = cv2.GaussianBlur(knots, (0, 0), .8) * np.clip(cloud, 0, 1.4)[..., None] * 2
        haze = np.exp(-((xx / self.scale - self.pad - CENTER[0]) / 560) ** 2 - ((yy / self.scale - self.pad - 280) / 260) ** 2)
        base = np.array([.0016, .0018, .0050]) + haze[..., None] * np.array([.0045, .0045, .018])
        self.stars, self.haze = (stars + knots).astype(np.float32), (neb + base).astype(np.float32)
        self.tw = periodic_noise(h // 8, w // 8, 3, 3, rng)
    def frame(self, t, shift):
        a = 2 * np.pi * t / LOOP
        tw = 1 + .30 * np.sin(a * 2 + 5 * self.tw)
        tw = cv2.resize(tw.astype(np.float32), self.stars.shape[1::-1], interpolation=cv2.INTER_LINEAR)
        tex = self.haze + self.stars * tw[..., None]
        x = (self.x + shift * self.scale).astype(np.float32)
        im = cv2.remap(tex, x, self.y.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
        return im * self.mask[..., None]


class Renderer:
    def __init__(self):
        hits, sky = trace(W * SS, H * SS, SS, *CENTER, FOCAL, DIST, ELEV, ROLL, R_IN, R_OUT)
        self.hits, self.sky = hits, Sky(sky)
        dark = ((sky == 0).all(-1) & (hits[:, :, 0, 0] == 0)).astype(np.float32)
        self.dark = cv2.GaussianBlur(cv2.resize(dark, (W // 2, H // 2), interpolation=cv2.INTER_AREA), (0, 0), 1.5)
        self.tex = np.stack([disk_texture(11), disk_texture(23)])
        rng = np.random.default_rng(3)
        self.specks = np.stack([(np.arange(26) + rng.random(26)) / 26, rng.random(26) * 2 * np.pi], 1)
        self.ramp = ramp()

    def frame(self, t):
        """Linear-light image, 1280x460, before the landscape is composited."""
        gas = shade(self.hits, self.tex, self.ramp, t, LOOP, 3, R_IN, R_OUT, self.specks)
        shift = 1.6 * np.sin(2 * np.pi * t / LOOP)
        im = gas[..., :3] + self.sky.frame(t, shift) * gas[..., 3:]
        im = cv2.resize(im, (W, H), interpolation=cv2.INTER_AREA)
        g = cv2.resize(cv2.resize(gas[..., :3], (W, H), interpolation=cv2.INTER_AREA), (W // 2, H // 2), interpolation=cv2.INTER_AREA)
        glow = np.zeros_like(g)
        for s, a in ((3, .20), (10, .13), (32, .11), (80, .10)):
            glow += a * cv2.GaussianBlur(g, (0, 0), s / 2, borderType=cv2.BORDER_REPLICATE)
        glow *= (1 - .72 * self.dark)[..., None]
        return im + cv2.resize(glow, (W, H), interpolation=cv2.INTER_LINEAR) * np.array([.80, .74, 1.15], np.float32)


def tonemap(x):
    x = np.maximum(x, 0) * 1.15
    y = (x * (2.51 * x + .03)) / (x * (2.43 * x + .59) + .14)
    return np.clip(y, 0, 1) ** (1 / 2.2)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path); ap.add_argument("--times", type=float, nargs="*", default=[0.])
    a = ap.parse_args(); a.out.mkdir(parents=True, exist_ok=True)
    R = Renderer()
    for t in a.times:
        cv2.imwrite(str(a.out / f"bh_{t:05.2f}.png"), (tonemap(R.frame(t))[..., ::-1] * 255).astype(np.uint8))
