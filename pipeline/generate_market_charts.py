"""Market panel and ticker from data/market_snapshot.json. Draws observed values only."""
import argparse
import json
import math
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from svgkit import ADV, C, ROOT, document, path, rect, text, write

CONFIG = json.loads((ROOT / "config/markets.json").read_text(encoding="utf-8"))
SWATCH = ["#FFB43C", "#6F7DFF", "#F0344E"]
SLOT = 14.0                                                     # seconds per instrument


def fmt(v, d): return f"{v:,.{d}f}"


def money(i, v): return (i["unit"] if i["unit"] == "$" else "") + fmt(v, i["digits"]) + ("%" if i["unit"] == "%" else "")


def change(i):
    d = i["price"] - i["previous"]
    return d, (d / i["previous"] * 100 if i["previous"] else 0.)


def moved(i):
    """Relative change, or basis points for a yield."""
    d, p = change(i); return f"{d * 100:+.0f}bp" if i["unit"] == "%" else f"{p:+.2f}%"


def label(t, step): return f"{t:,.{max(0, min(3, -math.floor(math.log10(step)) + (abs(step / 10 ** math.floor(math.log10(step)) - 2.5) < .01)))}f}"


def sma(c, n): return [sum(c[k - n + 1:k + 1]) / n if k >= n - 1 else None for k in range(len(c))]


def ticks(lo, hi, n):
    raw = (hi - lo) / n; m = 10 ** math.floor(math.log10(raw)); step = next(s * m for s in (1, 2, 2.5, 5, 10) if s * m >= raw)
    k = math.ceil(lo / step); out = []
    while k * step <= hi: out.append(k * step); k += 1
    return out


def age_label(snap):
    return "STALE" if snap["stale"] else "CURRENT"


def chart(i, x, y, w, h, n, k, slots, mobile=False):
    """One instrument: weekly candles, two moving averages, weekly range bars, axes. A screen-coloured cover slides off to play the history back."""
    bars = i["bars"]; closes = [b[4] for b in bars]; (f, z0) = CONFIG["sma"]; s20, s50 = sma(closes, f)[-n:], sma(closes, z0)[-n:]; bars = bars[-n:]
    vh = h * .17; ph = h - vh - 10; lo = min(b[3] for b in bars); hi = max(b[2] for b in bars)
    for s in (s20, s50):
        v = [q for q in s if q is not None]
        if v: lo, hi = min(lo, *v), max(hi, *v)
    pad = (hi - lo) * .04; lo -= pad; hi += pad; Y = lambda v: y + ph * (1 - (v - lo) / (hi - lo)); step = w / n; X = lambda j: x + step * (j + .5); vm = max(b[5] for b in bars) or 1
    up, dn, vu, vd = [], [], [], []
    for j, (_, o, hh, l, c, v) in enumerate(bars):
        cx, bw = X(j), step * .62; a, b = Y(max(o, c)), Y(min(o, c)); d = f"M{cx:.1f} {Y(hh):.1f}V{Y(l):.1f}M{cx - bw / 2:.1f} {a:.1f}h{bw:.1f}v{max(1.2, b - a):.1f}h{-bw:.1f}z"
        (up if c >= o else dn).append(d); z = vh * v / vm; (vu if c >= o else vd).append(f"M{cx - bw / 2:.1f} {y + h:.1f}h{bw:.1f}v{-max(.6, z):.1f}h{-bw:.1f}z")
    g = [path("".join(up), "green", 1.1, "green"), path("".join(dn), "red", 1.1, "red"), path("".join(vu), None, fill="#3C9A4C"), path("".join(vd), None, fill="#C9404C")]
    for s, col, wd in ((s50, "#8A6BFF", 1.3), (s20, C["amber"], 1.8)):
        pts = [f"{X(j):.1f} {Y(v):.1f}" for j, v in enumerate(s) if v is not None]
        if len(pts) > 1: g.append(path("M" + "L".join(pts), col, wd))
    cover = f'<g class="r{k}"><rect x="{x - 1:.1f}" y="{y - 4}" width="{w + 4:.1f}" height="{h + 8}" fill="#000"/><path d="M{x - 1:.1f} {y}V{y + h}" stroke="{C["amber"]}" stroke-width="1.4" class="sl"/></g>'
    # grid sits above the cover so the instrument looks powered on before data arrives
    gs = [f"M{x:.1f} {Y(t):.1f}H{x + w:.1f}" for t in ticks(lo, hi, 5 if not mobile else 3)] + [f"M{x + step * q:.1f} {y}V{y + h}" for q in range(0, n + 1, 8)]
    ax = [path("".join(gs), C["grid"], .9, extra=' stroke-dasharray="2.5 3" opacity=".75"'), path(f"M{x} {y}h{w}v{h}h{-w}z", C["grid"], .9, extra=' stroke-dasharray="2.5 3"')]
    fs = 12 if not mobile else 21
    tk = ticks(lo, hi, 5 if not mobile else 3); sp = tk[1] - tk[0] if len(tk) > 1 else 1
    for t in tk: ax.append(text(x + w + 7, Y(t) + fs * .35, label(t, sp), fs, "#C98F34"))
    if not mobile:
        for q in range(4, n - 3, 12): ax.append(text(X(q), y + h + 16, datetime.strptime(bars[q][0], "%Y-%m-%d").strftime("%b %y").upper(), 12, "#C98F34", "middle"))
    last = Y(i["price"]); col = "green" if change(i)[0] >= 0 else "red"
    tag = f'<g class="t{k}">' + path(f"M{x:.1f} {last:.1f}H{x + w:.1f}", col, .9, extra=' stroke-dasharray="5 4" opacity=".8"') + rect(x + w + 2, last - fs * .8, (62 if not mobile else 92), fs * 1.5, col) + text(x + w + 7, last + fs * .36, fmt(i["price"], i["digits"] if i["price"] < 1000 else 0), fs, "bg") + "</g>"
    clip = f'<clipPath id="k{k}"><rect x="{x - 2:.1f}" y="{y - 5}" width="{w + 4:.1f}" height="{h + 10}"/></clipPath>'
    return f'{clip}<g clip-path="url(#k{k})">{"".join(g)}{cover}</g>' + "".join(ax) + tag, bars


