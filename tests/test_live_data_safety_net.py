"""Direct regression test for the #148 incident itself: a route test that
makes the *exact* mistake test_discover_hreflang_reciprocity_in_real_html
made before it was fixed -- patching only scraper.fetch_all_exhibitions,
which is a no-op for "/" and "/discover" because app.py bound its own copy
of that reference at import time (see tests/test_seo_canonical_hreflang.py
for the direct fix, and docs/ai-handoff/CURRENT.md for the full writeup).

This test deliberately reproduces that ineffective mock, but with
scraper.MANUAL_FILE / scraper.ARCHIVE_FILE also patched to a temp directory.
It proves that even when a future test again forgets to patch
fetch_all_exhibitions at the effective layer, the real manual_exhibitions.json
and archive.json still cannot be mutated -- because the archiving pipeline's
own file targets are isolated independently of whichever fetch_all_exhibitions
reference actually got called. This is the structural safety net asked for
in #148: a fix for the one known broken test, plus a backstop that does not
depend on every future test getting the mock target right.
"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import app as webapp

REPO_ROOT = Path(__file__).resolve().parents[1]
REPO_MANUAL_FILE = REPO_ROOT / "manual_exhibitions.json"
REPO_ARCHIVE_FILE = REPO_ROOT / "archive.json"


class LiveDataSafetyNetTest(unittest.TestCase):
    def test_discover_route_cannot_touch_real_files_even_with_the_ineffective_mock(self):
        manual_before = REPO_MANUAL_FILE.read_bytes() if REPO_MANUAL_FILE.exists() else None
        archive_before = REPO_ARCHIVE_FILE.read_bytes() if REPO_ARCHIVE_FILE.exists() else None

        with tempfile.TemporaryDirectory() as d:
            manual_path = Path(d) / "manual_exhibitions.json"
            archive_path = Path(d) / "archive.json"
            # A deliberately expired row, so if fetch_all_exhibitions's real
            # scrape-and-archive path ran unmocked, it would try to write.
            manual_path.write_text(
                json.dumps(
                    {
                        "exhibitions": [
                            {
                                "museum": "zzz-safety-net-test",
                                "title_zh": "安全網テスト",
                                "dates": "2020/01/01 - 2020/02/01",
                            }
                        ]
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            with patch.object(webapp, "_load_master", return_value={"museums": [], "regions": {}, "categories": {}}), \
                 patch("scraper.fetch_all_exhibitions", return_value=[]), \
                 patch("scraper.MANUAL_FILE", manual_path), \
                 patch("scraper.ARCHIVE_FILE", archive_path):
                resp = webapp.app.test_client().get("/discover?lang=en")
            self.assertEqual(resp.status_code, 200)

        manual_after = REPO_MANUAL_FILE.read_bytes() if REPO_MANUAL_FILE.exists() else None
        archive_after = REPO_ARCHIVE_FILE.read_bytes() if REPO_ARCHIVE_FILE.exists() else None
        self.assertEqual(manual_before, manual_after)
        self.assertEqual(archive_before, archive_after)


if __name__ == "__main__":
    unittest.main()
