"""Procedural lunar terrain on a camera-centred polar grid: constant density on screen."""
import numpy as np
from numba import njit, prange

F = 1490.0                        # focal length in pixels, shared with the black hole
HORIZON = 330.0                   # screen row of the horizon
CAM_Z = 0.42                      # camera height above the astronaut's feet
ASTRO = (-2.17, 24.6)             # astronaut position: x (right), y (forward)


@njit(fastmath=True)
def _h(ix, iy, s):
    n = (ix * 374761393 + iy * 668265263 + s * 1442695041) & 0xffffffff
    n = ((n ^ (n >> 13)) * 1274126177) & 0xffffffff
    return ((n ^ (n >> 16)) & 0xffff) / 65535.0 * 2 * np.pi


@njit(fastmath=True)
def perlin(x, y, s):
    x0, y0 = int(np.floor(x)), int(np.floor(y))
    fx, fy = x - x0, y - y0
    u, v = fx ** 3 * (fx * (fx * 6 - 15) + 10), fy ** 3 * (fy * (fy * 6 - 15) + 10)
    def g(ix, iy, dx, dy):
        a = _h(ix, iy, s)
        return np.cos(a) * dx + np.sin(a) * dy
    a, b = g(x0, y0, fx, fy), g(x0 + 1, y0, fx - 1, fy)
    c, d = g(x0, y0 + 1, fx, fy - 1), g(x0 + 1, y0 + 1, fx - 1, fy - 1)
    return 1.45 * ((a + (b - a) * u) * (1 - v) + (c + (d - c) * u) * v)


@njit(fastmath=True)
def fbm(x, y, s, octs, gain):
    a, t = 1., 0.
    for o in range(octs):
        t += a * perlin(x, y, s + o); a *= gain
        x, y = 1.62 * x - 1.18 * y + 3.1, 1.18 * x + 1.62 * y + 7.7
    return t


@njit(fastmath=True)
def ridged(x, y, s, octs):
    a, t, w = .5, 0., 1.
    for o in range(octs):
        n = (1 - abs(perlin(x, y, s + o))) ** 2 * w
        w = min(1., max(0., n * 1.9)); t += a * n; a *= .52
        x, y = 1.62 * x - 1.18 * y + 3.1, 1.18 * x + 1.62 * y + 7.7
    return t


