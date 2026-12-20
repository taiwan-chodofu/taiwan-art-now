"""Regression coverage for the final-day expiry bug in scraper._remove_expired.

_parse_date_range returns midnight datetimes, while _now_tw returns the Taiwan
wall-clock time of day. Comparing `end_dt < today` therefore made an
exhibition's LAST day expire at 00:00:01 instead of at the start of the next
day, so it vanished from listings (and was archived) while still on view.

All data here is synthetic and every archive/manual write is stubbed: the tests
patch scraper._archive_exhibitions and never touch the real
manual_exhibitions.json / archive.json. _now_tw is patched only inside
scraper (the cache TTL logic keeps using real wall-clock time).
"""
import unittest
from datetime import datetime
from unittest.mock import patch

import scraper


def _row(dates, **extra):
    row = {"museum": "synthetic", "title_zh": "合成展", "dates": dates}
    row.update(extra)
    return row


class FinalDayInclusiveExpiryTest(unittest.TestCase):
    def _run(self, now, rows):
        archived = []
        with patch.object(scraper, "_now_tw", return_value=now), \
             patch.object(scraper, "_archive_exhibitions", side_effect=lambda e: archived.extend(e)):
            visible = scraper._remove_expired([dict(r) for r in rows])
        return visible, archived

    def test_final_day_stays_visible_all_day(self):
        row = _row("2026.12.09 – 2026.12.20")
        for now in (datetime(2026, 12, 19, 23, 59, 59), datetime(2026, 12, 20, 0, 0, 0),
                    datetime(2026, 12, 20, 0, 0, 1), datetime(2026, 12, 20, 12, 0, 0),
                    datetime(2026, 12, 20, 23, 59, 59)):
            with self.subTest(now=now):
                visible, archived = self._run(now, [row])
                self.assertEqual(len(visible), 1)
                self.assertEqual(visible[0]["status"], "current")
                self.assertEqual(archived, [])

    def test_next_day_midnight_expires_and_calls_archive_callback(self):
        row = _row("2026.12.09 – 2026.12.20")
        for now in (datetime(2026, 12, 21, 0, 0, 0), datetime(2026, 12, 21, 0, 0, 1)):
            with self.subTest(now=now):
                visible, archived = self._run(now, [row])
                self.assertEqual(visible, [])
                self.assertEqual([a["title_zh"] for a in archived], ["合成展"])

    def test_abbreviated_end_date_same_year(self):
        row = _row("2026.12.09 – 12.20")
        visible, archived = self._run(datetime(2026, 12, 20, 15, 0, 0), [row])
        self.assertEqual((len(visible), archived), (1, []))
        visible, archived = self._run(datetime(2026, 12, 21, 0, 0, 0), [row])
        self.assertEqual((visible, len(archived)), ([], 1))

    def test_abbreviated_end_date_cross_year(self):
        row = _row("2026.12.20 – 01.10")  # ends 2027-01-10
        visible, archived = self._run(datetime(2027, 1, 10, 18, 0, 0), [row])
        self.assertEqual((len(visible), archived), (1, []))
        visible, archived = self._run(datetime(2027, 1, 11, 0, 0, 0), [row])
        self.assertEqual((visible, len(archived)), ([], 1))

    def test_upcoming_behaviour_unchanged(self):
        row = _row("2026.12.25 – 2027.01.31")
        visible, archived = self._run(datetime(2026, 12, 20, 12, 0, 0), [row])
        self.assertEqual(len(visible), 1)
        self.assertEqual(visible[0]["status"], "upcoming")
        self.assertEqual(archived, [])

    def test_far_future_still_skipped_and_long_past_still_expired(self):
        far = _row("2027.06.01 – 2027.07.01")
        past = _row("2026.01.01 – 2026.02.01", title_zh="過去展")
        visible, archived = self._run(datetime(2026, 12, 20, 12, 0, 0), [far, past])
        self.assertEqual(visible, [])
        self.assertEqual([a["title_zh"] for a in archived], ["過去展"])

    def test_start_day_midnight_is_current(self):
        row = _row("2026.12.20 – 2027.01.10")
        visible, _ = self._run(datetime(2026, 12, 20, 0, 0, 0), [row])
        self.assertEqual(visible[0]["status"], "current")


if __name__ == "__main__":
    unittest.main()
