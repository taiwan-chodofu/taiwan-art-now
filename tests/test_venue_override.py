import os
import re
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from scripts.venue_override import venue_override, override_text  # noqa: E402

REGIONS = {"taipei": {}, "miaoli": {}, "new_taipei": {}}


class VenueOverrideUnit(unittest.TestCase):
    def test_absent_means_none(self):
        self.assertIsNone(venue_override({}, REGIONS))
        self.assertIsNone(venue_override({"venue_override": {}}, REGIONS))
        self.assertIsNone(venue_override({"venue_override": "x"}, REGIONS))

    def test_unknown_region_dropped_not_trusted(self):
        ov = venue_override({"venue_override": {"name": {"zh": "A"}, "region": "mars"}}, REGIONS)
        self.assertIsNone(ov["region"])

    def test_coords_need_both_and_taiwan_bounds(self):
        f = lambda **k: venue_override({"venue_override": dict({"name": {"zh": "A"}}, **k)}, REGIONS)
        self.assertEqual((f(lat=25.0, lng=121.5)["lat"], f(lat=25.0, lng=121.5)["lng"]), (25.0, 121.5))
        self.assertIsNone(f(lat=25.0)["lat"])
        self.assertIsNone(f(lat=51.5, lng=0.0)["lat"])
        self.assertIsNone(f(lat=True, lng=True)["lat"])

    def test_nothing_usable_is_none_and_never_raises(self):
        self.assertIsNone(venue_override({"venue_override": {"lat": 25.0, "lng": 121.5}}, REGIONS))
        self.assertIsNone(venue_override(None, REGIONS))

    def test_text_language_fallback(self):
        ov = venue_override({"venue_override": {"name": {"zh": "名"}, "address": {"zh": "址", "en": "Addr"}}}, REGIONS)
        self.assertEqual(override_text(ov, "en"), "名（Addr）")
        self.assertEqual(override_text(ov, "ja"), "名（址）")


def _museum(mid, region, lat, lng, addr):
    return {"id": mid, "region": region, "category": "commercial",
            "name": {"zh": mid + "館", "en": mid + " Gallery", "ja": mid + "ギャラリー"},
            "address": {"zh": addr, "en": "No. 1 Test Rd.", "ja": addr},
            "hours": {"zh": "週二至週日 10:00–18:00", "en": "Tue-Sun 10:00-18:00", "ja": "火〜日 10:00–18:00"},
            "url": "https://example.test/" + mid, "lat": lat, "lng": lng, "closed_days": []}


OV = {"name": {"zh": "苗栗外館", "en": "Miaoli Annex", "ja": "苗栗別館"},
      "address": {"zh": "苗栗縣三義鄉測試路9號", "en": "No. 9 Test Rd., Sanyi", "ja": "苗栗縣三義鄉測試路9號"},
      "region": "miaoli", "lat": 24.4, "lng": 120.76}
MASTER = {"regions": {"taipei": {"zh": "台北", "en": "Taipei", "ja": "台北"},
                      "miaoli": {"zh": "苗栗", "en": "Miaoli", "ja": "苗栗"}},
          "categories": {"commercial": {"zh": "商業", "en": "Commercial", "ja": "商業"}},
          "museums": [_museum("home", "taipei", 25.02, 121.55, "台北市大安區基隆路二段112號"),
                      _museum("near", "taipei", 25.021, 121.551, "台北市大安區復興南路一段1號")]}


def _row(museum, title, **extra):
    r = {"museum": museum, "title_zh": title, "dates": "2026.12.01 – 2027.12.31",
         "link": "https://example.test/" + title, "artists": ["A"], "added_at": "2026-12-01T00:00:00+08:00",
         "description": "概要", "description_en": "desc", "description_ja": "概要"}
    r.update(extra)
    return r


ROWS = [_row("home", "場內展"), _row("home", "覆寫展", location="苗栗縣三義鄉測試路9號", venue_override=OV)]


def _unescape(t):
    return re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), t)


class VenueOverrideRender(unittest.TestCase):
    def setUp(self):
        import app as A
        self.A = A
        for p in (mock.patch("scraper.fetch_all_exhibitions", return_value=ROWS),
                  mock.patch.object(A, "fetch_all_exhibitions", return_value=ROWS),
                  mock.patch.object(A, "_load_master", return_value=MASTER)):
            p.start(); self.addCleanup(p.stop)
        self.c = A.app.test_client()

    def test_detail_shows_override_text_not_home_address(self):
        html = self.c.get("/exhibition/home/1?lang=zh").get_data(as_text=True)
        self.assertIn("苗栗外館", html)
        self.assertIn("苗栗縣三義鄉測試路9號", html)
        self.assertNotIn("基隆路二段112號", html)
        self.assertNotIn("週二至週日 10:00–18:00", html)

    def test_discover_uses_override_region_and_name(self):
        html = _unescape(self.c.get("/discover?lang=zh").get_data(as_text=True))
        i = html.index("覆寫展")
        near = html[max(0, i - 600):i + 900]
        self.assertIn("苗栗", near)
        self.assertIn("苗栗外館", near)
        j = html.index("場內展")
        self.assertIn("台北", html[max(0, j - 600):j + 900])

    def test_home_row_label_and_client_nearby_excludes_override_row(self):
        html = self.c.get("/?lang=zh").get_data(as_text=True)
        self.assertIn("📍 苗栗外館（苗栗縣三義鄉測試路9號）", html)
        js = re.search(r'"home": \{.*?exhibitions: \[(.*?)\] \}', html, re.S)
        self.assertIsNotNone(js)
        self.assertIn("場內展", _unescape(js.group(1)))
        self.assertNotIn("覆寫展", _unescape(js.group(1)))

    def test_venue_page_shows_label(self):
        html = self.c.get("/venue/home?lang=zh").get_data(as_text=True)
        self.assertIn("📍 苗栗外館", html)

    def test_detail_title_og_and_card_name_use_override(self):
        for lang in ("zh", "en", "ja"):
            with self.subTest(lang=lang):
                html = self.c.get(f"/exhibition/home/1?lang={lang}").get_data(as_text=True)
                name = {"zh": "苗栗外館", "en": "Miaoli Annex", "ja": "苗栗別館"}[lang]
                title = re.search(r"<title>(.*?)</title>", html).group(1)
                self.assertIn(name, title)
                self.assertNotIn("home", title.lower().replace("taiwan art now", ""))
                og = re.search(r'og:title" content="(.*?)"', html).group(1)
                self.assertIn(name, og)
                tw = re.search(r'twitter:description" content="(.*?)"', html).group(1)
                self.assertIn(name, tw)
                self.assertNotIn('class="venue-name"><a href="/venue/home', html)

    def test_onsite_row_keeps_home_name_and_venue_link(self):
        html = self.c.get("/exhibition/home/0?lang=zh").get_data(as_text=True)
        self.assertIn("home館", re.search(r"<title>(.*?)</title>", html).group(1))
        self.assertIn('class="venue-name"><a href="/venue/home', html)

    def test_rows_without_override_unchanged(self):
        html = self.c.get("/exhibition/home/0?lang=zh").get_data(as_text=True)
        self.assertIn("基隆路二段112號", html)
        self.assertNotIn("苗栗外館", html)


if __name__ == "__main__":
    unittest.main()
