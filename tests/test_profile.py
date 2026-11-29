"""Regression checks for cached evidence, static renders and untrusted event titles."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.error import URLError

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from build_readme import picture, safe_text, source_link, tree
from feed_common import snapshot
from generate_terminal import intro
from validate_assets import check_svg


class ProfileTests(unittest.TestCase):
    def test_failure_preserves_observations_and_observation_time(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"market.json"
            cached={"last_success":"2025-12-31T13:00:00Z","history":[{"value":"1.0201"}],"stale":False}
            path.write_text(json.dumps(cached),encoding="utf-8")
            def unavailable(previous):
                raise URLError("network unavailable")
            self.assertEqual(snapshot(path,True,unavailable),dict(cached,stale=True))
            self.assertEqual(snapshot(path,False,None)["history"],cached["history"])

    def test_no_timestamp_churn_for_unchanged_observations(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"snapshot.json"
            current=snapshot(path,True,lambda previous: {"values":[5]})
            before=path.read_bytes()
            self.assertEqual(snapshot(path,True,lambda previous: {"values":[5]}),current)
            self.assertEqual(path.read_bytes(),before)

    def test_subjects_are_inert_and_links_checked(self):
        self.assertNotIn("]",safe_text("fix ](link) <img>"))
        self.assertNotIn("<",safe_text("<img>"))
        with self.assertRaises(ValueError):
            source_link("commit","javascript:bad")

    def test_static_and_mobile_sources(self):
        tags=picture("assets/terminal/intro.svg","Introduction",mobile=True)
        self.assertIn("intro-mobile-static.svg",tags)
        self.assertIn("intro-static.svg",tags)
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"intro-static.svg"
            path.write_text(intro(420,False),encoding="utf-8")
            self.assertFalse(check_svg(path))

    def test_filesystem_uses_exact_repository_spelling(self):
        config=Path(__file__).resolve().parents[1]/"config/projects.json"
        projects=json.loads(config.read_text(encoding="utf-8"))["projects"]
        output=tree(projects)
        for p in projects:
            self.assertIn(p["url"],output)
            self.assertIn(p["repo"]+"/",output)


if __name__=="__main__":
    unittest.main()
