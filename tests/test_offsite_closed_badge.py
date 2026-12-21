"""CLOSED TODAY badge must not be shown for off-site exhibitions (home venue's calendar is irrelevant)."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from tests.test_offsite_location import MASTER, ROWS  # noqa: E402


class OffsiteClosedBadgeTests(unittest.TestCase):
    def setUp(self):
        import app as A
        p1 = mock.patch("scraper.fetch_all_exhibitions", return_value=ROWS)
        p2 = mock.patch.object(A, "_load_master", return_value=MASTER)
        p3 = mock.patch.object(A, "_is_closed_today", return_value=True)  # force home venue closed
        for p in (p1, p2, p3):
            p.start()
            self.addCleanup(p.stop)
        self.client = A.app.test_client()

    def _html(self, idx, lang):
        return self.client.get(f"/exhibition/home/{idx}?lang={lang}").get_data(as_text=True)

    def test_offsite_has_no_closed_badge_in_all_languages(self):
        for lang in ("zh", "en", "ja"):
            with self.subTest(lang=lang):
                self.assertNotIn("CLOSED TODAY", self._html(1, lang))

    def test_onsite_keeps_closed_badge_in_all_languages(self):
        for lang in ("zh", "en", "ja"):
            with self.subTest(lang=lang):
                self.assertIn("CLOSED TODAY", self._html(0, lang))


if __name__ == "__main__":
    unittest.main()
