import unittest
from unittest.mock import patch
import app as webapp

class VenueIndexTest(unittest.TestCase):
    def test_all_registered_venues(self):
        master = webapp._load_master()
        self.assertTrue(master["museums"])
        client = webapp.app.test_client()
        with patch("scraper.fetch_all_exhibitions", return_value=[]):
            for venue in master["museums"]:
                for lang in ("zh", "ja", "en"):
                    with self.subTest(venue=venue["id"], lang=lang):
                        response = client.get(f"/venue/{venue['id']}?lang={lang}")
                        self.assertEqual(response.status_code, 200)
                        self.assertIn(b'name="robots" content="noindex"', response.data)
                        self.assertIn(f'<html lang="{lang}">'.encode(), response.data)
            self.assertEqual(client.get("/venue/not-a-real-venue").status_code, 404)

    def test_search_navigation(self):
        master = {"museums":[{"id":"a","name":{"zh":"測試空間","ja":"Test Space","en":"Test Space"}}]}
        client = webapp.app.test_client()
        with patch.object(webapp, "_load_master", return_value=master), patch("scraper.fetch_all_exhibitions", return_value=[]), patch("scraper.get_artist_index", return_value={}):
            for lang in ("zh", "ja", "en"):
                response = client.get(f"/search?q=Test&lang={lang}")
                self.assertEqual(response.status_code, 200)
                self.assertIn(f'href="/venue/a?lang={lang}"', response.get_data(as_text=True))
                self.assertEqual(client.get(f"/venue/a?lang={lang}").status_code, 200)

    def test_detail_navigation(self):
        with webapp.app.test_request_context():
            template = webapp.app.jinja_env.get_template("exhibition_detail_page.html")
            for lang in ("zh", "ja", "en"):
                html = template.render(current_lang=lang, museum_id="a", idx=0,
                    museum={"name":"Test Space","url":"https://example.org","address":"Address"},
                    exhibition={"title":"Example","title_zh":"展覽","stable_key":"a-example","dates":"","description":"Artwork","artists":[],"days_left":None,"days_until_start":None,"notices":[],"activities":[],"status":"current","link":""},
                    structured_data={}, other_exhibitions=[], has_coordinates=False)
                self.assertIn(f'href="/venue/a?lang={lang}"', html)
                self.assertIn('href="https://example.org"', html)
                self.assertIn('https://www.google.com/maps/search/', html)

    def test_listing_and_unknown(self):
        master = {"museums":[{"id":"a","name":{"zh":"測試","ja":"試験","en":"Test"},"url":"javascript:alert(1)"}]}
        data = [{"museum":"b","title_zh":"Other"}, {"museum":"a","title_zh":"Same","dates":"2026.11.01"}, {"museum":"a","title_zh":"Same","dates":"2026.12.01"}]
        client = webapp.app.test_client()
        with patch.object(webapp, "_load_master", return_value=master), patch("scraper.fetch_all_exhibitions", return_value=data):
            response = client.get("/venue/a?lang=invalid")
            html = response.get_data(as_text=True)
            self.assertEqual(response.status_code, 200)
            self.assertIn('<html lang="zh">', html)
            self.assertIn('/exhibition/a/0?lang=zh', html)
            self.assertIn('/exhibition/a/1?lang=zh', html)
            self.assertNotIn('/exhibition/b/', html)
            self.assertNotIn('javascript:alert', html)
            self.assertNotIn('/nearby/a', html)
        with patch.object(webapp, "_load_master", return_value=master), patch("scraper.fetch_all_exhibitions", return_value=[]):
            self.assertIn("不代表沒有展覽", client.get("/venue/a").get_data(as_text=True))

if __name__ == "__main__":
    unittest.main()
