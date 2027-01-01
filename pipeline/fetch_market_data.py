"""Fetch market observations into a snapshot. Every value comes from an official provider response.

Each source fails independently: its last verified block is kept, with its original
observation and fetch times, and marked stale. Nothing is interpolated or invented.

Sources (no credentials needed; all permit reuse, see docs/CREDITS.md)
  US Treasury          daily par yield curve
  EIA via FRED         WTI, Brent and Henry Hub daily spot prices
  ECB                  daily euro reference rates, and the cross rates derived from them
"""
import argparse
import csv
import io
import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent))
from calendars import clocks, lse_status, nyse_status, utc_now

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config/markets.json").read_text(encoding="utf-8"))
AGENT = {"User-Agent": "profile-terminal/2.0", "Accept": "text/csv,*/*"}   # FRED stalls without Accept


class SourceError(Exception):
    pass


def get(url, opener=urlopen, tries=3, sleep=time.sleep):
    """GET with bounded backoff. Honours Retry-After up to 20 s; gives up rather than hammer a provider."""
    for k in range(tries):
        try:
            with opener(Request(url, headers=AGENT), timeout=20) as r:
                return r.read()
        except HTTPError as e:
            wait = e.headers.get("Retry-After", "") if e.headers else ""
            wait = int(wait) if str(wait).isdigit() else 2 ** (k + 1)
            if e.code not in (403, 408, 429, 500, 502, 503, 504) or k == tries - 1 or wait > 20:
                raise SourceError(f"HTTP {e.code}") from e
        except (URLError, TimeoutError, ConnectionError) as e:
            wait = 2 ** (k + 1)
            if k == tries - 1: raise SourceError(type(e).__name__) from e
        sleep(wait)


def series(points, digits=6):
    """Latest and previous observation, and weekly bars made only of daily observations: first, highest, lowest and last of each ISO week."""
    points = sorted(p for p in points if p[1] is not None)
    if len(points) < 60: raise SourceError(f"only {len(points)} observations")
    weeks = {}
    for d, v in points:
        t = datetime.strptime(d, "%Y-%m-%d"); weeks.setdefault((t - timedelta(days=t.weekday())).strftime("%Y-%m-%d"), []).append(v)
    bars = [[w, v[0], max(v), min(v), v[-1], round(max(v) - min(v), digits)] for w, v in sorted(weeks.items())][-CONFIG["weeks"]:]
    b = bars[-1]
    return {"bars": bars, "price": points[-1][1], "previous": points[-2][1], "high": b[2], "low": b[3], "range": b[5], "observed": points[-1][0], "basis": "previous observation"}


def begin(now): return now - timedelta(weeks=CONFIG["weeks"])


def treasury(item, fetch, now):
    rows = {}
    for y in range(begin(now).year, now.year + 1):
        try:
            raw = fetch("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
                        f"{y}/all?type=daily_treasury_yield_curve&field_tdr_date_value={y}&page&_format=csv").decode("utf-8-sig")
        except SourceError:
            if y == now.year and now.month == 1: continue                       # the new year's file appears with its first observation
            raise
        for r in csv.DictReader(io.StringIO(raw)):
            if r.get(item["column"]): rows[datetime.strptime(r["Date"], "%m/%d/%Y").strftime("%Y-%m-%d")] = float(r[item["column"]])
    return series(rows.items())


def fred(item, fetch, now):
    raw = fetch(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={item['series']}&cosd={begin(now):%Y-%m-%d}").decode()
    rows = list(csv.reader(io.StringIO(raw)))
    if not rows or item["series"] not in rows[0]: raise SourceError("unexpected format")
    return series([(r[0], float(r[1])) for r in rows[1:] if len(r) > 1 and r[1] not in ("", ".")])


def ecb(item, fetch, now):
    raw = fetch(f"https://data-api.ecb.europa.eu/service/data/EXR/D.USD+INR+JPY+GBP.EUR.SP00.A?startPeriod={begin(now):%Y-%m-%d}&format=csvdata&detail=dataonly").decode("utf-8-sig")
    days = {}
    for r in csv.DictReader(io.StringIO(raw)):
        if r["OBS_VALUE"]: days.setdefault(r["TIME_PERIOD"], {"EUR": 1.})[r["CURRENCY"]] = float(r["OBS_VALUE"])
    b, q = item["base"], item["quote"]
    return series([(d, round(v[q] / v[b], 4)) for d, v in days.items() if b in v and q in v])


SOURCES = {"treasury": treasury, "fred": fred, "ecb": ecb}


def once(fetch):
    """One request per address and run, shared by the instruments that need it. A failure is shared too."""
    seen = {}

    def f(url):
        if url not in seen:
            try: seen[url] = fetch(url)
            except SourceError as e: seen[url] = e
        if isinstance(seen[url], SourceError): raise seen[url]
        return seen[url]
    return f


def build(previous, fetch=get, now=None):
    now = now or utc_now(); stamp = now.strftime("%Y-%m-%dT%H:%M:%SZ"); fetch = once(fetch)
    old, out, failures = (previous or {}).get("instruments", {}), {}, {}
    for item in CONFIG["instruments"]:
        key = item["symbol"]; known = old.get(key)
        if known and not known["stale"] and now - datetime.fromisoformat(known["fetched"].replace("Z", "+00:00")) < timedelta(minutes=50):
            out[key] = known; continue                                          # daily series: ask each provider at most about once an hour
        try:
            out[key] = {**{k: item[k] for k in ("symbol", "name", "source", "unit", "digits")}, **SOURCES[item["source"]](item, fetch, now), "fetched": stamp, "stale": False}
        except (SourceError, ValueError, KeyError, IndexError, TypeError) as e:
            failures[key] = f"{type(e).__name__}: {e}"[:160]
            print(f"{key}: keeping last verified value ({failures[key]})", file=sys.stderr)
            if known: out[key] = {**known, "stale": True}
    live = [v["fetched"] for v in out.values() if not v["stale"]]
    return {"generated": stamp, "last_success": max(live) if live else (previous or {}).get("last_success"),
            "stale": not live, "failures": failures, "instruments": out, "clocks": clocks(now),
            "sessions": {"nyse": nyse_status(now), "lse": lse_status(now)}}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", type=Path, default=ROOT / "data/market_snapshot.json"); ap.add_argument("--previous", type=Path)
    a = ap.parse_args(); prev = a.previous or a.out
    previous = json.loads(prev.read_text(encoding="utf-8")) if prev.exists() else None
    snap = build(previous)
    if not snap["instruments"]: raise SystemExit("No verified data is available; nothing written.")
    a.out.parent.mkdir(parents=True, exist_ok=True); tmp = a.out.with_suffix(".tmp")
    tmp.write_text(json.dumps(snap, separators=(",", ":")) + "\n", encoding="utf-8"); tmp.replace(a.out)
    print(f"{len(snap['instruments'])} instruments, {len(snap['failures'])} failures, NYSE {' / '.join(snap['sessions']['nyse'])}")


if __name__ == "__main__":
    main()
