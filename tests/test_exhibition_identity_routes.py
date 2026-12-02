import unittest
from flask import Flask
from scripts.exhibition_identity import IdentityRegistry
from scripts.exhibition_identity_routes import identity_blueprint

A="c13b2097-03c7-4d8d-9e47-73df7cf8a129"
B="4a356cd0-cf7d-4cc3-87d0-23e6f9a3bd6e"

class RoutesTest(unittest.TestCase):
    def client(self, provider):
        app=Flask(__name__)
        app.register_blueprint(identity_blueprint(provider, lambda record,lang: {"record":record,"lang":lang}))
        return app.test_client()
    def test_reorder_and_languages(self):
        rows=[dict(exhibition_id=A,title="X"),dict(exhibition_id=B,title="Y")]
        for records in (rows,rows[::-1]):
            c=self.client(lambda:IdentityRegistry(records))
            for lang in ("zh","ja","en","invalid"):
                r=c.get(f"/exhibition/id/{A}?lang={lang}")
                self.assertEqual(r.status_code,200)
                self.assertEqual(r.json["record"]["title"],"X")
                self.assertEqual(r.json["lang"],lang if lang!="invalid" else "zh")
    def test_unknown(self):
        c=self.client(lambda:IdentityRegistry([dict(exhibition_id=A)]))
        for key in (B,"0","dryrun-x"):
            self.assertEqual(c.get("/exhibition/id/"+key).status_code,404)
    def test_unavailable(self):
        def broken():
            raise ValueError("corrupt registry")
        self.assertEqual(self.client(broken).get("/exhibition/id/"+A).status_code,503)
