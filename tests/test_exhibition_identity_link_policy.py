import unittest
from scripts.exhibition_link_policy import exhibition_link

class LinkPolicyTest(unittest.TestCase):
    def test_modes(self):
        record=dict(museum="m",exhibition_id="c13b2097-03c7-4d8d-9e47-73df7cf8a129",slugs={"zh":"展覽","ja":"展示","en":"exhibition"})
        for lang in ("zh","ja","en"):
            self.assertEqual(exhibition_link(record,lang,legacy_index=3),f"/exhibition/m/3?lang={lang}")
            self.assertEqual(exhibition_link(record,lang,stable=True,legacy_index=3),exhibition_link(record,lang,stable=True,legacy_index=99))
            self.assertIsNone(exhibition_link({"museum":"m"},lang,stable=True,legacy_index=3))
        with self.assertRaises(ValueError):
            exhibition_link(record,"en",legacy_index=-1)
        with self.assertRaises(ValueError):
            exhibition_link(record,"invalid",stable=True)
