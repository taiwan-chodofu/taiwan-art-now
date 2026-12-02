import unittest
from datetime import date
from app import _normalize_dates
from scripts.exhibition_identity_eligibility import viewing_state

class EligibilityTest(unittest.TestCase):
    def test_states(self):
        today=date(2026,11,29)
        for raw,expected in [
            ("2026.11.01 – 2026.11.29","current"),
            ("2026.11.29 – 2026.12.01","current"),
            ("2026.11.30 – 2026.12.01","upcoming"),
            ("2026.11.01 – 2026.11.28","ended"),
            ("2026.11.29","unknown"),
            ("2026.12.01 – 2026.11.01","unknown"),
            ("2026.11.31 – 2026.12.01","unknown"),
            ("","unknown")]:
            self.assertEqual(viewing_state({"dates":raw},_normalize_dates,today),expected)
        self.assertEqual(viewing_state({"identity_lifecycle":"archived","dates":"2026.11.01 – 2026.12.01"},_normalize_dates,today),"archived")
