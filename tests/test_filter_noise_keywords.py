import unittest

import scraper


class FilterNoiseKeywordsTest(unittest.TestCase):
    def test_volunteer_themed_exhibition_not_filtered(self):
        exhibitions = [
            {"museum": "moca", "title_zh": "成為志工的現場", "title_en": "Becoming a Volunteer: The Site"},
        ]
        result = scraper._filter_noise(exhibitions)
        self.assertEqual(len(result), 1)

    def test_volunteer_recruitment_notice_still_filtered(self):
        exhibitions = [
            {"museum": "x", "title_zh": "本館志工招募中", "title_en": ""},
            {"museum": "x", "title_zh": "招募志工公告", "title_en": ""},
        ]
        result = scraper._filter_noise(exhibitions)
        self.assertEqual(len(result), 0)

    def test_other_noise_keywords_unaffected(self):
        exhibitions = [
            {"museum": "x", "title_zh": "正常展覽", "title_en": ""},
            {"museum": "x", "title_zh": "本館休館公告", "title_en": ""},
            {"museum": "x", "title_zh": "停車場異動公告", "title_en": ""},
        ]
        result = scraper._filter_noise(exhibitions)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["title_zh"], "正常展覽")


if __name__ == "__main__":
    unittest.main()
