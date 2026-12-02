import unittest
from flask import Flask
from scripts.exhibition_identity import IdentityRegistry
from scripts.exhibition_public_routes import public_blueprint
from scripts.exhibition_public_url import public_path

A="c13b2097-03c7-4d8d-9e47-73df7cf8a129"
R=dict(exhibition_id=A,slugs={"zh":"台南雙年展","ja":"台南ビエンナーレ","en":"tainan-biennial"})

class PublicRouteTest(unittest.TestCase):
    def client(self, records):
        app=Flask(__name__)
        app.register_blueprint(public_blueprint(lambda:IdentityRegistry(records),lambda record,lang,seo:{"id":record["exhibition_id"],"lang":lang,"canonical":seo["canonical"]}))
        return app.test_client()
    def test_canonical(self):
        c=self.client([R])
        for lang in ("zh","ja","en"):
            path=public_path(R,lang)
            r=c.get(path)
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.json["id"],A)
            self.assertEqual(r.json["lang"],lang)
            self.assertEqual(r.headers["X-Robots-Tag"],"noindex")
            self.assertEqual(c.get("/exhibition/id/"+A+"/wrong?lang="+lang).headers["Location"],path)
    def test_missing_and_invalid(self):
        c=self.client([R])
        self.assertEqual(c.get("/exhibition/id/"+A).status_code,302)
        self.assertEqual(c.get("/exhibition/id/unknown/x").status_code,404)
        self.assertEqual(self.client([dict(R,slugs={})]).get("/exhibition/id/"+A).status_code,503)
        self.assertEqual(self.client([R,R]).get("/exhibition/id/"+A).status_code,503)
