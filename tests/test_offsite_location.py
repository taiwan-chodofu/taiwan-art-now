"""Off-site exhibitions (location differs from the venue's address) must not be
presented with the venue's address, hours, map link or nearby distance.

Run (Linux/macOS):  python -m unittest tests.test_offsite_location -v
"""
import json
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

    def test_same_number_different_street_is_offsite(self):
        ex = {"location": "某館（台北市中正區八德路二段112號）"}
        self.assertEqual(offsite_location(ex, KEELUNG), ex["location"])

    def test_same_number_same_road_name_in_other_city_is_not_distinguished(self):
        # Known limitation: road name + number only; the city is not compared.
        ex = {"location": "某館（高雄市前金區基隆路二段112號）"}
        self.assertEqual(offsite_location(ex, KEELUNG), "")

    def test_taiwan_character_variant_is_normalised(self):
        ex = {"location": "臺南市美術館（臺南市中西區南門路37號）"}
        self.assertEqual(offsite_location(ex, ["台南市中西區南門路37號"]), "")

    def test_full_width_digits_and_spacing_are_normalised(self):
        self.assertEqual(offsite_location({"location": "台北市大安區基隆路二段１１２號"}, KEELUNG), "")
        self.assertEqual(offsite_location({"location": "台北市大安區基隆路二段 112 號"}, KEELUNG), "")

    def test_no_zhi_suffix_forms(self):
        self.assertEqual(offsite_location({"location": "台北市大安區基隆路二段112之3號"}, KEELUNG), "")
        self.assertEqual(offsite_location({"location": "台北市大安區基隆路二段112號之3"}, KEELUNG), "")

    def test_village_level_venue_address_is_compared_by_village(self):
        venue = ["臺南市官田區大崎里66號"]
        self.assertEqual(offsite_location({"location": "官田遊客中心（臺南市官田區蔗廍里官田路36號）"}, venue),
                         "官田遊客中心（臺南市官田區蔗廍里官田路36號）")
        self.assertEqual(offsite_location({"location": "本校（臺南市官田區大崎里66號）"}, venue), "")

    def test_room_label_without_street_is_compared_literally(self):
        # Documented limitation: "邊境9號" is read as a road+number pair.
        ex = {"location": "台北寶藏巖國際藝術村 邊境9號"}
        self.assertEqual(offsite_location(ex, ["臺北市中正區北平東路7號"]), ex["location"])

    def test_nothing_conclusive_is_never_flagged(self):
        self.assertEqual(offsite_location({"location": "二樓展間"}, KEELUNG), "")
        self.assertEqual(offsite_location({"location": "Keelung Rd. No. 112"}, KEELUNG), "")
        self.assertEqual(offsite_location({"location": "某處（八德路一段1號）"}, ["No. 1, Bade Rd."]), "")
        self.assertEqual(offsite_location({"location": "某處（八德路一段1號）"}, []), "")

    def test_malformed_input_never_raises(self):
        for ex in (None, [], "x", {}, {"location": None}, {"location": 5}, {"location": ["八德路1號"]}):
            self.assertEqual(offsite_location(ex, KEELUNG), "")
        self.assertEqual(offsite_location({"location": "八德路一段1號"}, None), "")
        self.assertEqual(offsite_location({"location": "八德路一段1號"}, [None, 5, ""]), "")


def _museum(mid, lat, lng, zh_addr):
    return {"id": mid, "region": "taipei", "category": "commercial",
            "name": {"zh": mid + "館", "en": mid + " Gallery", "ja": mid + "ギャラリー"},
            "address": {"zh": zh_addr, "en": "No. 1, Sec. 1, Test Rd.", "ja": zh_addr},
            "hours": {"zh": "週二至週日 10:00–18:00", "en": "Tue-Sun 10:00-18:00", "ja": "火〜日 10:00–18:00"},
            "url": "https://example.test/" + mid, "lat": lat, "lng": lng, "closed_days": []}


