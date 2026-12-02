import unittest
from bs4 import BeautifulSoup
from scripts.exhibition_identity import IdentityRegistry
from scripts.exhibition_identity_preview import preview_app
from scripts.exhibition_public_url import public_path

class VenuePreviewTest(unittest.TestCase):
    def test_navigation(self):
        a=dict(exhibition_id="c13b2097-03c7-4d8d-9e47-73df7cf8a129",museum="m",title_zh="同名",slugs={"zh":"展覽","ja":"展示","en":"exhibition"})
        b=dict(a,exhibition_id="4a356cd0-cf7d-4cc3-87d0-23e6f9a3bd6e")
        c=dict(a,exhibition_id="4a356cd0-cf7d-4cc3-87d0-23e6f9a3bd6f",slugs={},title_zh="Unresolved")
        master={"museums":[{"id":"m","name":{"zh":"Museum"}},{"id":"empty","name":{"zh":"Empty"}}]}
        def render(record,*args,**kwargs):
            return record["exhibition_id"]
        for rows in ([a,b,c],[c,b,a]):
            app=preview_app(lambda:IdentityRegistry(rows),lambda:master,render)
            client=app.test_client()
            for lang in ("zh","ja","en"):
                response=client.get("/venue/m?lang="+lang)
                self.assertEqual(response.status_code,200)
                self.assertEqual(response.headers["X-Robots-Tag"],"noindex")
                soup=BeautifulSoup(response.data,"html.parser")
                links=[x["href"] for x in soup.select("article a")]
                self.assertEqual(set(links),{public_path(a,lang),public_path(b,lang)})
                self.assertIn("Unresolved",soup.get_text())
                for record in (a,b):
                    self.assertEqual(client.get(public_path(record,lang)).get_data(as_text=True),record["exhibition_id"])
            self.assertEqual(client.get("/venue/missing").status_code,404)
            self.assertEqual(client.get("/venue/empty").status_code,200)
    def test_unavailable(self):
        def unavailable():
            raise OSError("registry unavailable")
        app=preview_app(unavailable,lambda:{"museums":[{"id":"m","name":{"zh":"M"}}]},lambda *a: "")
        self.assertEqual(app.test_client().get("/venue/m").status_code,503)
