"""Navigation strip (four linked tiles) and the command-line footer, for desktop and mobile."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from calendars import clocks, utc_now
from svgkit import ADV, C, ROOT, document, path, rect, text, write

NAV = [("nav-go", 576), ("nav-f1", 224), ("nav-f2", 232), ("nav-f3", 248)]       # parts of 1280
KEYS = {"nav-f1": ("F1", "PHYSICS", "key"), "nav-f2": ("F2", "SYSTEMS", "blue"), "nav-f3": ("F3", "MARKETS", "key")}
NAV_CSS = ("@keyframes b{0%,49%{opacity:1}50%,100%{opacity:0}}@keyframes s{0%,86%{transform:translateX(-60px);opacity:0}87%{opacity:.5}100%{transform:translateX(600px);opacity:0}}"
           "@keyframes g{0%,90%,100%{opacity:1}95%{opacity:.55}}.b{animation:b 1.1s infinite}.s{animation:s 9s linear infinite}.g{animation:g 4.5s infinite}")


def frame(w, h, first, last):
    """The strip's outline continues across tiles."""
    x0, x1 = (10 if first else 0), (w - 10 if last else w)
    d = f"M{x0} 8H{x1}M{x0} {h - 8}H{x1}" + (f"M{x0} 8V{h - 8}" if first else f"M.6 8V{h - 8}") + (f"M{x1} 8V{h - 8}" if last else "")
    return path(d, "line", 1.2)


def nav(out):
    H = 60
    for i, (name, w) in enumerate(NAV):
        b = [frame(w, H, i == 0, i == 3)]
        if i == 0:
            b += [text(36, 37.5, "VLASTIMIR", 21, spacing=.9), text(198, 37.5, ">", 21), text(238, 37.5, "INTERESTS", 21, spacing=.9), rect(402, 18, 70, 24, "go", rx=3, cls="g"), text(437, 36.8, "GO", 19, "bg", "middle"),
                  rect(490, 20, 11, 20, "amber", cls="b"), f'<rect x="0" y="9" width="46" height="{H - 18}" fill="{C["amber"]}" opacity="0" class="s" style="mix-blend-mode:screen"/>']
            title = "Vlastimir, interests. Open the interactive terminal"
        else:
            k, label, color = KEYS[name]; x = 27 if i < 3 else 30
            b += [rect(x, 18, 54, 24, color, rx=3), text(x + 27, 36.6, k, 19, "white", "middle"), text(x + 72, 37.5, label, 21, spacing=.7)]; title = f"{k} {label.title()}"
        write(out / f"{name}.svg", document(w, H, title, b, NAV_CSS))
        # mobile: same proportions, larger type, labels under the keys
        m, mh = w / 2, 74; b = [path((f"M{5 if i == 0 else 0} 5H{m - (5 if i == 3 else 0)}M{5 if i == 0 else 0} {mh - 5}H{m - (5 if i == 3 else 0)}") + f"M{5 if i == 0 else .6} 5V{mh - 5}" + (f"M{m - 5} 5V{mh - 5}" if i == 3 else ""), "line", 1.2)]
        if i == 0: b += [text(17, 33, "VLASTIMIR", 23), text(17, 59, "> INTERESTS", 20), rect(190, 22, 66, 32, "go", rx=4, cls="g"), text(223, 46, "GO", 23, "bg", "middle")]
        else: b += [rect(m / 2 - 24, 13, 48, 25, color, rx=3), text(m / 2, 32.5, k, 20, "white", "middle"), text(m / 2, 59, label, 18.5, "amber", "middle")]
        write(out / f"{name}-mobile.svg", document(round(m), mh, title, b, NAV_CSS))


INTERESTS = ["Computational Physics", "Neuroscience", "Quantum Computing", "Hardware Engineering", "Cryptography", "Formal Verification", "Quantitative Finance"]


