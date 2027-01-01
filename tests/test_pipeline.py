"""Calendars, time zones, failure recovery and rendering, without network access."""
import json
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError, URLError
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
import calendars as cal
import fetch_market_data as fm
import generate_market_charts as charts
import generate_terminal as term
from validate_assets import check_live, check_svg

UTC, NY = ZoneInfo("UTC"), ZoneInfo("America/New_York")
def ny(*a): return datetime(*a, tzinfo=NY)


def fake(now, drop=(), price=100.0):
    """Provider responses shaped like the real ones."""
    def get(url):
        if any(d in url for d in drop): raise fm.SourceError("HTTP 503")
        if "kraken" in url:
            t0 = int(datetime(now.year, now.month, now.day, tzinfo=timezone.utc).timestamp())
            rows = [[t0 - 86400 * (99 - k), str(price + k), str(price + k + 2), str(price + k - 2), str(price + k + 1), "0", "5.5", 9] for k in range(100)]
            rows[50][6:] = ["0.0", 0]                                        # a day without trades
            return json.dumps({"error": [], "result": {"X": rows, "last": 1}}).encode()
        if "treasury" in url:
            return f'Date,"2 Yr","10 Yr"\n12/31/{now.year - 1},4.98,5.21\n12/30/{now.year - 1},4.83,5.06\n'.encode() if f"/{now.year - 1}/" in url else b'Date,"2 Yr","10 Yr"\n'
        if "fred" in url: return b"observation_date,DCOILWTICO\n2026-12-24,83.18\n2026-12-25,\n2026-12-28,82.42\n"
        ns = 'xmlns="http://www.ecb.int/vocabulary/2002-08-01/eurofxref"'
        return f'<E {ns}><Cube><Cube time="2026-12-31"><Cube currency="USD" rate="1.1"/><Cube currency="INR" rate="102.3"/></Cube><Cube time="2026-12-30"><Cube currency="USD" rate="1.1"/><Cube currency="INR" rate="102.0"/></Cube></Cube></E>'.encode()
    return get


def build(prev, now, **k):
    f = fake(now, **k); return fm.build(prev, f, now, 0, {**fm.SOURCES, "treasury": lambda i, g: fm.treasury(i, g, now), "fred": lambda i, g: fm.fred(i, g, now)})


class Calendars(unittest.TestCase):
    def test_sessions_in_winter_and_summer(self):
        for d in ((2027, 1, 5), (2027, 7, 7)):                                # EST and EDT
            for hm, want in (((3, 59), "CLOSED"), ((4, 0), "PRE-MARKET"), ((9, 30), "OPEN"), ((15, 59), "OPEN"), ((16, 0), "AFTER HOURS"), ((20, 0), "CLOSED")):
                self.assertEqual(cal.nyse_status(ny(*d, *hm).astimezone(UTC))[0], want, (d, hm))

    def test_daylight_saving_moves_the_open_in_utc(self):
        self.assertEqual(cal.nyse_status(datetime(2027, 3, 12, 14, 0, tzinfo=UTC))[0], "PRE-MARKET")
        self.assertEqual(cal.nyse_status(datetime(2027, 3, 15, 14, 0, tzinfo=UTC))[0], "OPEN")

    def test_weekends_and_holidays(self):
        self.assertEqual(cal.nyse_status(ny(2027, 1, 2, 12))[1], "WEEKEND")
        for d in ((2027, 1, 1), (2027, 1, 18), (2027, 2, 15), (2027, 3, 26), (2027, 5, 31), (2027, 6, 18), (2027, 7, 5), (2027, 9, 6), (2027, 11, 25), (2027, 12, 24)):
            self.assertEqual(cal.nyse_status(ny(*d, 12))[0], "CLOSED", d)
        self.assertNotIn(date(2027, 12, 31), cal.nyse_holidays(2027))          # 1 January 2028 is a Saturday: no Friday closure
        self.assertEqual(cal.nyse_status(ny(2026, 11, 27, 13, 1))[0], "AFTER HOURS")  # early close

    def test_easter(self):
        self.assertEqual([cal.easter(y) for y in (2024, 2025, 2026, 2027)], [date(2024, 3, 31), date(2025, 4, 20), date(2026, 4, 5), date(2027, 3, 28)])

    def test_clocks_cross_midnight(self):
        c = {x["city"]: x for x in cal.clocks(datetime(2027, 1, 1, 20, 0, tzinfo=UTC))}
        self.assertEqual((c["INDIA"]["time"], c["INDIA"]["day"]), ("01:30", "SAT 02 JAN")); self.assertEqual(c["NEW YORK"]["zone"], "EST")


