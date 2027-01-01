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


def fake(now, drop=(), year_file=True):
    """Provider responses shaped like the real ones: one value per weekday up to yesterday."""
    days = [d for d in (now.date() - timedelta(days=k) for k in range(700, 0, -1)) if d.weekday() < 5]

    def get(url):
        if any(d in url for d in drop): raise fm.SourceError("HTTP 503")
        if "treasury" in url:
            y = int(url.split("daily-treasury-rates.csv/")[1][:4])
            return ("Date,\"2 Yr\",\"10 Yr\",\"30 Yr\"\n" + "".join(f"{d:%m/%d/%Y},{4 + k / 1000:.3f},{5 + k / 1000:.3f},{6 + k / 1000:.3f}\n" for k, d in enumerate(days) if d.year == y)).encode()
        if "fred" in url:
            s = url.split("id=")[1].split("&")[0]; return (f"observation_date,{s}\n" + "".join(f"{d},{'' if k % 9 == 4 else 80 + k % 5}\n" for k, d in enumerate(days))).encode()
        return ("KEY,CURRENCY,TIME_PERIOD,OBS_VALUE\n" + "".join(f"x,{c},{d},{v + k / 1e4:.4f}\n" for k, d in enumerate(days) for c, v in (("USD", 1.1), ("INR", 102.), ("JPY", 170.), ("GBP", .84)))).encode()
    return get


def build(prev, now, **k): return fm.build(prev, fake(now, **k), now)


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

    def test_weekly_bars_use_only_observations(self):
        s = build(None, self.now); self.assertFalse(s["failures"]); self.assertEqual(s["instruments"]["US10Y"]["observed"], "2026-12-31")
        pts = [("2026-01-%02d" % d, float(d)) for d in range(5, 31)] + [("2026-02-%02d" % d, 50. - d) for d in range(1, 29)] + [("2026-03-%02d" % d, 9.) for d in range(1, 20)]
        b = {x[0]: x for x in fm.series(pts)["bars"]}; self.assertEqual(b["2026-01-05"], ["2026-01-05", 5., 11., 5., 11., 6.]); self.assertEqual(b["2026-02-02"], ["2026-02-02", 48., 48., 42., 42., 6.])
        with self.assertRaises(fm.SourceError): fm.series(pts[:20])

    def test_outage_keeps_values_and_original_times(self):
        a = build(None, self.now); b = build(a, self.now + timedelta(hours=5), drop=("treasury", "fred", "ecb"))
        self.assertTrue(b["stale"]); self.assertEqual(b["last_success"], a["last_success"])
        for k, v in b["instruments"].items():
            self.assertTrue(v["stale"]); self.assertEqual({**v, "stale": False}, a["instruments"][k])
        c = build(b, self.now + timedelta(hours=6)); self.assertFalse(c["stale"]); self.assertFalse(any(v["stale"] for v in c["instruments"].values()))

    def test_partial_outage_marks_only_that_source(self):
        a = build(None, self.now); b = build(a, self.now + timedelta(hours=5), drop=("fred",))
        self.assertEqual([k for k, v in b["instruments"].items() if v["stale"]], ["WTI", "BRENT", "HHGAS"]); self.assertFalse(b["stale"])

    def test_first_run_without_data_invents_nothing(self):
        self.assertEqual(build(None, self.now, drop=("treasury", "fred", "ecb"))["instruments"], {})

    def test_missing_new_year_file(self):
        self.assertNotIn("US10Y", build(None, self.now, drop=("csv/2027",))["failures"])

    def test_providers_are_asked_once_and_not_too_often(self):
        calls = []; f = fake(self.now); g = lambda u: (calls.append(u), f(u))[1]
        a = fm.build(None, g, self.now); self.assertEqual(len(calls), len(set(calls))); n = len(calls)
        fm.build(a, g, self.now + timedelta(minutes=15)); self.assertEqual(len(calls), n)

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


class Rendering(unittest.TestCase):
    def test_live_assets(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); now = Recovery.now; s = build(None, now); (d / "market_snapshot.json").write_text(json.dumps(s)); charts.panel(s, d); charts.ticker(s, d); term.footer(d, now)
            self.assertEqual(check_live(d), []); svg = (d / "market-panel.svg").read_text(encoding="utf-8")
            self.assertIn("HISTORICAL PLAYBACK", svg); self.assertIn("NEW YEAR&#x27;S DAY", svg); self.assertIn("01 JAN 15:00 UTC", svg)
            b = build(s, now + timedelta(hours=9), drop=("treasury", "fred", "ecb")); charts.panel(b, d); svg = (d / "market-panel.svg").read_text(encoding="utf-8")
            self.assertIn("STALE", svg); self.assertIn("01 JAN 15:00 UTC", svg)   # the old time stays on display

    def test_navigation(self):
        with tempfile.TemporaryDirectory() as t:
            term.nav(Path(t)); self.assertEqual([x for p in Path(t).glob("*.svg") for x in check_svg(p)], [])


if __name__ == "__main__":
    unittest.main()
