"""Scratch-only compatibility tests for the proposed ssairport ->
songshanairportgallery venue-id canonicalization (see docs/discovery/
songshan-venue-canonicalization-design.md). No production write, no
merge, no real data file mutation -- everything here runs against
monkeypatched in-memory exhibition lists or direct calls to app.py's own
_stable_key(), never the real manual_exhibitions.json/archive.json/
museums_master.json on disk.

Purpose: PROVE, with real code execution against the real functions
(app._stable_key, app.exhibition_detail's own filtering logic), that a
naive consolidation (deleting the ssairport venue-master record and
rewriting its exhibition's "museum" field to songshanairportgallery)
breaks two independent things today:

  1. User want/seen state keyed by _stable_key() silently stops matching
     (the key embeds museum_id, so changing museum_id changes the key).
  2. The old ordinal URL /exhibition/ssairport/<idx> starts 404ing,
     because exhibition_detail() filters live by museum_id equality with
     no fallback/alias lookup.

These are NOT bugs to fix here -- they are the concrete evidence for why
docs/discovery/songshan-venue-canonicalization-design.md recommends
deferring retirement until an explicit, verified alias/compat layer is
designed and implemented for real.
"""
import importlib
import sys
import types

import pytest


def test_stable_key_changes_when_museum_id_changes():
    """Compat break #1: _stable_key embeds museum_id, so a venue-id
    rewrite silently changes the key any existing want/seen localStorage
    entry was stored under -- real users who favorited/marked-seen this
    exhibition under the old id would see it as never-interacted-with
    after a consolidation, with no migration.
    """
    app = importlib.import_module("app")

    same_exhibition_content = {
        "title_zh": "療癒停靠站",
        "dates": "2026.11.01 – 2027.01.31",
    }

    key_under_old_id = app._stable_key("ssairport", same_exhibition_content)
    key_under_new_id = app._stable_key(
        "songshanairportgallery", same_exhibition_content
    )

    assert key_under_old_id != key_under_new_id, (
        "expected the two ids to currently produce DIFFERENT stable keys "
        "for identical exhibition content -- if this ever becomes equal "
        "without an explicit migration step, that itself would be a "
        "silent behavior change worth re-auditing"
    )
    assert key_under_old_id.startswith("ssairport__")
    assert key_under_new_id.startswith("songshanairportgallery__")


class _FakeMuseumsMaster:
    """Minimal master dict shape app.py's _load_master()/route code reads
    (`master["museums"]` is a list of dicts with an "id" key), scoped to
    exactly what exhibition_detail()/_render_exhibition_detail() touch.
    """

    def __init__(self, museum_ids):
        self.data = {
            "museums": [
                {
                    "id": mid,
                    "category": "public",
                    "region": "taipei",
                    "name": {"en": mid, "ja": mid, "zh": mid},
                    "address": {"en": "", "ja": "", "zh": ""},
                    "url": "",
                    "hours": {"en": "", "ja": "", "zh": ""},
                    "closed_days": [],
                    "lat": 25.0675657,
                    "lng": 121.5526993,
                    "closed_day": None,
                }
                for mid in museum_ids
            ],
            "regions": {},
            "categories": {},
        }


@pytest.fixture
def flask_client_with_monkeypatched_exhibitions(monkeypatch):
    """Returns (client, set_exhibitions) where set_exhibitions(list) swaps
    in a synthetic in-memory exhibition list for the duration of one
    request, standing in for fetch_all_exhibitions()/_load_master() --
    never touches the real data files on disk.
    """
    app_module = importlib.import_module("app")
    app_module.app.config["TESTING"] = True

    state = {"exhibitions": [], "master": _FakeMuseumsMaster([]).data}

    def fake_fetch_all_exhibitions():
        return state["exhibitions"]

    def fake_load_master():
        return state["master"]

    monkeypatch.setattr(app_module, "fetch_all_exhibitions", fake_fetch_all_exhibitions)
    monkeypatch.setattr(app_module, "_load_master", fake_load_master)

    # app.py's exhibition_detail() does `from scraper import
    # fetch_all_exhibitions` INSIDE the function body, which re-binds the
    # name from the scraper module's own namespace rather than app's --
    # patch it there too so the swap actually takes effect.
    scraper_module = importlib.import_module("scraper")
    monkeypatch.setattr(scraper_module, "fetch_all_exhibitions", fake_fetch_all_exhibitions)

    def set_state(exhibitions, museum_ids):
        state["exhibitions"] = exhibitions
        state["master"] = _FakeMuseumsMaster(museum_ids).data

    client = app_module.app.test_client()
    yield client, set_state


def test_old_ordinal_url_404s_after_naive_consolidation(
    flask_client_with_monkeypatched_exhibitions,
):
    """Compat break #2: today, BEFORE any consolidation, both ids
    resolve. After a naive consolidation (ssairport's venue record
    deleted, its exhibition's "museum" field rewritten to
    songshanairportgallery), the real exhibition_detail() route's own
    live filter (`ex.get("museum") == museum_id`) makes the old
    /exhibition/ssairport/0 URL start 404ing -- with zero fallback,
    exactly the kind of silent historical-URL breakage Gate 4 in
    docs/exhibition-identity-cutover-gates.md forbids doing by inference.
    """
    client, set_state = flask_client_with_monkeypatched_exhibitions

    exhibition = {
        "museum": "ssairport",
        "title_zh": "療癒停靠站",
        "title_en": "Healing Stopover",
        "dates": "2026.11.01 – 2027.01.31",
        "link": "https://artemperor.tw/tidbits/20683",
        "artists": [],
        "events": [],
    }

    # BEFORE consolidation: both the real pre-existing duplicate entries
    # exist side by side (mirrors the actual current manual_exhibitions.json
    # state -- one row per id), and the old URL resolves fine.
    duplicate_under_new_id = dict(exhibition, museum="songshanairportgallery")
    set_state(
        [exhibition, duplicate_under_new_id],
        ["ssairport", "songshanairportgallery"],
    )
    before = client.get("/exhibition/ssairport/0?lang=zh")
    assert before.status_code == 200, (
        "sanity check failed: the old id should resolve today, before any "
        "consolidation -- if this itself fails, the test fixture is wrong, "
        "not the finding"
    )

    # AFTER a naive consolidation: ssairport's venue record is gone, and
    # its one exhibition's "museum" field has been rewritten to the
    # canonical id. No alias/fallback exists anywhere in the real route.
    set_state(
        [dict(exhibition, museum="songshanairportgallery")],
        ["songshanairportgallery"],
    )
    after = client.get("/exhibition/ssairport/0?lang=zh")
    assert after.status_code == 404, (
        "this IS the finding: a naive consolidation 404s the old ordinal "
        "URL with no fallback -- confirming the design doc's requirement "
        "for an explicit, verified alias/compat layer before any real "
        "retirement, per Gate 4's 'keep old routes and rollback available'"
    )

    # And the canonical id's own URL for the same exhibition keeps working.
    canonical_still_works = client.get(
        "/exhibition/songshanairportgallery/0?lang=zh"
    )
    assert canonical_still_works.status_code == 200
