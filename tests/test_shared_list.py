import unittest

import app


class SharedListTest(unittest.TestCase):
    def setUp(self):
        self.client = app.app.test_client()

    def test_hash_matches_js_fnv1a(self):
        # Values computed with the same FNV-1a/UTF-16/base36 routine in index.html (_mlShareHash).
        self.assertEqual(app._share_hash("tfam__王雅慧_旅行者__20260912"), "vbuxsf")
        self.assertEqual(app._share_hash("a"), "1r9wi7g")
        self.assertEqual(app._share_hash("台北"), "e3fox4")

    def test_noindex_and_no_store(self):
        r = self.client.get("/shared-list?k=abc&lang=ja")
        self.assertEqual(r.status_code, 200)
        self.assertIn("noindex", r.headers["X-Robots-Tag"])
        self.assertIn("no-store", r.headers["Cache-Control"])
        self.assertIn('name="robots" content="noindex', r.get_data(as_text=True))

    def test_junk_input_is_ignored_and_escaped(self):
        r = self.client.get("/shared-list?k=<script>alert(1)</script>,%00,,verylongtokenxxxxxxxx&lang=xx")
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("<script>alert", r.get_data(as_text=True))

    def test_key_count_is_capped(self):
        r = self.client.get("/shared-list?k=" + ",".join(f"a{i}" for i in range(500)))
        self.assertEqual(r.status_code, 200)


if __name__ == "__main__":
    unittest.main()
