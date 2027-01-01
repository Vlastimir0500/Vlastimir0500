"""Fetch market observations into a snapshot. Every value comes from a provider response.

Each source fails independently: its last verified block is kept, with its original
observation and fetch times, and marked stale. Nothing is interpolated or invented.

Sources (no credentials needed)
  Kraken public REST   BTC, ETH and tokenized trackers (SPYx, QQQx, NVDAx, AMDx, TSMx, GLDx): OHLCV
  US Treasury          par yield curve, 2 and 10 year
  EIA via FRED         WTI Cushing spot
  ECB                  USD/INR from the euro reference rates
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
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from calendars import clocks, lse_status, nyse_status, utc_now

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config/markets.json").read_text(encoding="utf-8"))
AGENT = {"User-Agent": "profile-terminal/2.0", "Accept": "text/csv,application/json,text/xml,*/*"}   # FRED stalls without Accept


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


def kraken(item, fetch=get):
    extra = "&asset_class=tokenized_asset" if item.get("tokenized") else ""
    d = json.loads(fetch(f"https://api.kraken.com/0/public/OHLC?pair={item['pair']}&interval=1440{extra}"))
    if d.get("error"): raise SourceError("; ".join(d["error"]))
    rows = next(v for k, v in d["result"].items() if k != "last")
    bars = []
    for t, o, h, l, c, _, v, n in rows:
        o, h, l, c, v = map(float, (o, h, l, c, v))
        if int(n) == 0 or min(o, h, l, c) <= 0: continue                       # no trades: no observation
        if not (l <= min(o, c) and h >= max(o, c)): raise SourceError("inconsistent bar")
        bars.append([datetime.fromtimestamp(int(t), timezone.utc).strftime("%Y-%m-%d"), o, h, l, c, round(v, 4)])
    if len(bars) < 60: raise SourceError(f"only {len(bars)} bars")
    bars = bars[-CONFIG["history"]:]
    return {"bars": bars, "price": bars[-1][4], "previous": bars[-2][4], "high": bars[-1][2], "low": bars[-1][3],
            "volume": bars[-1][5], "observed": bars[-1][0], "basis": "previous UTC close"}


def daily(points):
    points = [p for p in points if p[1] is not None]
    if len(points) < 2: raise SourceError("no observations")
    (_, a), (d, b) = points[-2:]
    return {"price": b, "previous": a, "observed": d, "basis": "previous observation"}


def treasury(item, fetch=get, now=None):
    now = now or utc_now(); rows = {}
    for y in (now.year, now.year - 1):                                          # January needs last year's file
        try:
            raw = fetch("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
                        f"{y}/all?type=daily_treasury_yield_curve&field_tdr_date_value={y}&page&_format=csv").decode("utf-8-sig")
        except SourceError:
            if y == now.year: continue
            raise
        for r in csv.DictReader(io.StringIO(raw)):
            if r.get(item["column"]): rows[datetime.strptime(r["Date"], "%m/%d/%Y").strftime("%Y-%m-%d")] = float(r[item["column"]])
        if len(rows) > 2: break
    return daily(sorted(rows.items()))


def fred(item, fetch=get, now=None):
    start = ((now or utc_now()) - timedelta(days=45)).strftime("%Y-%m-%d")
    raw = fetch(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={item['series']}&cosd={start}").decode()
    rows = list(csv.reader(io.StringIO(raw)))
    if not rows or item["series"] not in rows[0]: raise SourceError("unexpected format")
    return daily([(r[0], float(r[1])) for r in rows[1:] if len(r) > 1 and r[1] not in ("", ".")])


def ecb(item, fetch=get):
    root = ElementTree.fromstring(fetch("https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist-90d.xml"))
    pts = []
    for day in root.iter("{http://www.ecb.int/vocabulary/2002-08-01/eurofxref}Cube"):
        if "time" in day.attrib:
            r = {c.attrib["currency"]: float(c.attrib["rate"]) for c in day}
            pts.append((day.attrib["time"], round(r["INR"] / r["USD"], 4)))
    return daily(sorted(pts))


SOURCES = {"kraken": kraken, "treasury": treasury, "fred": fred, "ecb": ecb}


def build(previous, fetch=get, now=None, pause=1.1, sources=SOURCES):
    now = now or utc_now(); stamp = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    old, out, failures = (previous or {}).get("instruments", {}), {}, {}
    for item in CONFIG["instruments"]:
        key = item["symbol"]; known = old.get(key)
        slow = item["source"] != "kraken"
        if slow and known and not known["stale"]:                               # daily series: at most one call every 3 h
            age = now - datetime.fromisoformat(known["fetched"].replace("Z", "+00:00"))
            if age < timedelta(hours=3): out[key] = known; continue
        try:
            value = sources[item["source"]](item, fetch)
            out[key] = {**{k: item[k] for k in ("symbol", "name", "source", "unit", "digits")}, **value, "fetched": stamp, "stale": False}
        except (SourceError, ValueError, KeyError, StopIteration, IndexError, TypeError, ElementTree.ParseError) as e:
            failures[key] = f"{type(e).__name__}: {e}"[:160]
            print(f"{key}: keeping last verified value ({failures[key]})", file=sys.stderr)
            if known: out[key] = {**known, "stale": True}
        if item["source"] == "kraken": time.sleep(pause)
    live = [v["fetched"] for v in out.values() if v["source"] == "kraken" and not v["stale"]]
    return {"generated": stamp, "last_success": max(live) if live else (previous or {}).get("last_success"),
            "stale": not live, "failures": failures, "instruments": out, "clocks": clocks(now),
            "sessions": {"nyse": nyse_status(now), "lse": lse_status(now), "crypto": ["OPEN", "24/7"]}}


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
