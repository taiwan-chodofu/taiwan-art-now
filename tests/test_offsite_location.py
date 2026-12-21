"""Off-site exhibitions (location differs from the venue's address) must not be
presented with the venue's address, hours, map link or nearby distance."""
import unittest
from unittest import mock

from scripts.offsite_location import offsite_location

KEELUNG = ["台北市大安區基隆路二段112號7樓", "7F, No. 112, Sec. 2, Keelung Rd., Da'an Dist., Taipei"]


class OffsiteLocationTests(unittest.TestCase):
    def test_different_address_is_offsite(self):
        ex = {"location": "華山1914文化創意產業園區 紅磚區西7-2（台北市中正區八德路一段1號）"}
        self.assertEqual(offsite_location(ex, KEELUNG), ex["location"])

    def test_same_address_is_not_offsite(self):
        ex = {"location": "多納藝術（台北市大安區基隆路二段112號7樓）"}
        self.assertEqual(offsite_location(ex, KEELUNG), "")

    def test_taiwan_character_variant_is_normalised(self):
        ex = {"location": "臺南市美術館（臺南市中西區南門路37號）"}
        self.assertEqual(offsite_location(ex, ["台南市中西區南門路37號"]), "")

    def test_no_street_number_is_never_flagged(self):
        self.assertEqual(offsite_location({"location": "二樓展間"}, KEELUNG), "")
        self.assertEqual(offsite_location({"location": ""}, KEELUNG), "")
        self.assertEqual(offsite_location({}, KEELUNG), "")

    def test_unknown_venue_address_is_never_flagged(self):
        self.assertEqual(offsite_location({"location": "某處（八德路一段1號）"}, []), "")


class OffsiteRenderTests(unittest.TestCase):
    def test_detail_page_shows_exhibition_location_not_venue_card(self):
        import app as A
        rows = [{
            "museum": "donnaart", "title_zh": "好事成群", "dates": "2026.12.30 – 2027.02.21",
            "location": "多納藝術（台北市中正區八德路一段1號 紅磚區西7-2）", "link": "https://example.test/x",
            "artists": ["A"], "added_at": "2026-12-20T00:00:00+08:00",
        }]
        with mock.patch("scraper.fetch_all_exhibitions", return_value=rows):
            html = A.app.test_client().get("/exhibition/donnaart/0?lang=zh").get_data(as_text=True)
        card = html[html.index('class="venue-card"'):html.index('class="actions"')]
        self.assertIn("八德路一段1號", card)
        self.assertNotIn("基隆路二段112號", card)
        self.assertNotIn("週一至週五", card)
        self.assertNotIn("/nearby/donnaart", html)


if __name__ == "__main__":
    unittest.main()
