"""Stipple the real, repository-hosted GitHub avatar with local tone correction."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "assets/identity"
THEME = json.loads((ROOT / "config/theme.json").read_text())
SETTINGS = json.loads((ROOT / "config/optics.json").read_text())["portrait"]


def luminance(source, n):
    gray = ImageOps.fit(ImageOps.grayscale(source), (n*2, n*2),
                        method=Image.Resampling.LANCZOS)
    raw = np.asarray(gray, dtype=float) / 255
    # Bilateral range weights preserve eyes, hairline and contours in the drawing.
    padded = np.pad(raw, 1, mode="edge")
    color_sum = raw.copy()
    weight_sum = np.ones_like(raw)
    for dy, dx in [(-1,0), (1,0), (0,-1), (0,1)]:
        shifted = padded[1+dy:1+dy+raw.shape[0], 1+dx:1+dx+raw.shape[1]]
        weight = 0.6 * np.exp(-((raw-shifted)/0.072)**2)
        color_sum += weight * shifted
        weight_sum += weight
    filtered = Image.fromarray(np.uint8(color_sum/weight_sum*255))
    small = filtered.resize((n, n), Image.Resampling.LANCZOS)
    mean = np.asarray(small.filter(ImageFilter.GaussianBlur(n/15)), dtype=float) / 255
    raw = np.asarray(small, dtype=float) / 255
    return np.clip((raw + 0.41*(raw-mean) - 0.018) * 1.12, 0, 1)**0.80


def floyd_steinberg(values, levels):
    """Serpentine error diffusion distributes quantization error symmetrically."""
    data = values.copy() * (levels-1)
    out = np.empty(data.shape, dtype=np.uint8)
    for y in range(data.shape[0]):
        step = 1 if y % 2 == 0 else -1
        cols = range(data.shape[1]) if step == 1 else reversed(range(data.shape[1]))
        for x in cols:
            q = max(0, min(levels-1, round(data[y,x])))
            out[y,x] = q
            err = (data[y,x]-q)/16
            if 0 <= x+step < data.shape[1]:
                data[y,x+step] += 7*err
            if y+1 < data.shape[0]:
                data[y+1,x] += 5*err
                if 0 <= x-step < data.shape[1]:
                    data[y+1,x-step] += 3*err
                if 0 <= x+step < data.shape[1]:
                    data[y+1,x+step] += err
    return out


def braille(bitmap):
    bit_order = ((0,3), (1,4), (2,5), (6,7))
    h, w = bitmap.shape
    padded = np.pad(bitmap, ((0,(-h)%4),(0,(-w)%2)))
    lines = []
    for y in range(0,h,4):
        row = []
        for x in range(0,w,2):
            bits = sum(int(padded[y+i, x+j]) << bit_order[i][j]
                       for i in range(4) for j in range(2))
            row.append(chr(0x2800 + bits))
        lines.append("".join(row))
    return "\n".join(lines)


def document(tones, animated):
    c = THEME["colors"]
    w, h = SETTINGS["size"]
    side = SETTINGS["display_side"]
    left, top = (w-side)/2, 22
    spacing = side / len(tones)
    # Row offsets decorrelate the lattice from the screen's subpixels.
    groups = defaultdict(list)
    for (y, x), level in np.ndenumerate(tones):
        if level:
            sx = left + (x+0.35+(y%2)*0.30)*spacing
            sy = top + (y+0.5)*spacing
            # A finite round-ended mark survives Chromium's subpixel stroke
            # culling when the 260-unit source is downscaled into the sidebar.
            length = 0.69*spacing
            groups[(int(level), (y//9+x//8)%4)].append(f"M{sx-length/2:.1f} {sy:.1f}h{length:.1f}")
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">',
           '<title>Vlastimir’s GitHub avatar in electro-optic halftone</title>',
           '<desc>A side-lit illustrated portrait reconstructed from the owner’s GitHub avatar.</desc>',
           f'<rect width="{w}" height="{h}" fill="{c["void"]}"/>',
           f'<g stroke="{c["border"]}" fill="none"><path d="M34 36v-17h17m159 0h17v17M34 183v18h17m159 0h17v-18"/>',
           '<path d="M8 110h12m220 0h12M130 5v8m0 192v8"/></g>']
    shades = ["#254452", "#467786", "#78A1AE", "#A0C3CA", "#C1E4E5", "#DDF6EE", c["ivory"]]
    for (level, stage), marks in sorted(groups.items()):
        thick = spacing * (0.50 + 0.47 * level / 7)
        out.append('<g>')
        if animated:
            begin = 0.03 + stage*0.13 + (7-level)*0.07
            out.append(f'<animate attributeName="opacity" values=".03;.03;1" keyTimes="0;{begin/2:.2f};1" dur="2s" fill="freeze"/>')
            offset = (stage-1.5)*3
            out.append(f'<animateTransform attributeName="transform" type="translate" values="{offset} 4;0 0" dur="{0.9+begin:.2f}s" fill="freeze"/>')
        out.append(f'<path fill="none" stroke="{shades[level-1]}" stroke-width="{thick:.2f}" stroke-linecap="round" d="{"".join(marks)}"/></g>')
    if animated:
        out.append(f'<rect x="{left}" y="{top}" width="{side}" height="1" fill="{c["cyan"]}" opacity="0">'
                   f'<animate attributeName="y" values="{top};{top+side};{top+side}" keyTimes="0;.21;1" dur="12s" repeatCount="indefinite"/>'
                   '<animate attributeName="opacity" values="0;.55;.12;0;0" keyTimes="0;.015;.19;.21;1" dur="12s" repeatCount="indefinite"/></rect>')
    out.append('</svg>')
    return "\n".join(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--braille", type=Path, help="Write an optional Unicode Braille export")
    args = parser.parse_args()
    with Image.open(ROOT / "assets/avatar.png") as source:
        values = luminance(source, SETTINGS["samples"])
    tones = floyd_steinberg(values, 8)
    DEST.mkdir(parents=True, exist_ok=True)
    for filename, animated in [("portrait.svg", True), ("portrait-static.svg", False)]:
        (DEST / filename).write_text(document(tones, animated), encoding="utf-8", newline="\n")
    if args.braille:
        args.braille.write_text(braille(floyd_steinberg(values, 2))+"\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