@njit(fastmath=True)
def ss(a, b, x):
    t = min(1., max(0., (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


@njit(fastmath=True)
def rocks(x, y, s, density, size):
    """Half-buried boulders: one rounded, faceted bump per occupied cell."""
    cx, cy = np.floor(x), np.floor(y)
    best = 0.
    for i in range(-1, 2):
        for j in range(-1, 2):
            h1 = _h(int(cx) + i, int(cy) + j, s) / 6.2832; h2 = _h(int(cx) + i, int(cy) + j, s + 7) / 6.2832
            if h1 > density: continue
            h3 = _h(int(cx) + i, int(cy) + j, s + 13) / 6.2832
            px, py = cx + i + .2 + .6 * h2, cy + j + .2 + .6 * h3
            r = size * (.35 + .65 * h3 * h2 + .3 * h1 / density)
            dx, dy = (x - px) / r, (y - py) / (r * (.7 + .5 * h2))
            q = dx * dx + dy * dy + .55 * perlin(x * 3 / size * .35, y * 3 / size * .35, s + 3)
            if q < 1: best = max(best, r * (1 - q) ** .55 * (.55 + .5 * h3))
    return best


@njit(fastmath=True)
def crag(x, y, s, octs, gain):
    """Slope-damped fBm: detail fades on steep flanks, as on eroded rock. Roughly 0..1."""
    t, a, sx, sy, e = .5, .5, 0., 0., 1e-3
    for o in range(octs):
        n = perlin(x, y, s + o)
        dx, dy = (perlin(x + e, y, s + o) - n) / e, (perlin(x, y + e, s + o) - n) / e
        sx += dx * .75; sy += dy * .75
        f = n if o % 2 else .55 * n + .45 * (.45 - 1.6 * np.sqrt(n * n + .006))
        t += a * f / (1 + .55 * (sx * sx + sy * sy)); a *= gain
        x, y = 1.58 * x - 1.22 * y + 3.1, 1.22 * x + 1.58 * y + 7.7
    return t


@njit(parallel=True, fastmath=True)
def height(X, Y, near):
    Z = np.empty_like(X)
    for i in prange(X.shape[0]):
        for j in range(X.shape[1]):
            x, y = X[i, j], Y[i, j]
            d = np.sqrt(x * x + y * y)
            px = 640 + F * x / max(y, .1)
            wx, wy = x + .9 * perlin(x * .2, y * .2, 90), y + .9 * perlin(x * .2, y * .2, 91)
            r = np.sqrt(((x + 1.6) / 5.6) ** 2 + ((y - 25.) / 5.2) ** 2)     # the knoll
            off = ss(.25, 1.2, r)
            z = -1.25 * ss(.15, 1.7, r) - .25 * ss(1.5, 3, r)
            big = crag(wx * .13, wy * .13, 10, 7, .46)
            z += (big - .5) * 3.0 * off
            z += .16 * fbm(wx * .45, wy * .45, 20, 7, .47) * (.5 + .5 * off)
            z += .62 * (crag(wx * .55 + 3, wy * .55, 33, 7, .52) - .5) * (.25 + .75 * off)
            z += rocks(x * .55, y * .55, 50, .30, .42) * (.25 + off) * .9 + rocks(x * 1.7, y * 1.7, 61, .34, .42) * .42 + rocks(x * 5, y * 5, 72, .36, .4) * .13
            z += .012 * fbm(x * 6, y * 6, 40, 4, .55)
            # keep the foreground below the astronaut's feet on screen
            if y < 40:
                cap = CAM_Z - (38. + 22 * ss(.4, 2, r) * ss(30, 16, y)) / F * y + .10 * (1 - off)
                k = .16
                z = -k * np.log(np.exp(-z / k) + np.exp(-cap / k))
            # left foreground massif
            m = np.exp(-((px - 175) / 165.) ** 2) * np.exp(-((y - 42) / 9.) ** 2)
            z += m * (2.5 + 3.6 * (crag(wx * .14 + 1.7, wy * .14, 60, 9, .53) - .5))
            m = np.exp(-((px - 425) / 95.) ** 2) * np.exp(-((y - 34) / 4.) ** 2)
            z += m * (1.0 + 1.5 * (crag(wx * .3, wy * .3, 64, 7, .52) - .5))
            # plain in the middle distance
            md = ss(36, 75, d)
            z += md * (-.9 + 3.4 * (crag(x * .032, y * .032, 70, 10, .54) - .5)) + md * rocks(x * .14, y * .14, 77, .3, .4) * 1.6
            # far ranges
            left = ss(600, -60, px)
            f1 = ss(120, 190, d) * (1 - ss(260, 420, d))
            z += f1 * ((2.5 + 15. * left ** 1.2) * (.45 + 1.15 * crag(x * .0125 + 2.3, y * .0125, 80, 11, .55)) - 2.2)
            right = np.exp(-((px - 905) / 190.) ** 2)
            right2 = ss(980, 1290, px)
            f2 = ss(300, 420, d) * (1 - .6 * ss(800, 1500, d))
            z += f2 * ((3. + 2.0 * right + 15. * right2 + 14 * left) * (.35 + 1.4 * crag(x * .0062 + 7.1, y * .0062, 84, 12, .55)) - 3.)
            Z[i, j] = z
    return Z


def grid(nu=2000, nv=2300):
    """Vertices (nv, nu, 3) relative to the camera's ground point, and quads."""
    px = np.linspace(-150, 1430, nu)
    t = np.linspace(0, 1, nv)
    y = 5.0 * (1500 / 5.0) ** (t ** 1.12)
    Y = np.repeat(y[:, None], nu, 1); X = (px[None] - 640) / F * Y
    return X, Y


def build():
    X, Y = grid()
    Z = height(X, Y, 0.)
    ax, ay = ASTRO
    # feet rest on z = 0: flatten a small pad under the boots
    i = np.argmin(abs(Y[:, 0] - ay)); j = np.argmin(abs(X[i] - ax))
    w = np.exp(-(((X - ax) / .55) ** 2 + ((Y - ay) / .55) ** 2))
    Z = Z - Z[i, j] * np.exp(-(((X - ax) / 5) ** 2 + ((Y - ay) / 5) ** 2))
    Z = Z * (1 - .85 * w)
    return np.stack([X, Y, Z], -1).astype(np.float32)


if __name__ == "__main__":
    import sys
    v = build()
    np.save(sys.argv[1], v); print(v.shape, v[..., 2].min(), v[..., 2].max())
    # skyline check in screen space
    row = HORIZON - (v[..., 2] - CAM_Z) / v[..., 1] * F
    print("skyline", [int(row[:, k].min()) for k in range(100, 2000, 200)])
