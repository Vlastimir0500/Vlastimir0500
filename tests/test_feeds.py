"""Refresh boundaries for official feeds and the visible fallback data."""

import json
import sys
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import generate_activity as activity
import generate_ticker as market


class MarketTests(unittest.TestCase):
    def test_one_missing_quote_cannot_shift_the_daily_baseline(self):
        data = {"history": [
            {"date": "2026-11-24", "rates": {"USD": "1.1", "JPY": "173.1"}},
            {"date": "2026-11-25", "rates": {"USD": "1.2"}},
            {"date": "2026-11-26", "rates": {"USD": "1.3", "JPY": "174.0"}},
        ]}
        quotes = market.instruments(data)
        self.assertEqual([q[0] for q in quotes], ["USD"])
        self.assertAlmostEqual(quotes[0][3], (1.3 / 1.2 - 1) * 100)

    def test_failed_or_regressed_feed_cannot_replace_cache(self):
        old_xml = b'<Cube><Cube time="2025-01-02"><Cube currency="USD" rate="1.1"/></Cube><Cube time="2025-01-03"><Cube currency="USD" rate="1.2"/></Cube></Cube>'
        with patch.object(market, "read_url", return_value=old_xml):
            with self.assertRaisesRegex(ValueError, "older than"):
                market.fetch({"history": [{"date": "2025-01-06"}]})
            self.assertTrue(market.fetch({})["stale"])
        with patch.object(market, "read_url", return_value=b"<invalid"):
            with self.assertRaisesRegex(ValueError, "Invalid ECB XML"):
                market.fetch({})

    def test_static_fallback_includes_each_quote_without_animation(self):
        data = json.loads((market.ROOT / "data/markets.json").read_text(encoding="utf-8"))
        rendered = ET.fromstring(market.ticker(data, 380, False))
        labels = [e.text for e in rendered.findall(".//{*}text")]
        self.assertTrue(all("EUR/" + name in labels for name, *_ in market.instruments(data)))
        self.assertIsNone(rendered.find(".//{*}animateTransform"))


class GitHubTests(unittest.TestCase):
    def test_graphql_boundaries_pagination_and_release_handling(self):
        end = datetime.now(timezone.utc).date() - timedelta(days=1)
        start = end - timedelta(days=(end.weekday()+1) % 7 + 84)
        days = [{"date": (start+timedelta(days=i)).isoformat(), "contributionCount": i % 7}
                for i in range((end-start).days+1)]
        pages = []

        def query(url, payload):
            cursor = payload["variables"]["cursor"]
            pages.append(cursor)
            name = "Module" if cursor is None else "Module2"
            repo = {"name": name, "url": f"https://github.com/test/{name}", "stargazerCount": 1,
                    "forkCount": 0, "primaryLanguage": None, "defaultBranchRef": None,
                    "pushedAt": None, "latestRelease": {"name": None, "tagName": "v1", "isDraft": False,
                                                          "url": "https://github.com/test/module/releases/tag/v1",
                                                          "publishedAt": "2025-01-01T00:00:00Z"}}
            return json.dumps({"data": {"user": {
                "contributionsCollection": {"contributionCalendar": {"weeks": [{"contributionDays": days}]}},
                "repositories": {"nodes": [repo], "pageInfo": {"hasNextPage": cursor is None, "endCursor": "p2"}},
            }}})

        with patch.object(activity, "read_url", side_effect=query), patch.object(activity, "read_achievements", return_value=None):
            result = activity.fetch({})
        self.assertEqual(pages, [None, "p2"])
        self.assertEqual(len(result["repos"]), 2)
        self.assertEqual(result["commits"], [])
        self.assertEqual(result["releases"][0]["title"], "v1")
        self.assertEqual(result["calendar"]["days"][end.isoformat()], days[-1]["contributionCount"])

    def test_bad_responses_leave_the_refresh_to_use_its_cache(self):
        for reply in ({"data": None, "errors": ["rate limited"]}, {"data": None}):
            with patch.object(activity, "read_url", return_value=json.dumps(reply)):
                with self.assertRaises(ValueError):
                    activity.fetch({})


if __name__ == "__main__":
    unittest.main()
