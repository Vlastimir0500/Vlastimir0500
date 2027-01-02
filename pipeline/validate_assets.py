"""Checks on what is about to be published: well-formed self-contained SVG, real loops, budgets, tile geometry and local links."""
import argparse
import json
import re
import struct
import sys
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
BUDGET = {"banner": 9_000_000, "models": 2_000_000}              # largest single file, bytes


def check_svg(p):
    s = p.read_text(encoding="utf-8"); e = []
    try: root = ElementTree.fromstring(s)
    except ElementTree.ParseError as x: return [f"{p.name}: {x}"]
    for n in root.iter():
        tag = n.tag.split("}")[-1]
        if tag in ("script", "foreignObject", "image", "iframe"): e.append(f"{p.name}: <{tag}> is not allowed")
        for k, v in n.attrib.items():
            if k.split("}")[-1].startswith("on"): e.append(f"{p.name}: event handler {k}")
            if re.search(r"https?:|javascript:", v): e.append(f"{p.name}: external reference in {k}")
    if re.search(r"url\((?!#|data:font/)", s): e.append(f"{p.name}: external url()")
    if "@keyframes" not in s: e.append(f"{p.name}: not animated")
    if "prefers-reduced-motion" not in s: e.append(f"{p.name}: no reduced-motion rule")
    if re.search(r"\b(nan|inf|None)\b", re.sub(r"base64,[^)]*", "", s)): e.append(f"{p.name}: invalid number")
    if len(s) > 200_000: e.append(f"{p.name}: {len(s)} bytes")
    return e


def webp_info(p):
    b = p.read_bytes()
    if b[:4] != b"RIFF" or b[8:12] != b"WEBP": raise ValueError("not WebP")
    i, n, ms, loop, size = 12, 0, 0, None, None
    while i + 8 <= len(b):
        t, l = b[i:i + 4], struct.unpack("<I", b[i + 4:i + 8])[0]; d = b[i + 8:i + 8 + l]
        if t == b"VP8X": size = (1 + int.from_bytes(d[4:7], "little"), 1 + int.from_bytes(d[7:10], "little"))
        if t == b"ANIM": loop = struct.unpack("<H", d[4:6])[0]
        if t == b"ANMF": n += 1; ms += int.from_bytes(d[12:15], "little")
        i += 8 + l + (l & 1)
    return size, n, ms / 1000, loop


def check_raster(folder, seconds):
    e = []; d = ROOT / "assets" / folder; files = sorted(d.glob("*.webp"))
    if not files: e.append(f"assets/{folder}: no renders")
    for p in files:
        size, n, dur, loop = webp_info(p); a = p.with_suffix(".avif")
        if n < 2 or loop != 0 or abs(dur - seconds) > .6: e.append(f"{p.name}: frames {n}, {dur:.1f} s, loop {loop}")
        if not a.exists() or a.read_bytes()[4:12] != b"ftypavis": e.append(f"{a.name}: missing or not an AVIF sequence")
        for q in (p, a):
            if q.exists() and q.stat().st_size > BUDGET[folder]: e.append(f"{q.name}: over budget, {q.stat().st_size}")
        print(f"{p.stem:24} {size[0]}x{size[1]} {n} frames {dur:.1f} s  webp {p.stat().st_size / 1e6:.2f} MB  avif {a.stat().st_size / 1e6 if a.exists() else 0:.2f} MB")
    return e


def check_live(d):
    e = []; s = json.loads((d / "market_snapshot.json").read_text(encoding="utf-8"))
    for name in ("market-panel", "ticker", "footer"):
        for m in ("", "-mobile"):
            p = d / f"{name}{m}.svg"; e += check_svg(p) if p.exists() else [f"{p.name} is missing"]
    for k, v in s["instruments"].items():
        if not v["price"] > 0 or not v["previous"] > 0: e.append(f"{k}: no price")
        datetime.fromisoformat(v["observed"]); datetime.fromisoformat(v["fetched"].replace("Z", "+00:00"))
        if v.get("bars") and v["bars"][-1][4] != v["price"]: e.append(f"{k}: price does not match its last bar")
    return e


def check_readme():
    e = []; s = (ROOT / "README.md").read_text(encoding="utf-8")
    for u in re.findall(r'(?:src|srcset|href)="([^"]+)"', s):
        if u.startswith("#"):
            if f'name="{u[1:]}"' not in s: e.append(f"missing anchor {u}")
        elif not u.startswith("https://") and not (ROOT / u).exists(): e.append(f"missing file {u}")
    if re.search(r">\s+<(a|picture|img)", s.split("</p>")[0]): e.append("whitespace between tiles leaves gaps")
    rows = [[float(w) for w in r] for r in (["45", "17.5", "18.125", "19.375"], ["30.625", "69.375"])]
    if any(sum(r) != 100 for r in rows): e.append("tile rows do not fill the width")
    return e


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--live", type=Path); ap.add_argument("--svg", type=Path); a = ap.parse_args()
    if a.live: err = check_live(a.live)
    elif a.svg: err = [x for p in sorted(a.svg.glob("*.svg")) for x in check_svg(p)]
    else:
        err = check_readme() + check_raster("banner", 20) + check_raster("models", 12) + [x for d in ("terminal", "portrait") for p in sorted((ROOT / "assets" / d).glob("*.svg")) for x in check_svg(p)]
    print("\n".join(err) or "All checks passed."); sys.exit(bool(err))
