"""Characterization test, not a bug fix. /exhibition/<museum>/<idx>,
sitemap.xml, and the og-image route (app.py) all address an exhibition by
its position within manual_exhibitions.json's list for that museum --
there is no stable identity yet (this is exactly the gap #102/#108 exists
to close; see docs/exhibition-identity-contract.md and
docs/exhibition-identity-cutover-gates.md).

This means a URL is NOT tied to a specific exhibition: it is tied to a
*slot*. archive_expired.py's daily cron removes expired exhibitions from
that same list, which shifts every later same-museum exhibition's idx down
by one. A URL indexed by a search engine, bookmarked, or shared before an
earlier exhibition at the same museum expires will silently serve a
DIFFERENT exhibition's content afterward -- no 404, no redirect, just the
wrong page under an old, previously-correct URL.

Confirmed with real data: 27/~75 museums in manual_exhibitions.json
currently have 2+ exhibitions, so this is not a corner case -- it is a
live, continuously-recurring risk under the current ordinal scheme.
This test locks in that current (undesirable) behavior as a known
baseline. It must start failing -- and be deleted or rewritten -- once
stable identity URLs (scripts/exhibition_public_routes.py,
scripts/exhibition_public_url.py) are actually cut over in production;
until then it documents why that cutover matters, not a regression to fix
here. No production code, data, or routing is changed by this PR."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import archive_expired


def run_archive(manual_exhibitions):
    with tempfile.TemporaryDirectory() as d:
        manual_path = Path(d) / "manual_exhibitions.json"
        archive_path = Path(d) / "archive.json"
        manual_path.write_text(json.dumps({"exhibitions": manual_exhibitions}), encoding="utf-8")
        archive_path.write_text(json.dumps({"exhibitions": []}), encoding="utf-8")
        with patch.object(archive_expired, "MANUAL_FILE", manual_path), \
             patch.object(archive_expired, "ARCHIVE_FILE", archive_path), \
             patch.object(archive_expired, "check_possible_extension", lambda ex, today, end: None), \
             patch.object(archive_expired, "send_recheck_notification", lambda *a, **kw: None):
            archive_expired.run()
        return json.loads(manual_path.read_text(encoding="utf-8"))["exhibitions"]


EXPIRED_DATES = "2020/01/01 - 2020/02/01"
CURRENT_DATES = "2099/01/01 - 2099/02/01"


class OrdinalUrlIdentityRiskTest(unittest.TestCase):
    def test_archiving_an_earlier_exhibition_reassigns_a_later_sibling_idx(self):
        # Same museum, two exhibitions. "A" expired, "B" still running.
        # Both app.py's og-image/detail routes and sitemap.xml build this
        # same filtered, order-preserved per-museum list: [ex for ex in
        # exhibitions if ex.get("museum") == museum_id].
        a = {"museum": "m1", "title_zh": "A", "dates": EXPIRED_DATES, "link": ""}
        b = {"museum": "m1", "title_zh": "B", "dates": CURRENT_DATES, "link": ""}
        before = [a, b]
        self.assertEqual(before[1]["title_zh"], "B")  # /exhibition/m1/1 == B, today

        after = run_archive([a, b])
        self.assertEqual([ex["title_zh"] for ex in after], ["B"])
        # The URL that used to mean "A" (idx 0) now means B; nothing links
        # /exhibition/m1/1 (what used to resolve to B) to anything anymore
        # -- it 404s -- while /exhibition/m1/0 silently changed meaning
        # instead of 404ing or redirecting.
        self.assertEqual(after[0]["title_zh"], "B")

    def test_real_dataset_has_many_museums_exposed_to_this_risk(self):
        manual = json.loads(Path("manual_exhibitions.json").read_text(encoding="utf-8"))
        by_museum = {}
        for ex in manual["exhibitions"]:
            by_museum.setdefault(ex.get("museum"), []).append(ex)
        multi = [m for m, exs in by_museum.items() if len(exs) >= 2]
        # Not a magic threshold -- just evidence this is common, not rare.
        self.assertGreater(len(multi), 10)


if __name__ == "__main__":
    unittest.main()