def css_slots(n, w):
    T = n * SLOT; out = ["@keyframes sl{0%,100%{opacity:1}50%{opacity:.35}}.sl{animation:sl .5s infinite}@keyframes pu{0%,100%{opacity:1}50%{opacity:.25}}.pu{animation:pu 1.8s infinite}"]
    for k in range(n):
        a, b = 100 * k / n, 100 * (k + 1) / n; u = 100 / T                                                       # u: percent per second
        show = f"0%{{opacity:1}}{b - .5 * u:.3f}%{{opacity:1}}{b:.3f}%{{opacity:0}}{100 - .5 * u:.3f}%{{opacity:0}}100%{{opacity:1}}" if k == 0 else \
            f"0%,{a - .5 * u:.3f}%{{opacity:0}}{a:.3f}%,{b - .5 * u:.3f}%{{opacity:1}}{b:.3f}%,100%{{opacity:0}}"
        out.append(f"@keyframes i{k}{{{show}}}.i{k}{{animation:i{k} {T}s infinite}}")
        out.append(f"@keyframes r{k}{{0%,{a + .6 * u:.3f}%{{transform:translateX(0)}}{a + 7.5 * u:.3f}%,100%{{transform:translateX({w + 6:.1f}px)}}}}.r{k}{{animation:r{k} {T}s linear infinite}}")
        out.append(f"@keyframes t{k}{{0%,{a + 7.5 * u:.3f}%{{opacity:0}}{a + 7.8 * u:.3f}%,100%{{opacity:1}}}}.t{k}{{animation:t{k} {T}s infinite}}")
        out.append(f"@keyframes q{k}{{0%,{a + 7.5 * u:.3f}%{{opacity:1}}{a + 7.8 * u:.3f}%,100%{{opacity:0}}}}.q{k}{{animation:q{k} {T}s infinite}}")
    # without motion: first instrument, fully drawn
    out.append("@media(prefers-reduced-motion:reduce){*{animation:none!important}" + "".join(f".r{k},.q{k}{{display:none}}" + (f".i{k}{{display:none}}" if k else "") for k in range(n)) + "}")
    return "".join(out)


