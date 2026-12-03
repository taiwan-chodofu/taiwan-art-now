"""Renders the actual exhibition_detail_page.html template (same technique
as test_exhibition_seo.py's test_full_template) to prove a latent defect is
closed: the isolated-sync script block (TanDraftStagingPage.start() plus the
legacy-migration bootstrap, which runs unconditionally on page load and can
submit a real write) must never render on a page that also carries
identity_seo -- the identity preview is supposed to be read-only, and the
action buttons are already disabled there (isolated_sync or identity_seo),
but before this fix the sync/migration scripts themselves had no matching
identity_seo guard.

TAN_ISOLATED_DETAIL_SYNC is never set anywhere in app.py or Render config
today (only in tests/fixtures/serve_disposable_sync.py), so isolated_sync is
always false in production right now and this conflict cannot currently fire
there -- but the day someone flips that flag on for real, every identity
preview page would otherwise start the real authenticated sync and
legacy-migration write path. This test exists so that flip stays safe.
"""
import sys
import unittest
from pathlib import Path
from jinja2 import Environment, FileSystemLoader

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.exhibition_identity_seo import seo_context  # noqa: E402

TEMPLATES = ROOT / "templates"
IDENTITY_RECORD = {
    "exhibition_id": "c13b2097-03c7-4d8d-9e47-73df7cf8a129",
    "slugs": {"zh": "台南雙年展", "ja": "台南ビエンナーレ", "en": "tainan-biennial"},
}
SYNC_MARKER = "TanDraftStagingPage.create"
MIGRATION_MARKER = "legacyMigrationReview"


def base_exhibition():
    return dict(
        title="Example", title_zh="展覽", stable_key="fixture__Example",
        dates="2026.10.31 – 2027.03.01", description="Artwork", artists=["Artist"],
        days_left=None, days_until_start=None, notices=[], activities=[],
        status="current", link="",
    )


class DetailIdentitySyncConflictTest(unittest.TestCase):
    def setUp(self):
        self.env = Environment(loader=FileSystemLoader(str(TEMPLATES)), autoescape=True)
        self.env.globals["config"] = {}
        self.env.globals["url_for"] = lambda *a, **k: "https://x/artist"
        self.template = self.env.get_template("exhibition_detail_page.html")

    def render(self, *, isolated_sync, identity_seo):
        return self.template.render(
            exhibition=base_exhibition(), museum={"name": "Museum"},
            current_lang="en", museum_id="fixture", idx=0,
            structured_data={}, other_exhibitions=[], has_coordinates=False,
            config={"TAN_ISOLATED_DETAIL_SYNC": isolated_sync},
            identity_seo=identity_seo,
        )

    def test_identity_preview_never_renders_the_sync_or_migration_scripts(self):
        html = self.render(isolated_sync=True, identity_seo=seo_context(IDENTITY_RECORD, "en"))
        self.assertNotIn(SYNC_MARKER, html)
        self.assertNotIn(MIGRATION_MARKER, html)

    def test_isolated_sync_alone_still_renders_the_real_feature(self):
        """Not a regression: identity_seo=False is the normal isolated-sync
        screen, and it must keep working exactly as before this fix."""
        html = self.render(isolated_sync=True, identity_seo=None)
        self.assertIn(SYNC_MARKER, html)
        self.assertIn(MIGRATION_MARKER, html)

    def test_identity_preview_without_isolated_sync_unaffected(self):
        """Today's actual production shape (TAN_ISOLATED_DETAIL_SYNC unset
        everywhere): already safe before this fix, must stay safe after."""
        html = self.render(isolated_sync=False, identity_seo=seo_context(IDENTITY_RECORD, "en"))
        self.assertNotIn(SYNC_MARKER, html)
        self.assertNotIn(MIGRATION_MARKER, html)

    def test_neither_flag_renders_legacy_localstorage_controls(self):
        html = self.render(isolated_sync=False, identity_seo=None)
        self.assertNotIn(SYNC_MARKER, html)
        self.assertIn("function toggleVisited()", html)


if __name__ == "__main__":
    unittest.main()
