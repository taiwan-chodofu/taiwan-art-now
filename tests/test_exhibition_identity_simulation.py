import unittest
from scripts.simulate_exhibition_identity import simulate

class SimulationTest(unittest.TestCase):
    def test_repeatable_and_reordered(self):
        rows = [dict(museum="a", title_zh="X"), dict(museum="a", title_zh="Y")]
        mapping = lambda r: {x["legacy_key"]: x["simulated_id"] for x in simulate(r)["candidates"]}
        self.assertEqual(mapping(rows), mapping(rows[::-1]))
        self.assertEqual(len(set(mapping(rows).values())), 2)
    def test_ambiguous(self):
        r = simulate([dict(museum="a", title_zh="X"), dict(museum="a", title_zh="X", dates="new"), {}])
        self.assertEqual(r["unresolved"], [0, 1, 2])
        self.assertEqual(r["candidates"], [])
    def test_separator_collision(self):
        r = simulate([dict(museum="a__b", title_zh="c"), dict(museum="a", title_zh="b__c")])
        self.assertEqual(r["unresolved"], [0, 1])
    def test_date_and_url_changes(self):
        a = dict(museum="a", title_zh="X", dates="old", link="old")
        b = dict(a, dates="new", link="new")
        self.assertEqual(simulate([a]), simulate([b]))
    def test_no_production_authorization(self):
        r = simulate([dict(museum="a", title_zh="X")])
        self.assertFalse(r["production_ready"])
        self.assertFalse(r["historical_mapping_verified"])
        self.assertTrue(r["candidates"][0]["simulated_id"].startswith("dryrun-"))
