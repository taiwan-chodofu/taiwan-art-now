"""Regression coverage for Discover exhibition eligibility."""
import unittest
from unittest.mock import patch
import app as webapp


class DiscoverCoverageTest(unittest.TestCase):
    def test_related_events_do_not_exclude_exhibitions(self):
        base = {"museum": "test", "dates": "2026/11/01 - 2027/01/01",
                "description": "Exhibition description"}
        exhibitions = [
            dict(base, title_zh="普通展覽"),
            dict(base, title_zh="活動展覽", events=[{"type": "activity"}]),
            dict(base, title_zh="雙年展", type="artfestival", events=[{"type": "opening"}]),
            dict(base, title_zh="演出", type="performance"),
        ]
        master = {"museums": [{"id": "test", "name": {"zh": "Test"}, "region": "other"}],
                  "regions": {"other": {"zh": "Other"}}}
        with patch.object(webapp, "fetch_all_exhibitions", return_value=exhibitions), \
             patch.object(webapp, "_load_master", return_value=master), \
             patch.object(webapp, "render_template", return_value="ok") as render:
            response = webapp.app.test_client().get("/discover?lang=zh")
        self.assertEqual(response.status_code, 200)
        cards = render.call_args.kwargs["cards"]
        self.assertEqual({c["title"] for c in cards}, {"普通展覽", "活動展覽", "雙年展"})
        self.assertEqual({c["detail_url"] for c in cards},
                         {f"/exhibition/test/{i}?lang=zh" for i in range(3)})


if __name__ == "__main__":
    unittest.main()
