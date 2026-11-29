import unittest
from urllib.parse import unquote
from scripts.exhibition_public_url import public_path

A="c13b2097-03c7-4d8d-9e47-73df7cf8a129"

class PublicURLTest(unittest.TestCase):
    def test_localized(self):
        record=dict(exhibition_id=A,slugs={"zh":"台南雙年展","ja":"台南ビエンナーレ","en":"tainan-biennial"})
        for lang,slug in record["slugs"].items():
            self.assertEqual(unquote(public_path(record,lang)),f"/exhibition/id/{A}/{slug}?lang={lang}")
        self.assertEqual(public_path(record,"zh"),public_path(dict(record,title_zh="New"),"zh"))
    def test_invalid(self):
        for slug in ("", "../x", "a/b", "a?b", "a#b", "a%2Fb", "a b", "---"):
            with self.assertRaises(ValueError):
                public_path(dict(exhibition_id=A,slugs={"zh":slug}),"zh")
        with self.assertRaises(ValueError):
            public_path(dict(exhibition_id=A,slugs={}),"en")
