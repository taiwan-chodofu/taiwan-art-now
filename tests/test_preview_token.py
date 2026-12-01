"""Regression coverage for the preview-token fail-closed fix (#83/#85):
the gate used to fall back to a hardcoded token when PREVIEW_TOKEN was
unset, which is now permanently exposed in git history on a public repo.
The fix removes the fallback and 404s whenever PREVIEW_TOKEN is unset,
even if the caller happens to send the old exposed value. Verified here
with the Flask test client, as requested in the PR body's own
Verification section."""
import unittest
from unittest.mock import patch
import app as app_module
from app import app

EXPOSED_FALLBACK = "CdrvzWrhnMJiYhoa0wVDPw"
GATED_PATHS = ("/feature/tainan-sweetness-v2", "/feature/tainan-art-map")


class PreviewTokenTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_unset_token_denies_even_the_old_exposed_fallback_value(self):
        with patch.object(app_module, "PREVIEW_TOKEN", ""):
            for path in GATED_PATHS:
                with self.subTest(path=path):
                    self.assertEqual(self.client.get(path).status_code, 404)
                    self.assertEqual(
                        self.client.get(path, query_string={"preview": EXPOSED_FALLBACK}).status_code, 404
                    )
                    self.assertEqual(self.client.get(path, query_string={"preview": ""}).status_code, 404)

    def test_configured_token_accepts_only_the_correct_value(self):
        with patch.object(app_module, "PREVIEW_TOKEN", "real-secret-for-test"):
            for path in GATED_PATHS:
                with self.subTest(path=path):
                    self.assertEqual(self.client.get(path).status_code, 404)
                    self.assertEqual(
                        self.client.get(path, query_string={"preview": "wrong-guess"}).status_code, 404
                    )
                    self.assertEqual(
                        self.client.get(path, query_string={"preview": EXPOSED_FALLBACK}).status_code, 404
                    )
                    self.assertEqual(
                        self.client.get(path, query_string={"preview": "real-secret-for-test"}).status_code, 200
                    )


if __name__ == "__main__":
    unittest.main()
