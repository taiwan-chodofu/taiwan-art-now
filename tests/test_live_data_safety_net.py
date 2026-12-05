"""Direct regression test for the #148 incident itself: a route test that
makes the *exact* mistake test_discover_hreflang_reciprocity_in_real_html
made before it was fixed -- patching only scraper.fetch_all_exhibitions,
which is a no-op for "/" and "/discover" because app.py bound its own copy
of that reference at import time (see tests/test_seo_canonical_hreflang.py
for the direct fix, and docs/ai-handoff/CURRENT.md for the full writeup).

This test deliberately reproduces that ineffective mock, with
scraper.MANUAL_FILE / scraper.ARCHIVE_FILE additionally patched to isolated
fixture paths this test itself controls (on top of the suite-wide isolation
tests/__init__.py already applies to every test by default -- this test's
own explicit patch is what lets it inspect the fixture's content directly,
not merely rely on the global backstop).

Per the 2026-12-05 review: a prior version of this test only asserted
HTTP 200 and that the real repo-root files were byte-unchanged -- which does
not prove the route actually reached the archiving code at all; a completely
different bug (e.g. the route raising and the mock silently absorbing it,
or _do_scrape_all() being skipped entirely) could have produced the exact
same "nothing changed" result for the wrong reason. This version instead
drives the isolated fixture to an expired state and asserts the fixture's
OWN archive.json/manual_exhibitions.json content afterward -- proving the
real archiving code path actually ran and actually moved the expired row,
which is the only way "the real files were never touched" is meaningful
evidence rather than a tautology.
"""
import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import app as webapp
import scraper


class LiveDataSafetyNetTest(unittest.TestCase):
    def test_discover_route_actually_archives_on_the_fixture_even_with_the_ineffective_mock(self):
        # Relative to "now", not a fixed calendar date -- see the matching
        # comment in test_scraper_manual_file_isolation.py for why a fixed
        # date eventually falls outside ARCHIVE_RETENTION_DAYS (365 days) and
        # silently breaks this assertion no matter how recent it looked when
        # written.
        now = datetime.now()
        expired_start = (now - timedelta(days=30)).strftime("%Y/%m/%d")
        expired_end = (now - timedelta(days=15)).strftime("%Y/%m/%d")
        with tempfile.TemporaryDirectory() as d:
            manual_path = Path(d) / "manual_exhibitions.json"
            archive_path = Path(d) / "archive.json"
            # Must also isolate CACHE_FILE to a fresh, nonexistent path of its
            # own: tests/__init__.py's suite-wide isolation points every test
            # at the SAME isolated CACHE_FILE for the whole run, so if any
            # earlier test already caused _do_scrape_all() to populate it,
            # fetch_all_exhibitions() would return that stale cache hit here
            # instead of falling through to the real archiving pipeline this
            # test exists to exercise -- found via the full-suite run, not
            # this file in isolation, which is exactly why that full run
            # matters as its own check, not just running the touched files.
            cache_path = Path(d) / "cache.json"
            expired_row = {
                "museum": "zzz-safety-net-test",
                "title_zh": "安全網テスト終了済み",
                "dates": f"{expired_start} - {expired_end}",
            }
            current_row = {
                "museum": "zzz-safety-net-test",
                "title_zh": "安全網テスト開催中",
                "dates": "2099/01/01 - 2099/02/01",
            }
            manual_path.write_text(
                json.dumps({"exhibitions": [expired_row, current_row]}, ensure_ascii=False),
                encoding="utf-8",
            )

            with patch.object(webapp, "_load_master", return_value={"museums": [], "regions": {}, "categories": {}}), \
                 patch("scraper.fetch_all_exhibitions", return_value=[]), \
                 patch.object(scraper, "MANUAL_FILE", manual_path), \
                 patch.object(scraper, "ARCHIVE_FILE", archive_path), \
                 patch.object(scraper, "CACHE_FILE", cache_path):
                resp = webapp.app.test_client().get("/discover?lang=en")
            self.assertEqual(resp.status_code, 200)

            # Prove the real archiving code actually ran against the
            # fixture, with the exact expected content -- not just that the
            # fixture files happened to remain byte-unchanged (which a
            # silently-skipped code path would also produce).
            self.assertTrue(archive_path.exists())
            archived = json.loads(archive_path.read_text(encoding="utf-8"))["exhibitions"]
            self.assertEqual(len(archived), 1)
            self.assertEqual(archived[0]["title_zh"], "安全網テスト終了済み")

            remaining = json.loads(manual_path.read_text(encoding="utf-8"))["exhibitions"]
            self.assertEqual(len(remaining), 1)
            self.assertEqual(remaining[0]["title_zh"], "安全網テスト開催中")
            self.assertNotIn("安全網テスト終了済み", [ex.get("title_zh") for ex in remaining])


if __name__ == "__main__":
    unittest.main()