def panel(snap, out):
    ins = [snap["instruments"][s] for s in CONFIG["featured"] if s in snap["instruments"]]; n = len(ins)
    when = datetime.fromisoformat(snap["last_success"].replace("Z", "+00:00")); W, H = 888, 384; x, y, w, h = 22, 138, 784, 186
    b = [rect(4, 4, W - 14, H - 8, "none", "line"), text(24, 35, "QUANTITATIVE FINANCE", 25, spacing=.6), path(f"M16 50H{W - 24}", "line", 1)]
    bad = age_label(snap) == "STALE"; col = "red" if bad else "green"
    b.append(rect(W - 268, 14, 244, 27, "none", col, rx=4)); b.append(f'<circle cx="{W - 255}" cy="27.5" r="4.5" fill="{C[col]}" class="pu"/>')
    b.append(text(W - 244, 33, ("STALE " if bad else "CHECKED ") + when.strftime("%d %b %H:%M UTC").upper(), 15.5, col))
    lx = [24 + 126 * k for k in range(n)]
    for k, i in enumerate(ins):
        b.append(rect(lx[k], 62, 13, 13, SWATCH[k])); b.append(text(lx[k] + 22, 74.5, i["symbol"], 17, "dim" if n > 1 else "amber"))
        if k: b.append(path(f"M{lx[k] - 24} 60V78", "dim", 1))
    for k, i in enumerate(ins):
        g, bars = chart(i, x, y, w, h, CONFIG["window"], k, n); d, p = change(i); c = "green" if d >= 0 else "red"; px = money(i, i["price"]); X2 = 24 + len(px) * 27 * ADV + 16
        b.append(f'<g class="i{k}"' + (' opacity="0"' if k else "") + ">" + text(lx[k] + 22, 74.5, i["symbol"], 17, "amber")
                 + text(W - 26, 74.5, i["name"] + (" · WEEKLY" if not i.get("stale") else " · STALE"), 15, "grey", "end")
                 + text(24, 113, px, 27, "white") + path(f"M{X2:.0f} {110 if d >= 0 else 96}l7 {-13 if d >= 0 else 13}l7 {13 if d >= 0 else -13}z", None, fill=c)
                 + text(X2 + 21, 111, f"{d:+,.{i['digits']}f}  {moved(i)}", 18, c)
                 + text(W - 26, 101, f"WEEK H {fmt(i['high'], i['digits'])}   L {fmt(i['low'], i['digits'])}", 14, "#C98F34", "end")
                 + text(W - 26, 119, f"RANGE {fmt(i['range'], i['digits'])}", 14, "#C98F34", "end") + path(f"M{W - 300} 114h22", "amber", 2) + text(W - 272, 119, f"SMA{CONFIG['sma'][0]}W", 14, "amber") + path(f"M{W - 222} 114h22", "#8A6BFF", 2) + text(W - 194, 119, f"SMA{CONFIG['sma'][1]}W", 14, "#8A6BFF")
                 + g + f'<g class="q{k}">' + rect(x + 6, y + 5, 168, 19, "bg", "#54458A", sw=.8) + text(x + 13, y + 19, "HISTORICAL PLAYBACK", 13, "lavender") + "</g>" + f'<g class="t{k}">' + rect(x + 6, y + 5, 228, 19, "bg", "#5A5A60", sw=.8) + text(x + 13, y + 19, f"LATEST OBSERVED {i['observed']}", 13, "white") + "</g>" + "</g>")
    ny = snap["sessions"]["nyse"]; b.append(text(24, 366, "NYSE ", 14, "#C98F34")); sc = "green" if ny[0] == "OPEN" else "red" if ny[0] == "CLOSED" else "amber"
    b.append(text(24 + 5 * 14 * ADV, 366, f"{ny[0]} · {ny[1]}", 14, sc)); b.append(text(W - 26, 366, "OFFICIAL DAILY SERIES · US TREASURY · EIA · ECB", 14, "grey", "end"))
    desc = ". ".join(f"{i['name'].title()} {money(i, i['price'])}, {moved(i)}, observed {i['observed']}" for i in ins) + f". Checked {when:%Y-%m-%d %H:%M} UTC"
    write(out / "market-panel.svg", document(W, H, desc, b, css_slots(n, w)))
    # mobile tile: the same story at 240 CSS pixels
    W, H = 474, 330; x, y, w, h = 12, 128, 372, 148; b = [rect(3, 3, W - 8, H - 6, "none", "line")]
    for k, i in enumerate(ins):
        g, _ = chart(i, x, y, w, h, 32, k, n, True); d, p = change(i); c = "green" if d >= 0 else "red"
        b.append(f'<g class="i{k}"' + (' opacity="0"' if k else "") + ">" + rect(14, 19, 17, 17, SWATCH[k]) + text(40, 36, i["symbol"], 25) + text(W - 16, 36, moved(i), 25, c, "end") + text(14, 78, money(i, i["price"]), 34, "white") + text(14, 110, i["name"], 20, "grey") + g + "</g>")
    b.append(text(14, 312, ("STALE " if bad else "CHECKED ") + when.strftime("%d %b %H:%M UTC").upper(), 22, col)); write(out / "market-panel-mobile.svg", document(W, H, desc, b, css_slots(n, w)))


