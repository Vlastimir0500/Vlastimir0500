"""Small, dependency-free data and SVG routines shared by the two snapshots."""

import json
import os
import sys
import time
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
THEME = json.loads((ROOT / "config/theme.json").read_text(encoding="utf-8"))
C = THEME["colors"]


def utc_now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def read_url(url, payload=None):
    headers = {"User-Agent": "Vlastimir-Terminal/1.0"}
    if url.startswith("https://api.github.com/"):
        headers.update({"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"})
        token = os.environ.get("GITHUB_TOKEN")
        if token:
            headers["Authorization"] = f"Bearer {token}"
    body = None
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers=headers, data=body), timeout=20) as response:
                return response.read()
        except HTTPError as error:
            if error.code not in (403, 429, 500, 502, 503, 504) or attempt == 2:
                raise
            # A long quota reset should keep the cache, rather than hold a runner.
            pause = int(error.headers.get("Retry-After", 0) or 0)
            if error.headers.get("X-RateLimit-Remaining") == "0":
                pause = max(pause, int(error.headers.get("X-RateLimit-Reset", 0)) - int(time.time()))
            if pause > 20:
                raise
        except (URLError, TimeoutError):
            if attempt == 2:
                raise
            pause = 0
        time.sleep(max(pause, 2 ** (attempt + 1)))


def save(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = content.encode("utf-8")
    if path.exists() and path.read_bytes() == data:
        return
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_bytes(data)
    temp.replace(path)


def snapshot(path, refresh, fetch):
    previous = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if not refresh:
        if not previous:
            raise SystemExit(f"Snapshot missing: {path.name}. Use --refresh.")
        return previous
    try:
        current = fetch(previous)
    except (HTTPError, URLError, TimeoutError, ValueError, KeyError, OSError) as exc:
        print(f"Retaining {path.name}: {exc}", file=sys.stderr)
        if not previous:
            raise SystemExit("No verified snapshot is available.") from exc
        current = dict(previous, stale=True)
    else:
        current.setdefault("stale", False)
        payload = {k: v for k, v in previous.items() if k != "last_success"}
        if current == payload:
            return previous
        current["last_success"] = utc_now()
    save(path, json.dumps(current, ensure_ascii=False, indent=2) + "\n")
    return current


def label(x, y, content, size=13, color="secondary", anchor="start", weight=400, sans=False):
    return (f'<text x="{x}" y="{y}" font-family="{THEME["sans" if sans else "mono"]}" '
            f'font-size="{size}" font-weight="{weight}" fill="{C[color]}" '
            f'text-anchor="{anchor}">{escape(str(content))}</text>')


def stroke(x1, y1, x2, y2, color="border"):
    return f'<path d="M{x1} {y1} L{x2} {y2}" fill="none" stroke="{C[color]}"/>'


def svg(width, height, title, marks):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img"><title>{escape(title)}</title>'
            f'<rect width="{width}" height="{height}" fill="{C["void"]}"/>'
            + "".join(marks) + "</svg>\n")


def chart_points(values, x, y, width, height):
    low, high = min(values), max(values)
    span = high - low
    return [(x + i * width / max(1, len(values) - 1),
             y + (1 - (v - low) / span) * height if span else y + height / 2)
            for i, v in enumerate(values)]


def points_text(points):
    return " ".join(f"{x:.2f},{y:.2f}" for x, y in points)
