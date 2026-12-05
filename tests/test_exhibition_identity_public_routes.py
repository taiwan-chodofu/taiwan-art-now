import unittest
from flask import Flask
from scripts.exhibition_identity import IdentityRegistry
from scripts.exhibition_public_routes import public_blueprint
from scripts.exhibition_public_url import public_path

A="c13b2097-03c7-4d8d-9e47-73df7cf8a129"
R=dict(exhibition_id=A,slugs={"zh":"台南雙年展","ja":"台南ビエンナーレ","en":"tainan-biennial"})

# A record with real content fields and identity_lifecycle=archived, plus a
# render_detail double that actually surfaces title/dates/description -- unlike R's
# bare fixture and the id/lang/canonical-only double above, this is what lets
# ArchivedRouteContentTest prove *content* survives through lookup+render, not
# merely that lookup succeeds (see docs/ai-handoff/CURRENT.md, 2026-12-05).
B="7b6a2a8e-2a3a-4e3b-9a0b-6a6a2a8e2a3a"
ARCHIVED=dict(
    exhibition_id=B,
    identity_lifecycle="archived",
    slugs={"zh":"典藏展","ja":"アーカイブ展","en":"archived-show"},
    museum="m1",
    title_zh="典藏展：舊展覽的真實標題",
    title_en="Archived Show: The Real Original Title",
    dates="2019/05/01 - 2019/06/30",
    description="這是這場已結束展覽的原始中文簡介，不應在封存後被改寫或遺失。",
)


def render_with_content(record, lang, seo):
    return {
        "id": record["exhibition_id"],
        "lang": lang,
        "canonical": seo["canonical"],
        "identity_lifecycle": record.get("identity_lifecycle"),
        "title_zh": record.get("title_zh"),
        "title_en": record.get("title_en"),
        "dates": record.get("dates"),
        "description": record.get("description"),
    }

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


class ArchivedRouteContentTest(unittest.TestCase):
    """Covers the gap flagged 2026-12-05: the existing PublicRouteTest fixtures and
    render_detail double never carry or surface title/dates/description, so that
    suite only ever proved lookup/redirect/seo-context plumbing works -- never that
    an archived exhibition's actual historical content reaches the render_detail
    callback unchanged.

    LIMITATION, flagged on independent review of PR #147 and left un-closed here
    on purpose: render_with_content() is a plain Python double returning a dict,
    the same shape every render_detail double in this file uses -- it is not the
    real production template/renderer, and these tests never touch actual HTML
    output or a browser. They prove the archived record's content reaches the
    injection point `public_blueprint()` calls, nothing about what the real
    (not-yet-written, not-yet-registered -- see scripts/exhibition_public_routes.py's
    own "Research-only... not registered in production" header) template would do
    with it. A real template/browser-level check is retained as separate, future
    work for whenever render_detail gets a real implementation wired to a real
    route."""

    def client(self):
        app = Flask(__name__)
        app.register_blueprint(public_blueprint(lambda: IdentityRegistry([ARCHIVED]), render_with_content))
        return app.test_client()

    def test_archived_record_renders_its_real_historical_content(self):
        c = self.client()
        path = public_path(ARCHIVED, "zh")
        r = c.get(path)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json["identity_lifecycle"], "archived")
        self.assertEqual(r.json["title_zh"], ARCHIVED["title_zh"])
        self.assertEqual(r.json["dates"], ARCHIVED["dates"])
        self.assertEqual(r.json["description"], ARCHIVED["description"])
        # archived must still be noindex, same as any other record through this route
        self.assertEqual(r.headers["X-Robots-Tag"], "noindex")

    def test_archived_record_content_survives_in_every_language(self):
        c = self.client()
        for lang in ("zh", "ja", "en"):
            r = c.get(public_path(ARCHIVED, lang))
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.json["lang"], lang)
            # content fields are not per-language in this fixture; the same
            # underlying historical record must reach render_detail regardless of
            # which language path was requested.
            self.assertEqual(r.json["title_zh"], ARCHIVED["title_zh"])
            self.assertEqual(r.json["dates"], ARCHIVED["dates"])
