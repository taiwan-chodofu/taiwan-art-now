import ast
import unittest
from datetime import date, datetime, timezone
from unittest.mock import patch
from pathlib import Path

# Execute only holiday definitions, without starting the web app or scraper.
tree = ast.parse((Path(__file__).resolve().parents[1] / "app.py").read_text(encoding="utf-8"))
names = {"TAIWAN_HOLIDAYS_2026", "TAIWAN_HOLIDAYS_2027", "TAIWAN_HOLIDAYS_BY_YEAR"}
nodes = [n for n in tree.body if (
    isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in names for t in n.targets)
) or (isinstance(n, ast.FunctionDef) and n.name in {"_holiday_for_date", "_is_closed_today", "_get_holiday_today"})]
ns = {}
exec(compile(ast.Module(body=nodes, type_ignores=[]), "app.py", "exec"), ns)
holiday = ns["_holiday_for_date"]

class HolidayTests(unittest.TestCase):
    def test_year_boundary(self):
        self.assertEqual(holiday(date(2026,12,31)), "跨年")
        self.assertEqual(holiday(date(2027,1,1)), "元旦")
        self.assertIsNotNone(holiday(date(2027,12,31)))

    def test_official_substitutes(self):
        for month, day in [(2,9),(2,10),(3,1),(4,6),(4,30),(10,11),(12,24)]:
            with self.subTest(month=month, day=day):
                self.assertIsNotNone(holiday(date(2027,month,day)))

    def test_ordinary_weekend(self):
        self.assertIsNone(holiday(date(2027,1,2)))
        self.assertIsNone(holiday(date(2027,1,3)))

    def test_unknown_year(self):
        # Current fallback only; missing year must not be interpreted as verified opening.
        self.assertIsNone(holiday(date(2028,1,1)))

    def test_date_keys(self):
        for year, days in ns["TAIWAN_HOLIDAYS_BY_YEAR"].items():
            for key, label in days.items():
                self.assertEqual(date.fromisoformat(key).year, year)
                self.assertTrue(label)

class ClosureTests(unittest.TestCase):
    def at(self, instant, fn, *args, **kwargs):
        class Fixed(datetime):
            @classmethod
            def now(cls, tz=None):
                return instant.astimezone(tz)
        with patch("datetime.datetime", Fixed):
            return ns[fn](*args, **kwargs)

    def test_taiwan_midnight(self):
        self.assertEqual(self.at(datetime(2026,12,31,15,59,tzinfo=timezone.utc), "_get_holiday_today"), "跨年")
        self.assertEqual(self.at(datetime(2026,12,31,16,0,tzinfo=timezone.utc), "_get_holiday_today"), "元旦")

    def test_temporary_closure_overrides_holiday(self):
        self.assertTrue(self.at(datetime(2027,1,1,tzinfo=timezone.utc), "_is_closed_today", 4, temp_closure_start="2027-01-01", temp_closure_end="2027-01-02"))

    def test_holiday_skips_regular_closure(self):
        self.assertFalse(self.at(datetime(2027,1,1,tzinfo=timezone.utc), "_is_closed_today", 4))

    def test_regular_and_monthly_closure(self):
        instant = datetime(2027,1,4,tzinfo=timezone.utc)
        self.assertTrue(self.at(instant, "_is_closed_today", 0))
        self.assertTrue(self.at(instant, "_is_closed_today", None, closed_days=[0,1]))
        self.assertTrue(self.at(instant, "_is_closed_today", 1, closed_monthly_weekday=0))
        self.assertFalse(self.at(instant, "_is_closed_today", 0, closed_monthly_weekday=0, closed_monthly_nth=2))

if __name__ == "__main__":
    unittest.main()
