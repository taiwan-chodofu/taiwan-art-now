"""Display freshness boundaries; no application import or real data access."""
import unittest
from datetime import datetime, timezone, timedelta

from scripts.display_dates import recently_added, latest_update_date

TW = timezone(timedelta(hours=8))


class DisplayDateTest(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 20, 12, tzinfo=TW)

    def test_recent_calendar_window_is_unchanged(self):
        for value, expected in [
            ("2026-12-20", True), ("2026-12-13", True),
            ("2026-12-12", False), ("2026-12-21", False),
            ("2026-12-20T12:00:01+08:00", False),
            ("2026-12-20T12:00:00+08:00", True),
        ]:
            with self.subTest(value=value):
                self.assertEqual(recently_added(value, self.now), expected)

    def test_recent_normalizes_offset_before_calendar_day(self):
        # Source Dec12 is already Dec13 in Taiwan: exactly seven days old.
        self.assertTrue(recently_added("2026-12-12T20:00:00-05:00", self.now))
        # Source Dec13 is still Dec12 in Taiwan: eight days old.
        self.assertFalse(recently_added("2026-12-13T00:30:00+09:00", self.now))

    def test_invalid_timestamps_are_ignored(self):
        for value in [None, "", "not-a-date", 42, {}, "2026-02-30"]:
            with self.subTest(value=value):
                self.assertFalse(recently_added(value, self.now))
                self.assertIsNone(latest_update_date([value], self.now))

    def test_future_value_does_not_hide_valid_update(self):
        self.assertEqual(latest_update_date([
            "2026-12-21T09:00:00+09:00", "bad",
            "2026-12-19T14:00:00+08:00",
            "2026-12-20T11:00:00+08:00",
        ], self.now), "2026.12.20")

    def test_latest_compares_instants_not_strings(self):
        # Lexical max would select Dec19+14 (Taiwan Dec18).
        self.assertEqual(latest_update_date([
            "2026-12-19T00:30:00+14:00",
            "2026-12-18T23:30:00-12:00",
        ], self.now), "2026.12.19")

    def test_date_only_and_naive_values_assume_taiwan(self):
        self.assertTrue(recently_added("2026-12-20T11:00:00", self.now))
        self.assertEqual(latest_update_date(["2026-12-20"], self.now), "2026.12.20")

    def test_empty_or_future_only_has_no_update(self):
        self.assertIsNone(latest_update_date([], self.now))
        self.assertIsNone(latest_update_date(["2026-12-21"], self.now))

    def test_taiwan_midnight_boundary(self):
        value = "2026-12-21"
        self.assertFalse(recently_added(value, datetime(2026, 12, 20, 23, 59, 59, tzinfo=TW)))
        self.assertTrue(recently_added(value, datetime(2026, 12, 21, 0, 0, 0, tzinfo=TW)))


if __name__ == "__main__":
    unittest.main()
