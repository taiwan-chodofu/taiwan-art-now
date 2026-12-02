import unittest
from pathlib import Path
import json
from unittest.mock import patch
import app as main
from scripts.exhibition_identity import IdentityRegistry
from scripts.exhibition_identity_preview import preview_app
from scripts.exhibition_public_url import public_path

class FullPreviewTest(unittest.TestCase):
    def test_full_page(self):
        rows=json.loads(Path("manual_exhibitions.json").read_text(encoding="utf-8"))["exhibitions"]
        self.assertTrue(rows)
        self.assertIsInstance(rows[0],dict)
        record=dict(next(r for r in rows if r.get('artists')),exhibition_id="c13b2097-03c7-4d8d-9e47-73df7cf8a129",slugs={"zh":"展覽","ja":"展示","en":"exhibition"})
        app=preview_app(lambda:IdentityRegistry([record]),main._load_master,main._render_exhibition_detail, main._render_exhibition_og)
        app.testing=True
        from PIL import Image
        from io import BytesIO
        image_path="/og-image/exhibition/id/"+record["exhibition_id"]
        image=app.test_client().get(image_path)
        self.assertEqual(image.status_code,200)
        self.assertEqual(image.mimetype,"image/png")
        self.assertEqual(Image.open(BytesIO(image.data)).size,(1200,630))
        self.assertEqual(app.test_client().get(image_path).data,image.data)
        self.assertEqual(app.test_client().get("/og-image/exhibition/id/unknown").status_code,404)
        with patch.object(main,"_is_closed_today",return_value=False):
            for lang in ("zh","ja","en"):
                r=app.test_client().get(public_path(record,lang))
                self.assertEqual(r.status_code,200)
                html=r.get_data(as_text=True)
                self.assertIn('rel="canonical"',html)
                self.assertIn('property="og:image" content="https://taiwan-art-now.onrender.com'+image_path+'"',html)
                self.assertIn('hreflang="zh-Hant"',html)
                self.assertNotIn('/og-image/exhibition/'+record["museum"]+'/None',html)
                self.assertIn('id="visitedBtn"',html)
                self.assertIn('id="favBtn"',html)
                self.assertEqual(r.headers["X-Robots-Tag"],"noindex")
                from bs4 import BeautifulSoup
                soup=BeautifulSoup(r.data,"html.parser")
                artist_links=soup.select(".artists-list a")
                self.assertTrue(artist_links, record["museum"])
                self.assertEqual(len(artist_links),len(record["artists"]))
                for link in artist_links:
                    credit=app.test_client().get(link["href"])
                    self.assertEqual(credit.status_code,200)
                    credit_soup=BeautifulSoup(credit.data,"html.parser")
                    self.assertIn(public_path(record,lang),[a["href"] for a in credit_soup.select("article a")])
                venue=app.test_client().get("/venue/"+record["museum"]+"?lang="+lang)
                self.assertEqual(venue.status_code,200)
                self.assertIn(public_path(record,lang),[a["href"] for a in BeautifulSoup(venue.data,"html.parser").select("article a")])
