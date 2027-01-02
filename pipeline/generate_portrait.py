"""Amber dot-matrix portrait from the account's current GitHub avatar.

GitHub API -> avatar -> subject mask (GrabCut) -> local contrast -> edge-aware halftone.
The animation types an ASCII rendering of the same luminance field, then a scan line
resolves it into the halftone, which stays on screen for most of the loop.
Regenerates only when the avatar bytes or this renderer change.
"""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
from urllib.request import Request, urlopen

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from svgkit import ADV, C, ROOT, document, path, rect, text, write

USER = json.loads((ROOT / "config/portrait.json").read_text(encoding="utf-8"))["username"]
STATE = ROOT / "data/portrait.json"
RAMP = " .,:;i1tfLCG08@"


def fetch_avatar():
    h = {"User-Agent": "profile-terminal/2.0", "Accept": "application/vnd.github+json"}
    if os.environ.get("GITHUB_TOKEN"): h["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    with urlopen(Request(f"https://api.github.com/users/{USER}", headers=h), timeout=20) as r: url = json.load(r)["avatar_url"]
    if not url.startswith("https://avatars.githubusercontent.com/"): raise SystemExit("Unexpected avatar host")
    with urlopen(Request(url + ("&" if "?" in url else "?") + "s=460", headers={"User-Agent": h["User-Agent"]}), timeout=20) as r: return r.read(8_000_000)


def subject_mask(im):
    """GrabCut seeded with a head-and-shoulders prior. Falls back to the full frame if the result is implausible."""
    h, w = im.shape[:2]; m = np.full((h, w), cv2.GC_PR_BGD, np.uint8)
    cv2.ellipse(m, (int(w * .53), int(h * .36)), (int(w * .32), int(h * .40)), 0, 0, 360, cv2.GC_PR_FGD, -1)
    cv2.fillPoly(m, [np.array([(0, h), (int(w * .02), int(h * .86)), (int(w * .30), int(h * .60)), (int(w * .70), int(h * .60)), (w, int(h * .82)), (w, h)])], cv2.GC_PR_FGD)
    cv2.ellipse(m, (int(w * .53), int(h * .36)), (int(w * .19), int(h * .27)), 0, 0, 360, cv2.GC_FGD, -1)
    cv2.fillPoly(m, [np.array([(int(w * .12), h), (int(w * .34), int(h * .66)), (int(w * .66), int(h * .66)), (int(w * .88), h)])], cv2.GC_FGD)
    m[:int(h * .62), :int(w * .17)] = cv2.GC_BGD; m[:int(h * .55), int(w * .86):] = cv2.GC_BGD; m[:3] = np.where(m[:3] == cv2.GC_FGD, m[:3], cv2.GC_BGD)
    cv2.grabCut(im, m, None, np.zeros((1, 65)), np.zeros((1, 65)), 7, cv2.GC_INIT_WITH_MASK)
    f = np.isin(m, (1, 3)).astype(np.uint8); f = cv2.morphologyEx(f, cv2.MORPH_OPEN, np.ones((5, 5))); f = cv2.morphologyEx(f, cv2.MORPH_CLOSE, np.ones((9, 9)))
    n, lab, st, _ = cv2.connectedComponentsWithStats(f)
    if n < 2: return np.ones((h, w), np.float32)
    f = (lab == 1 + np.argmax(st[1:, 4])).astype(np.float32)
    return cv2.GaussianBlur(f, (0, 0), 1.2) if .25 < f.mean() < .9 else np.ones((h, w), np.float32)


def tone(im):
    """Luminance 0..1 with skin lifted to solid amber, hair strands kept, ink lines black."""
    lab = cv2.cvtColor(cv2.bilateralFilter(im, 7, 30, 5), cv2.COLOR_BGR2LAB); L = lab[..., 0]
    L = cv2.createCLAHE(1.5, (4, 4)).apply(L).astype(np.float32) / 255
    lo, hi = np.percentile(L, (5, 86)); x = np.clip((L - lo) / (hi - lo), 0, 1)
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
    ink = np.clip((cv2.GaussianBlur(g, (0, 0), 3.2) - cv2.GaussianBlur(g, (0, 0), .9)) * 7.5, 0, 1)       # dark side of edges
    lit = np.clip((cv2.GaussianBlur(g, (0, 0), .8) - cv2.GaussianBlur(g, (0, 0), 3.0)) * 6, 0, 1)
    return np.clip(x ** .92 * (1 - .92 * ink) + .26 * lit, 0, 1)


def sample(a, nx, ny): return cv2.resize(a, (nx, ny), interpolation=cv2.INTER_AREA)


def render(raw, out):
    im = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
    if im is None: raise SystemExit("Avatar could not be decoded")
    im = cv2.resize(im, (460, 460), interpolation=cv2.INTER_AREA); mask = subject_mask(im); t = tone(im) * mask
    made = []
    for mobile in (False, True):
        W, H = (392, 384) if not mobile else (210, 330)   # 210:476 is the README's 30.625:69.375 split
        x0, y0, pw, ph = (16, 14, 360, 326) if not mobile else (8, 8, 194, 282)
        a = t[:, :] if not mobile else t
        aspect = pw / ph; cw = min(460, int(460 * aspect)) if aspect < 1 else 460; ch = int(cw / aspect); cx = min(460 - cw, max(0, int(.55 * 460 - cw / 2)))
        a = a[0:ch, cx:cx + cw]; nx = 104 if not mobile else 62; ny = round(nx / aspect); g = sample(a, nx, ny); p = pw / nx; m = sample(mask[0:ch, cx:cx + cw], nx, ny)
        lv = np.clip(np.round(np.where(m > .4, .10 + .95 * g, 0) * 10), 0, 10).astype(int); rows = []
        for k in range(1, 11):
            d = []
            for j in range(ny):
                last = None
                for i in np.where(lv[j] == k)[0]:
                    d.append(f"M{x0 + (i + .5) * p:.1f} {y0 + (j + .5) * p:.1f}h0" if last is None else f"m{(i - last) * p:.1f} 0h0"); last = i
            if d: rows.append(f'<path d="{"".join(d)}" stroke="{C["amber"]}" stroke-width="{p * (.20 + .098 * k):.2f}" opacity="{min(1, .50 + .06 * k):.2f}"/>')
        back = []                                                                # faint empty matrix behind the subject
        for j in range(0, ny, 2):
            i = np.where(lv[j] == 0)[0]; i = i[i % 2 == 0]; last = None
            for q in i: back.append(f"M{x0 + (q + .5) * p:.1f} {y0 + (j + .5) * p:.1f}h0" if last is None else f"m{(q - last) * p:.1f} 0h0"); last = q
        dots = f'<g stroke-linecap="round" fill="none"><path d="{"".join(back)}" stroke="#4A3210" stroke-width="{p * .26:.2f}"/>{"".join(rows)}</g>'
        # ASCII layer from the same field
        fs = 9.2 if not mobile else 8.2; nc, nr = int(pw / (fs * ADV)), int(ph / (fs * .98)); q = sample(a, nc, nr); mq = sample(mask[0:ch, cx:cx + cw], nc, nr); asc = []
        for j in range(nr):
            s = "".join(RAMP[min(len(RAMP) - 1, int((.06 + .94 * v) * len(RAMP)))] if mv > .4 else " " for v, mv in zip(q[j], mq[j]))
            if s.strip(): n = len(s) - len(s.lstrip()); asc.append(text(x0 + n * fs * ADV, y0 + (j + .85) * ph / nr, s.strip(), fs))
        T = 18.0; u = lambda s: f"{s / T * 100:.2f}%"
        css = (f"@keyframes ty{{0%{{transform:translateY(0);animation-timing-function:steps({nr},end)}}{u(2.4)},100%{{transform:translateY({ph + 6}px)}}}}"      # rows typed in
               f"@keyframes rs{{0%,{u(2.6)}{{transform:translateY(0);animation-timing-function:linear}}{u(4.6)},{u(17.2)}{{transform:translateY({ph + 6}px)}}{u(17.25)},100%{{transform:translateY({ph + 6}px)}}}}"
               f"@keyframes sc{{0%,{u(2.6)}{{transform:translateY(0);opacity:0}}{u(2.65)}{{transform:translateY(0);opacity:1;animation-timing-function:linear}}{u(4.6)}{{transform:translateY({ph}px);opacity:1}}{u(4.7)},{u(10)}{{transform:translateY(0);opacity:0}}{u(10.05)}{{transform:translateY(0);opacity:.55;animation-timing-function:linear}}{u(13.2)}{{transform:translateY({ph}px);opacity:.55}}{u(13.3)},100%{{transform:translateY(0);opacity:0}}}}"
               f"@keyframes as{{0%,{u(4.4)}{{opacity:1}}{u(4.8)},{u(17.4)}{{opacity:0}}100%{{opacity:1}}}}@keyframes ds{{0%,{u(2.6)}{{opacity:0}}{u(2.61)},{u(17.2)}{{opacity:1}}{u(17.9)},100%{{opacity:0}}}}"
               "@keyframes ph{0%,100%{opacity:1}50%{opacity:.93}}@keyframes bl{0%,49%{opacity:1}50%,100%{opacity:0}}@keyframes fl{0%,96%{opacity:0}97%,99%{opacity:1}100%{opacity:0}}"
               f".ty{{animation:ty {T}s infinite}}.rs{{animation:rs {T}s infinite}}.sc{{animation:sc {T}s infinite}}.as{{animation:as {T}s infinite}}.ds{{animation:ds {T}s infinite}}.ph{{animation:ph 3.2s infinite}}.bl{{animation:bl 1.06s infinite}}.fl{{animation:fl 5.6s infinite}}"
               "@media(prefers-reduced-motion:reduce){.as,.ty,.rs,.sc,.fl{display:none}.ds{animation:none!important;opacity:1}}")
        # occasional character refresh: a few cells flip back to glyphs
        rng = np.random.default_rng(7); cells = []
        for _ in range(18):
            j, i = rng.integers(3, nr - 3), rng.integers(3, nc - 8); s = "".join(RAMP[min(len(RAMP) - 1, int(v * len(RAMP)))] for v in q[j, i:i + 5])
            if mq[j, i:i + 5].min() > .5 and s.strip(): X, Y = x0 + i * fs * ADV, y0 + (j + .85) * ph / nr; cells.append(f'<g class="fl" opacity="0" style="animation-delay:{rng.uniform(0, 5.6):.2f}s">' + rect(X, Y - fs * .8, 5 * fs * ADV, fs, "bg") + text(X, Y, s, fs) + "</g>")
        k = f'<clipPath id="c"><rect x="{x0 - 2}" y="{y0 - 2}" width="{pw + 4}" height="{ph + 4}"/></clipPath>'
        edge = path(f"M{x0 - 3} {y0 - 3}H{x0 + pw + 3}V{y0 + ph + 3}H{x0 - 3}Z", "#9C6A1E", 1.1, extra=' stroke-dasharray="1.6 2.4"')
        body = [k, rect(10 if not mobile else 3, 4 if not mobile else 3, W - (16 if not mobile else 6), H - (8 if not mobile else 6), "none", "line"), edge, '<g clip-path="url(#c)"><g class="ph">',
                f'<g class="as" opacity="0">{"".join(asc)}<rect x="{x0 - 2}" y="{y0 - 2}" width="{pw + 4}" height="{ph + 6}" fill="#000" class="ty"/></g>',
                f'<g class="ds">{dots}{"".join(cells)}</g></g>',
                f'<g class="sc" opacity="0"><rect x="{x0 - 2}" y="{y0 - 26}" width="{pw + 4}" height="26" fill="{C["amber"]}" opacity=".10"/><rect x="{x0 - 2}" y="{y0 - 1}" width="{pw + 4}" height="1.6" fill="#FFE2A6"/></g></g>']
        # the halftone is uncovered by the scan line
        body[5] = f'<clipPath id="r"><rect x="{x0 - 2}" y="{y0 - ph - 8}" width="{pw + 4}" height="{ph + 6}" class="rs"/></clipPath><g class="ds" clip-path="url(#r)">{dots}{"".join(cells)}</g></g>'
        s, hx = (18, 20) if not mobile else (17.5, 10); cy = H - 17 if not mobile else H - 14; body += [text(hx, cy, f"@{USER}", s), rect(hx + (len(USER) + 1) * s * ADV + 5, cy - s * .8, s * .55, s, "amber", cls="bl")]
        css += "@media(prefers-reduced-motion:reduce){#r rect{transform:translateY(%dpx);display:inline}}" % (ph + 6)
        write(out / f"portrait{'-mobile' if mobile else ''}.svg", document(W, H, f"Amber dot-matrix portrait of @{USER}, generated from the current GitHub profile picture", body, css))
        made.append(lv)
    return made


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--image", type=Path); ap.add_argument("--force", action="store_true"); ap.add_argument("--out", type=Path, default=ROOT / "assets/portrait")
    a = ap.parse_args(); raw = a.image.read_bytes() if a.image else fetch_avatar()
    key = {"avatar_sha256": hashlib.sha256(raw).hexdigest(), "renderer_sha256": hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()}
    if not a.force and STATE.exists() and json.loads(STATE.read_text()) == key and (a.out / "portrait.svg").exists(): print("Portrait is current."); return
    render(raw, a.out); STATE.write_text(json.dumps(key, indent=2) + "\n", encoding="utf-8"); print("Portrait regenerated.")


if __name__ == "__main__":
    main()
