import unittest
from bs4 import BeautifulSoup
from scripts.exhibition_identity_bootstrap import bootstrap
from scripts.exhibition_identity import IdentityRegistry
from scripts.exhibition_identity_preview import preview_app
from scripts.exhibition_public_url import public_path

class ArtistPreviewTest(unittest.TestCase):
    def test_exact_credit(self):
        rows=[dict(museum="m",title_zh=t,artists=a,link="https://example.com") for t,a in [("甲展",["王甲"]),("乙展",["王甲","王乙"]),("丙展",["王乙"])]]
        records,rejected=bootstrap(rows)
        self.assertFalse(rejected)
        app=preview_app(lambda:IdentityRegistry(records),lambda:{"museums":[]},lambda r,*a,**k:r["exhibition_id"])
        client=app.test_client()
        for lang in ("zh","ja","en"):
            response=client.get("/artist-credit",query_string={"name":"王甲","lang":lang})
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.headers["X-Robots-Tag"],"noindex")
            soup=BeautifulSoup(response.data,"html.parser")
            links={a["href"] for a in soup.select("article a")}
            self.assertEqual(links,{public_path(r,lang) for r in records[:2]})
            for r in records[:2]:
                self.assertEqual(client.get(public_path(r,lang)).get_data(as_text=True),r["exhibition_id"])
        self.assertEqual(client.get("/artist-credit",query_string={"name":"王"}).status_code,404)
