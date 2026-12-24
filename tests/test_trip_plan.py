import unittest
from datetime import date

import trip_plan as tp
import app as app_module

MON, TUE = date(2026, 12, 21), date(2026, 12, 22)


class VenueClosedTests(unittest.TestCase):
    def test_weekly_closed_day(self):
        self.assertTrue(tp.venue_closed_on({"closed_days": [0]}, MON))
        self.assertFalse(tp.venue_closed_on({"closed_days": [0]}, TUE))

    def test_legacy_closed_day(self):
        self.assertTrue(tp.venue_closed_on({"closed_day": 0}, MON))

    def test_holiday_skips_weekly_closure(self):
        self.assertFalse(tp.venue_closed_on({"closed_days": [0]}, MON, is_holiday=True))

    def test_temp_closure_wins_even_on_holiday(self):
        v = {"closed_days": [], "temp_closure_start": "2026-12-20", "temp_closure_end": "2026-12-25"}
        self.assertTrue(tp.venue_closed_on(v, MON, is_holiday=True))

    def test_monthly_nth_weekday(self):
        v = {"closed_monthly_weekday": 0, "closed_monthly_nth": 3}
        self.assertTrue(tp.venue_closed_on(v, MON))            # 3rd Monday of Dec 2026
        self.assertFalse(tp.venue_closed_on(v, date(2026, 12, 14)))


class BuildPlanTests(unittest.TestCase):
    def setUp(self):
        self.venues = {"a": {"closed_days": [0]}, "b": {}}
        self.items = [
            {"museum": "a", "title": "A1", "start": date(2026, 12, 1), "end": date(2026, 12, 31)},
            {"museum": "b", "title": "B1", "start": date(2026, 12, 22), "end": date(2026, 12, 23)},
            {"museum": "b", "title": "OneDay", "start": date(2026, 12, 22), "end": None},
        ]

    def test_closed_venue_listed_separately(self):
        plan = tp.build_plan(self.items, self.venues, MON, TUE)
        self.assertEqual([v["museum"] for v in plan[0]["venues"]], [])
        self.assertEqual(plan[0]["closed_venues"], ["a"])
        self.assertEqual({v["museum"] for v in plan[1]["venues"]}, {"a", "b"})

    def test_open_end_is_one_day_only(self):
        plan = tp.build_plan(self.items, self.venues, TUE, date(2026, 12, 23))
        titles = lambda d: [i["title"] for v in d["venues"] for i in v["items"]]
        self.assertIn("OneDay", titles(plan[0]))
        self.assertNotIn("OneDay", titles(plan[1]))

    def test_range_capped(self):
        plan = tp.build_plan([], {}, MON, date(2027, 6, 1))
        self.assertEqual(len(plan), tp.MAX_DAYS)


class PageTests(unittest.TestCase):
    def test_page_renders_in_all_languages(self):
        c = app_module.app.test_client()
        for lang in ("zh", "ja", "en"):
            r = c.get(f"/plan?lang={lang}&from=2026-12-24&to=2026-12-26")
            self.assertEqual(r.status_code, 200, lang)
            self.assertIn("noindex", r.get_data(as_text=True))
            self.assertIn('data-ga-page="plan"', r.get_data(as_text=True))

    def test_bad_input_falls_back(self):
        r = app_module.app.test_client().get("/plan?from=bad&to=worse&region=nope")
        self.assertEqual(r.status_code, 200)


if __name__ == "__main__":
    unittest.main()
