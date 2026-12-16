import unittest
from unittest.mock import patch

import app as webapp


class RegionConsistencyTest(unittest.TestCase):
    def test_every_venue_region_is_rendered_and_labelled(self):
        master = webapp._load_master()
        for venue in master["museums"]:
            with self.subTest(venue=venue["id"]):
                self.assertIn(venue["region"], webapp.REGION_ORDER)
                self.assertIn(venue["region"], master["regions"])

    def test_every_region_has_all_three_labels(self):
        master = webapp._load_master()
        for region_id in webapp.REGION_ORDER:
            with self.subTest(region=region_id):
                for lang in ("en", "ja", "zh"):
                    self.assertTrue(master["regions"][region_id].get(lang))

    def test_miaoli_is_labelled_and_follows_hsinchu(self):
        master = webapp._load_master()
        self.assertEqual(master["regions"]["miaoli"], {"en": "Miaoli", "ja": "苗栗", "zh": "苗栗"})
        order = webapp.REGION_ORDER
        self.assertEqual(order.index("miaoli"), order.index("hsinchu") + 1)

    def test_chishang_barn_is_in_taitung(self):
        venue = next(v for v in webapp._load_master()["museums"] if v["id"] == "chishangbarn")
        self.assertEqual(venue["region"], "taitung")

    def test_miaoli_exhibition_is_listed_on_home_page(self):
        row = {"museum": "miaobeiac", "title_zh": "苗栗測試展", "title_en": "Miaoli test", "dates": "2026.12.25 – 2027.03.14",
               "status": "upcoming", "link": "https://example.invalid/miaoli"}
        client = webapp.app.test_client()
        with patch.object(webapp, "fetch_all_exhibitions", return_value=[row]):
            for lang in ("zh", "ja", "en"):
                with self.subTest(lang=lang):
                    response = client.get(f"/?lang={lang}")
                    self.assertEqual(response.status_code, 200)
                    html = response.get_data(as_text=True)
                    self.assertIn('data-value="miaoli"', html)
                    self.assertIn("miaobeiac__苗栗測試展__20261225", html)


if __name__ == "__main__":
    unittest.main()