def footer(out, now):
    """One 24 s loop. Each command is typed a character at a time, then its output appears."""
    utc = clocks(now)[-1]; date = f"{now:%a %d %b %Y %H:%M} UTC"
    T = 24.0
    for mobile in (False, True):
        W, H, size, lh = (1280, 244, 21, 27) if not mobile else (640, 430, 24, 31)
        cw = size * ADV; x0 = 24 if not mobile else 12; prompt = "vlastimir@github:~$ "; body = [path(f"M{x0 - 6} 8H{W - x0 + 6}", "line", 1.2)]; css = []
        cols = [INTERESTS[:4], INTERESTS[4:]] if not mobile else None
        rows = ["   ".join(c) for c in cols] if cols else INTERESTS
        script = [("whoami", ["Computational Engineer & Student Researcher"]), ("interests --list", rows), ("date", [date]), ("", [])]
        y, t, n = 40 if not mobile else 42, .8, 0
        for cmd, res in script:
            px = x0 + len(prompt) * cw
            def on(a, b=97.5): return f"0%,{a:.2f}%{{opacity:0}}{a + .01:.2f}%,{b}%{{opacity:1}}{b + 1.2}%,100%{{opacity:0}}"
            a = t / T * 100; n += 1
            if n > 1: css.append(f"@keyframes p{n}{{{on(a)}}}.p{n}{{animation:p{n} {T}s infinite}}")
            body.append(text(x0, y, prompt, size, "amber", cls=f"p{n}" if n > 1 else ""))
            end = t + .5 + len(cmd) * .085
            if cmd:
                # a cover the colour of the screen steps right, one cell per keystroke; the cursor rides on it
                s, e = (t + .5) / T * 100, end / T * 100; w = len(cmd) * cw
                body.append(f'<g class="p{n}">' if n > 1 else "<g>"); body.append(text(px, y, cmd, size, "white"))
                css.append(f"@keyframes c{n}{{0%,{s:.2f}%{{transform:translateX(0);animation-timing-function:steps({len(cmd)},end)}}{e:.2f}%,98.6%{{transform:translateX({w:.2f}px)}}98.7%,100%{{transform:translateX(0)}}}}.c{n}{{animation:c{n} {T}s infinite}}")
                off = (end + .35) / T * 100
                css.append(f"@keyframes k{n}{{0%,{off:.2f}%{{opacity:1}}{off + .01:.2f}%,98.6%{{opacity:0}}98.7%,100%{{opacity:{1 if n == 1 else 0}}}}}.k{n}{{animation:k{n} {T}s infinite}}")
                body.append(f'<g class="c{n}"><rect x="{px:.2f}" y="{y - size}" width="{w + cw + 4:.2f}" height="{lh}" fill="#000"/>{rect(px, y - size * .83, cw, size * 1.02, "amber", cls=f"k{n}")}</g></g>')
                t = end + .45
                for r in res:
                    y += lh; a = t / T * 100; n += 1; css.append(f"@keyframes p{n}{{{on(a)}}}.p{n}{{animation:p{n} {T}s infinite}}"); body.append(text(x0, y, r, size, "grey" if r == date else "amber", cls=f"p{n}")); t += .16
                y += lh; t += .9
            else:
                body.append(f'<g class="p{n}">{rect(px, y - size * .83, cw, size * 1.02, "amber", cls="blink")}</g>')
        css.append("@keyframes blink{0%,49%{opacity:1}50%,100%{opacity:0}}.blink{animation:blink 1.06s infinite}@media(prefers-reduced-motion:reduce){" + "".join(f".c{i}{{display:none}}" for i in range(1, n + 1)) + "}")
        write(out / f"footer{'-mobile' if mobile else ''}.svg", document(W, H, "whoami: Computational Engineer and Student Researcher. interests: " + ", ".join(INTERESTS) + f". date: {date}", body, "".join(css)))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--out", type=Path, default=ROOT / "assets/terminal"); ap.add_argument("--only", choices=("nav", "footer"))
    a = ap.parse_args()
    if a.only != "footer": nav(a.out)
    if a.only != "nav": footer(a.out, utc_now())