def _row(museum, title, location, **extra):
    r = {"museum": museum, "title_zh": title, "dates": "2026.12.01 – 2027.12.31", "location": location,
         "link": "https://example.test/" + title, "artists": ["A"], "added_at": "2026-12-01T00:00:00+08:00"}
    r.update(extra)
    return r


MASTER = {"regions": [], "categories": {}, "museums": [
    _museum("home", 25.0200, 121.5500, "台北市大安區基隆路二段112號"),
    _museum("near", 25.0210, 121.5510, "台北市大安區復興南路一段1號"),
]}
ROWS = [
    _row("home", "場內展", "本館（台北市大安區基隆路二段112號）"),
    _row("home", "場外展", "華山1914（台北市中正區八德路一段1號 紅磚區西7-2）"),
    _row("near", "附近外部展", "他處（台北市中正區八德路一段1號）"),
    _row("near", "附近場內展", "本館（台北市大安區復興南路一段1號）"),
]


class OffsiteRenderTests(unittest.TestCase):
    def setUp(self):
        import app as A
        self.A = A
        p1 = mock.patch("scraper.fetch_all_exhibitions", return_value=ROWS)
        p2 = mock.patch.object(A, "_load_master", return_value=MASTER)
        p1.start(); p2.start()
        self.addCleanup(p1.stop); self.addCleanup(p2.stop)
        self.client = A.app.test_client()

    def _card(self, html):
        return html[html.index('class="venue-card"'):html.index('class="actions"')]

    def test_offsite_detail_shows_exhibition_location_not_venue_card(self):
        html = self.client.get("/exhibition/home/1?lang=zh").get_data(as_text=True)
        card = self._card(html)
        self.assertIn("八德路一段1號", card)
        self.assertNotIn("基隆路二段112號", card)
        self.assertNotIn("週二至週日", card)
        self.assertNotIn("/nearby/home", html)

    def test_onsite_sibling_keeps_venue_card(self):
        html = self.client.get("/exhibition/home/0?lang=zh").get_data(as_text=True)
        card = self._card(html)
        self.assertIn("基隆路二段112號", card)
        self.assertIn("週二至週日", card)
        self.assertIn("/nearby/home", html)

    def test_maps_query_is_location_only_and_escaped(self):
        html = self.client.get("/exhibition/home/1?lang=zh").get_data(as_text=True)
        self.assertIn("query=%E8%8F%AF%E5%B1%B11914", html)
        self.assertNotIn("query=home%E9%A4%A8", html)

    def test_json_ld_uses_offsite_text_and_no_venue_address_or_geo(self):
        html = self.client.get("/exhibition/home/1?lang=zh").get_data(as_text=True)
        ld = json.loads(html.split('application/ld+json">', 1)[1].split("</script>", 1)[0])
        place = ld["location"]
        self.assertIn("八德路一段1號", place["address"])
        self.assertIn("八德路一段1號", place["name"])
        self.assertNotIn("geo", place)
        self.assertNotIn("基隆路二段112號", json.dumps(ld, ensure_ascii=False))

    def test_language_fallback_keeps_the_same_location_text(self):
        for lang in ("en", "ja"):
            html = self.client.get(f"/exhibition/home/1?lang={lang}").get_data(as_text=True)
            card = self._card(html)
            self.assertIn("八德路一段1號", card, lang)
            self.assertNotIn("Tue-Sun", card, lang)
            self.assertNotIn("火〜日", card, lang)

    def test_nearby_drops_offsite_rows_but_keeps_original_indices(self):
        html = self.client.get("/nearby/home?lang=zh").get_data(as_text=True)
        self.assertIn("附近場內展", html)
        self.assertNotIn("附近外部展", html)
        # "附近場內展" is index 1 in the full list for venue "near"; the off-site
        # sibling at index 0 is hidden but must not shift the link.
        self.assertIn("/exhibition/near/1", html)
        self.assertNotIn("/exhibition/near/0", html)


if __name__ == "__main__":
    unittest.main()
