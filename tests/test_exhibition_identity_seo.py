import unittest
from scripts.exhibition_identity_seo import seo_context

class IdentitySEOTest(unittest.TestCase):
    def test_reciprocal(self):
        record={"exhibition_id":"c13b2097-03c7-4d8d-9e47-73df7cf8a129","slugs":{"zh":"台南雙年展","ja":"台南ビエンナーレ","en":"tainan-biennial"}}
        contexts=[seo_context(record,lang) for lang in ("zh","ja","en")]
        for lang,ctx in zip(("zh","ja","en"),contexts):
            self.assertEqual(ctx["canonical"],ctx["language_urls"][lang])
            self.assertEqual(ctx["canonical"],ctx["og_url"])
            self.assertEqual(ctx["canonical"],ctx["event_url"])
            self.assertEqual(ctx["alternates"],contexts[0]["alternates"])
        self.assertEqual(len({x["canonical"] for x in contexts}),3)
        self.assertEqual(contexts[0]["alternates"]["x-default"],contexts[0]["canonical"])
    def test_missing_translation_fails(self):
        with self.assertRaises(ValueError):
            seo_context({"exhibition_id":"c13b2097-03c7-4d8d-9e47-73df7cf8a129","slugs":{"zh":"展覽"}},"zh")
