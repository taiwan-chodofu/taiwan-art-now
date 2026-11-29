import unittest
from scripts.exhibition_identity import IdentityRegistry
from scripts.exhibition_identity_preview import preview_app
from scripts.exhibition_public_url import public_path

class PreviewTest(unittest.TestCase):
    def test_exact_handoff(self):
        a=dict(exhibition_id="c13b2097-03c7-4d8d-9e47-73df7cf8a129",museum="m",title_zh="X",slugs={"zh":"展覽","ja":"展示","en":"exhibition"})
        b=dict(a,exhibition_id="4a356cd0-cf7d-4cc3-87d0-23e6f9a3bd6e")
        master={"museums":[]}
        calls=[]
        def render(*args,**kwargs):
            calls.append((args,kwargs))
            return "preview"
        for rows in ([a,b],[b,a]):
            app=preview_app(lambda:IdentityRegistry(rows),lambda:master,render)
            r=app.test_client().get(public_path(a,"ja"))
            self.assertEqual(r.status_code,200)
            args,kwargs=calls[-1]
            self.assertEqual(args,(a,"m",None,rows,master,"ja"))
            self.assertEqual(kwargs["identity_seo"]["canonical"],"https://taiwan-art-now.onrender.com"+public_path(a,"ja"))
