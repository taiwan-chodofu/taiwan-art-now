import unittest
from scripts.audit_exhibition_identity import audit

class IdentityAuditTest(unittest.TestCase):
    def test_unique(self):
        r = audit([dict(museum="a", title_zh="X"), dict(museum="b", title_zh="X")])
        self.assertEqual(r["candidate_count"], 2)
        self.assertFalse(r["migration_authorized"])
    def test_collisions(self):
        a = dict(museum="a", title_zh="X", link="https://example.org", exhibition_id="id")
        r = audit([a, dict(a, dates="extended")])
        self.assertEqual(r["legacy_collisions"], [[0, 1]])
        self.assertEqual(r["shared_urls"], [[0, 1]])
        self.assertEqual(r["duplicate_ids"], [[0, 1]])
        self.assertEqual(r["candidate_count"], 0)
    def test_missing(self):
        r = audit([{}, dict(museum="a", title_en="English"), dict(museum=" ", title_zh="X")])
        self.assertEqual(r["missing_legacy_key"], [0, 2])
        self.assertEqual(r["candidate_count"], 1)
    def test_reorder(self):
        a = [dict(museum="a", title_zh="X"), dict(museum="a", title_zh="Y")]
        self.assertEqual(audit(a), audit(a[::-1]))
    def test_empty(self):
        self.assertEqual(audit([])["total"], 0)