def ticker(snap, out):
    """Continuous tape (two copies, moved by exactly one tape length) over a row of world clocks."""
    ins = list(snap["instruments"].values())
    for mobile in (False, True):
        W, H, size = (1280, 74, 19) if not mobile else (640, 118, 26); x, tape = 0., []; cw = size * ADV; yb = 27 if not mobile else 38
        for i in ins:
            d, p = change(i); c = "green" if d >= 0 else "red"; pc = moved(i)
            px = money(i, i["price"]); day = datetime.strptime(i["observed"], "%Y-%m-%d").strftime("%d%b").upper()
            tape.append(text(x, yb, i["symbol"], size)); x += (len(i["symbol"]) + 1) * cw; tape.append(text(x, yb, px, size, "white")); x += (len(px) + 1) * cw
            tape.append(path(f"M{x:.1f} {yb - (1 if d >= 0 else 12)}l6 {-11 if d >= 0 else 11}l6 {11 if d >= 0 else -11}z", None, fill=c)); x += 1.6 * cw; tape.append(text(x, yb, pc, size, c)); x += len(pc) * cw
            if day or i["stale"]: q = " STALE" if i["stale"] else " " + day; tape.append(text(x, yb, q, size * .8, "red" if i["stale"] else "grey")); x += len(q) * cw * .8
            x += 3.2 * cw
        L = x; g = "".join(tape)
        b = [path(f"M{10 if not mobile else 5} {H * .5:.0f}H{W - (10 if not mobile else 5)}" if not mobile else f"M5 56H{W - 5}", "#45454A", 1), f'<g class="tape"><g>{g}</g><g transform="translate({L:.1f} 0)">{g}</g>' + (f'<g transform="translate({2 * L:.1f} 0)">{g}</g>' if L < W else "") + "</g>"]
        cl = snap["clocks"]
        if not mobile:
            for k, z in enumerate(cl):
                cx = 24 + k * 205; b.append(text(cx, 60, z["city"], 14, "#C98F34")); q = len(z["city"]) * 14 * ADV + 9; b.append(text(cx + q, 60, z["time"], 14, "white")); b.append(text(cx + q + 48, 60, z["zone"], 14, "grey"))
            b.append(text(W - 24, 60, f"REFRESH {snap['last_success'][:10]}", 14, "green" if not snap["stale"] else "red", "end"))
        else:
            for k, z in enumerate(cl):
                cx = W * (k + .5) / 5; b.append(text(cx, 80, z["city"], 17, "#C98F34", "middle")); b.append(text(cx, 106, z["time"], 24, "white", "middle"))
        css = f"@keyframes m{{to{{transform:translateX({-L:.2f}px)}}}}.tape{{animation:m {L / (62 if not mobile else 70):.1f}s linear infinite}}"
        desc = "; ".join(f"{i['symbol']} {money(i, i['price'])} ({moved(i)}, {i['observed']})" for i in ins) + ". Clocks at refresh: " + ", ".join(f"{z['city'].title()} {z['time']}" for z in cl)
        write(out / f"ticker{'-mobile' if mobile else ''}.svg", document(W, H, desc, b, css))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--snapshot", type=Path, default=ROOT / "data/market_snapshot.json"); ap.add_argument("--out", type=Path, default=ROOT / "assets/markets")
    a = ap.parse_args(); s = json.loads(a.snapshot.read_text(encoding="utf-8")); panel(s, a.out); ticker(s, a.out)
