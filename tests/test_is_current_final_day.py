import unittest
from datetime import datetime

import scraper


class IsCurrentFinalDayTest(unittest.TestCase):
    def test_final_day_stays_current_all_day_and_expires_next_day(self):
        d = "2026.12.01 – 2026.12.20"
        self.assertTrue(scraper._is_current_exhibition(d, datetime(2026, 12, 20, 0, 0, 1)))
        self.assertTrue(scraper._is_current_exhibition(d, datetime(2026, 12, 20, 23, 59, 59)))
        self.assertFalse(scraper._is_current_exhibition(d, datetime(2026, 12, 21, 0, 0, 0)))

    def test_short_end_date_final_day(self):
        d = "2026.3.21 – 5.17"
        self.assertTrue(scraper._is_current_exhibition(d, datetime(2026, 5, 17, 15, 0)))
        self.assertFalse(scraper._is_current_exhibition(d, datetime(2026, 5, 18, 0, 0)))


if __name__ == "__main__":
    unittest.main()
