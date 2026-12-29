"""Isolated prototype regression (synthetic data only, temp dir; nothing real read or written)."""
import sys, json, tempfile, hashlib
from copy import deepcopy
from pathlib import Path
sys.path.insert(0, 'wt243')
from scripts import exhibition_identity_editorial_approval as ap
from scripts import exhibition_identity_real_driver as drv

FULL = {"museum": "m1", "title_zh": "測試展", "title_en": "Test", "dates": "2027.01.01 – 2027.02.01",
        "link": "https://example.org/x", "artists": ["甲"], "description": "d", "description_en": "d",
        "description_ja": "d", "added_at": "2026-12-30T10:00:00+09:00", "location": "loc"}
EXISTING = [{"museum": "m0", "title_zh": "舊", "dates": "2026.01.01 – 2026.12.31", "link": "https://example.org/old",
             "added_at": "2026-01-01T00:00:00+09:00", "description": "o"}]
results = []
def check(name, cond):
    results.append((name, bool(cond))); print(("PASS " if cond else "FAIL ") + name)

def approval_for(items):
    return {"batch_id": "github_pr:300", "merge_commit": "a" * 40, "merged_by": "owner",
            "batch_sha256": ap.batch_sha256("github_pr:300", items)}

def mint(payload, tmp, manual_rows=EXISTING):
    man = Path(tmp) / "manual.json"; arc = Path(tmp) / "archive.json"
    man.write_text(json.dumps({"generated": "x", "exhibitions": manual_rows}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    arc.write_text(json.dumps({"exhibitions": []}) + "\n", encoding="utf-8")
    items = [{"key": "01", "payload": deepcopy(payload)}]
    cap = {}
    mut = ap.build_batch_mint_mutate(items, approval_for(items), man, cap,
                                     project=lambda mp, recs: ap.project_manual_real(mp, recs, arc))
    return man, arc, items, mut, cap

with tempfile.TemporaryDirectory() as tmp:
    # 1 full payload: link/required fields survive, existing rows untouched
    man, arc, items, mut, cap = mint(FULL, tmp)
    before = man.read_bytes()
    recs = mut([])
    doc = json.loads(man.read_text(encoding="utf-8"))["exhibitions"]
    row = doc[-1]
    check("1a manual grew by exactly one row", len(doc) == len(EXISTING) + 1)
    check("1b existing rows identical and first", doc[:len(EXISTING)] == EXISTING)
    check("1c nonempty link survives", row.get("link") == FULL["link"])
    check("1d every approved publication field survives", all(row[k] == FULL[k] for k in FULL))
    check("1e row carries exhibition_id only as extra", set(row) - set(FULL) == {"exhibition_id"})
    check("1f no unapproved field added (no status/events/slugs/source)", not ({"status","events","slugs","source","editorial_approval","identity_lifecycle"} & set(row)))
    rec = recs[-1]
    # 2 exact-diff checks accept the projection and reject the legacy 3-field row
    old_man = {"generated": "x", "exhibitions": EXISTING}
    new_man = {"generated": "x", "exhibitions": doc}
    arcd = {"exhibitions": []}
    try:
        drv.verify_exact_append([], recs, old_man, new_man, arcd, arcd); ok = True
    except drv.DiffViolation: ok = False
    check("2a verify_exact_append accepts exact projection", ok)
    legacy = deepcopy(new_man); legacy["exhibitions"][-1] = {k: rec[k] for k in ("museum", "title_zh", "dates")} | {"exhibition_id": rec["exhibition_id"]}
    try:
        drv.verify_exact_append([], recs, old_man, legacy, arcd, arcd); ok = False
    except drv.DiffViolation: ok = True
    check("2b verify_exact_append REJECTS the dropped-field (3-field) row", ok)
    tampered = deepcopy(new_man); tampered["exhibitions"][-1]["link"] = "https://evil.example/"
    try:
        drv.verify_exact_append([], recs, old_man, tampered, arcd, arcd); ok = False
    except drv.DiffViolation: ok = True
    check("2c verify_exact_append rejects a changed link", ok)
    extra = deepcopy(new_man); extra["exhibitions"][-1]["status"] = "current"
    try:
        drv.verify_exact_append([], recs, old_man, extra, arcd, arcd); ok = False
    except drv.DiffViolation: ok = True
    check("2d verify_exact_append rejects an added unapproved field", ok)
    # 3 verify_binding
    try:
        drv.verify_binding(items, approval_for(items), [], recs, row); ok = True
    except drv.DiffViolation as e: ok = False; print("   ", e)
    check("3a verify_binding accepts the full projection", ok)
    try:
        drv.verify_binding(items, approval_for(items), [], recs, {k: row[k] for k in ("museum", "title_zh", "dates", "exhibition_id")}); ok = False
    except drv.DiffViolation: ok = True
    check("3b verify_binding rejects the legacy 3-field row", ok)

for name, payload in (("link", {k: v for k, v in FULL.items() if k != "link"}),
                      ("empty link", dict(FULL, link="  ")),
                      ("added_at", {k: v for k, v in FULL.items() if k != "added_at"}),
                      ("unpublishable key 'status'", dict(FULL, status="current")),
                      ("unpublishable key 'events'", dict(FULL, events=[]))):
    with tempfile.TemporaryDirectory() as tmp:
        man, arc, items, mut, cap = mint(payload, tmp)
        b_man, b_arc = man.read_bytes(), arc.read_bytes()
        try:
            mut([]); raised = False
        except ap.IncompletePublicationPayload: raised = True
        check(f"4 fail-closed: payload with {name} -> refused", raised)
        check(f"4 fail-closed: {name} -> manual/archive bytes unchanged", man.read_bytes() == b_man and arc.read_bytes() == b_arc)

bad = [n for n, ok in results if not ok]
print(f"\n{len(results) - len(bad)}/{len(results)} passed", "ALL OK" if not bad else f"FAILED: {bad}")
