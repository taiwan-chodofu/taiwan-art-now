import unittest
from scripts.exhibition_identity import IdentityRegistry

A = "c13b2097-03c7-4d8d-9e47-73df7cf8a129"
B = "4a356cd0-cf7d-4cc3-87d0-23e6f9a3bd6e"

class RegistryTest(unittest.TestCase):
    def test_reorder_and_shared_url(self):
        a = dict(exhibition_id=A, title_zh="Same", link="same")
        b = dict(a, exhibition_id=B)
        for rows in ([a,b], [b,a]):
            r = IdentityRegistry(rows)
            self.assertEqual(r.lookup(A), a)
            self.assertEqual(r.lookup(B), b)
    def test_edits(self):
        r = IdentityRegistry([dict(exhibition_id=A, title_zh="New", dates="Extended")])
        self.assertEqual(r.lookup(A)["title_zh"], "New")
    def test_fail_closed(self):
        for rows in ([{}], [dict(exhibition_id="dryrun-x")], [dict(exhibition_id=A)]*2):
            with self.assertRaises(ValueError):
                IdentityRegistry(rows)
    def test_unknown(self):
        r = IdentityRegistry([dict(exhibition_id=A)])
        for key in (B, None, "0", A.upper()):
            self.assertIsNone(r.lookup(key))
    def test_copy(self):
        a = dict(exhibition_id=A, artists=["X"])
        r = IdentityRegistry([a])
        a["artists"].append("Y")
        r.lookup(A)["artists"].append("Z")
        self.assertEqual(r.lookup(A)["artists"], ["X"])