class Recovery(unittest.TestCase):
    now = datetime(2027, 1, 1, 15, 0, tzinfo=UTC)

    def test_snapshot_and_previous_year_yields(self):
        s = build(None, self.now); self.assertFalse(s["failures"]); self.assertEqual(s["instruments"]["US10Y"]["observed"], "2026-12-31")
        self.assertEqual(s["instruments"]["WTI"]["previous"], 83.18); self.assertEqual(len(s["instruments"]["BTC"]["bars"]), 99)  # empty day dropped, not filled

    def test_outage_keeps_values_and_original_times(self):
        a = build(None, self.now); b = build(a, self.now + timedelta(hours=5), drop=("kraken", "treasury", "fred", "ecb"))
        self.assertTrue(b["stale"]); self.assertEqual(b["last_success"], a["last_success"])
        for k, v in b["instruments"].items():
            self.assertTrue(v["stale"]); self.assertEqual({**v, "stale": False}, a["instruments"][k])
        c = build(b, self.now + timedelta(hours=6)); self.assertFalse(c["stale"]); self.assertFalse(any(v["stale"] for v in c["instruments"].values()))

    def test_partial_outage_marks_only_that_source(self):
        a = build(None, self.now); b = build(a, self.now + timedelta(hours=5), drop=("fred",))
        self.assertEqual([k for k, v in b["instruments"].items() if v["stale"]], ["WTI"])

    def test_first_run_without_data_invents_nothing(self):
        self.assertEqual(build(None, self.now, drop=("kraken", "treasury", "fred", "ecb"))["instruments"], {})

    def test_backoff(self):
        waits, calls = [], []
        def limited(req, timeout): calls.append(1); raise HTTPError(req.full_url, 429, "", {"Retry-After": "7"}, BytesIO())
        with self.assertRaises(fm.SourceError): fm.get("https://x.test", limited, sleep=waits.append)
        self.assertEqual((len(calls), waits), (3, [7, 7]))
        def long(req, timeout): calls.append(1); raise HTTPError(req.full_url, 429, "", {"Retry-After": "600"}, BytesIO())
        with self.assertRaises(fm.SourceError): fm.get("https://x.test", long, sleep=waits.append)
        self.assertEqual(len(calls), 4)
        def down(req, timeout): raise URLError("down")
        with self.assertRaises(fm.SourceError): fm.get("https://x.test", down, sleep=lambda _: None)

    def test_rejects_malformed_bars(self):
        bad = json.dumps({"error": [], "result": {"X": [[0, "10", "9", "8", "10", "0", "1", 1]] * 70, "last": 0}}).encode()
        with self.assertRaises(fm.SourceError): fm.kraken({"pair": "X"}, lambda u: bad)


class Rendering(unittest.TestCase):
    def test_live_assets(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); now = Recovery.now; s = build(None, now); (d / "market_snapshot.json").write_text(json.dumps(s)); charts.panel(s, d); charts.ticker(s, d); term.footer(d, now)
            self.assertEqual(check_live(d), []); svg = (d / "market-panel.svg").read_text(encoding="utf-8")
            self.assertIn("HISTORICAL PLAYBACK", svg); self.assertIn("NEW YEAR&#x27;S DAY", svg); self.assertIn("01 JAN 15:00 UTC", svg)
            b = build(s, now + timedelta(hours=9), drop=("kraken",)); charts.panel(b, d); svg = (d / "market-panel.svg").read_text(encoding="utf-8")
            self.assertIn("STALE", svg); self.assertIn("01 JAN 15:00 UTC", svg)   # the old time stays on display

    def test_navigation(self):
        with tempfile.TemporaryDirectory() as t:
            term.nav(Path(t)); self.assertEqual([x for p in Path(t).glob("*.svg") for x in check_svg(p)], [])


if __name__ == "__main__":
    unittest.main()
