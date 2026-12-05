"""manual_exhibitions.json に追加された新規展覧会へ、exhibition_identity_registry.json
内で永久的なexhibition_id（UUIDv4）とslugを発行するスクリプト。GitHub Actions日次cron
または手動で実行。変更があればcommit & push。

既にIDを持つ展覧会のフィールド更新・archive連携・本番ルーティングへの組み込みはこのスクリプトの
範囲外（docs/exhibition-identity-contract.md参照、別途承認が必要）。ここでは「新規展覧会に
一度だけIDを発行する」ことのみを行う。

スロット（museum, title, dates）をキーに既存registryと突き合わせ、未登録の行のみ処理する。
IDは一度発行したら絶対に再利用・再生成しないこと（docs/exhibition-identity-cutover-gates.md
「Never reuse dry-run IDs」と同じ原則がここにも適用される）。

--- RETIRED 2026-12-05 (see PR introducing WRITER_RETIRED; docs/ai-handoff/CURRENT.md
same date) ---
This writer ran autonomously (daily cron + workflow_dispatch, committing and pushing
exhibition_identity_registry.json straight to main with zero review) and had already
minted nothing beyond the one-time, owner-approved, separately-reviewed bootstrap commit
e04d9b1 (scripts/exhibition_identity_bootstrap.py, run once by hand) -- but was found,
on 2026-12-05, already overdue for a scheduled run that would have autonomously minted
26 real exhibition_id/slug pairs for exhibitions added since that bootstrap, with no
idempotency-key/provenance field, no `identity_lifecycle` tag (a schema divergence from
the newer, reviewed exhibition_identity_lifecycle.py writer), and no way to distinguish a
genuinely-new row from one whose exhibition_id had been accidentally stripped elsewhere
(docs/exhibition-identity-idempotency-design-proposal.md mechanism 3, still proposal-only).
The live workflow's own triggers were disabled via the GitHub API as an interim measure
before this guard existed. This guard makes that retirement hold regardless of invocation
path -- cron, workflow_dispatch, or a direct local `python sync_exhibition_identity_registry.py`
run by anyone with push access, since all three go through run() below. It does not touch
or delete exhibition_identity_registry.json; the 155 already-minted bootstrap records are
untouched historical evidence. Re-activating this writer (or building its real-write
successor) requires its own separate, explicit owner review -- not merely flipping
WRITER_RETIRED back to False."""
import json
import logging
import re
import unicodedata
import uuid
from pathlib import Path

logger = logging.getLogger(__name__)
BASE_DIR = Path(__file__).parent
MANUAL_FILE = BASE_DIR / "manual_exhibitions.json"
REGISTRY_FILE = BASE_DIR / "exhibition_identity_registry.json"
LANGUAGES = ("zh", "ja", "en")

# Fail-closed gate. True means run() refuses to read or write anything and raises
# immediately. See the module docstring's "RETIRED 2026-12-05" note above for why.
# Do not flip this back to False without a separate, explicit, reviewed decision --
# this is the one thing standing between "no automated writer" and a real one.
WRITER_RETIRED = True


class WriterRetiredError(RuntimeError):
    """Raised by run() while WRITER_RETIRED is True. Never caught and ignored --
    the whole point is that cron/workflow_dispatch/direct-invocation all fail loudly,
    not silently no-op, so a disabled gate can never be mistaken for "nothing to do"."""


def _legacy_key(ex):
    title = ex.get("title_zh") or ex.get("title_en") or ""
    return (ex.get("museum"), title, ex.get("dates"))


def _slug_for(title):
    title = unicodedata.normalize("NFC", title).lower()
    slug = re.sub(
        "-+", "-",
        "".join(c if unicodedata.category(c)[0] in ("L", "N", "M") else "-" for c in title),
    ).strip("-")[:160].rstrip("-")
    return slug


def _mint_record(ex):
    """manual_exhibitions.json の1行から、既存のexhibition_identity_bootstrap.bootstrap()と
    同じ検証規則でレジストリ用レコードを作る。未登録と判定済みの行にのみ呼ぶこと。"""
    if not isinstance(ex.get("museum"), str) or not ex["museum"].strip():
        return None
    slugs = {}
    for lang in LANGUAGES:
        title = ex.get(f"title_{lang}") or ex.get("title_zh") or ex.get("title_en")
        if isinstance(title, str) and title.strip():
            slug = _slug_for(title)
            if not slug:
                return None
            slugs[lang] = slug
        else:
            return None
    record = dict(ex)
    record["exhibition_id"] = str(uuid.uuid4())
    record["slugs"] = slugs
    return record


def run():
    if WRITER_RETIRED:
        raise WriterRetiredError(
            "sync_exhibition_identity_registry.run() is retired and must not read or "
            "write manual_exhibitions.json / exhibition_identity_registry.json. See "
            "the module docstring and docs/ai-handoff/CURRENT.md (2026-12-05) for why."
        )
    manual = json.loads(MANUAL_FILE.read_text(encoding="utf-8"))
    manual_rows = manual["exhibitions"]

    registry = {"schema_version": 1, "exhibitions": []}
    if REGISTRY_FILE.exists():
        try:
            registry = json.loads(REGISTRY_FILE.read_text(encoding="utf-8"))
        except Exception:
            logger.exception("Failed to read existing registry; refusing to overwrite")
            raise

    existing_ids = {r["exhibition_id"] for r in registry["exhibitions"]}
    existing_keys = {_legacy_key(r) for r in registry["exhibitions"]}

    minted, skipped_duplicate_slot, skipped_invalid = [], [], []
    for ex in manual_rows:
        key = _legacy_key(ex)
        if key in existing_keys:
            continue
        record = _mint_record(ex)
        if record is None:
            skipped_invalid.append(key)
            continue
        if key in {_legacy_key(r) for r in minted}:
            # Two new rows this run collide on the same legacy key -- do not
            # silently mint two IDs for what might be the same exhibition.
            skipped_duplicate_slot.append(key)
            continue
        minted.append(record)

    if not minted:
        print("No new exhibitions to register.")
        if skipped_invalid or skipped_duplicate_slot:
            print(f"Skipped (invalid): {len(skipped_invalid)}; skipped (duplicate slot this run): {len(skipped_duplicate_slot)}")
        return False

    new_ids = {r["exhibition_id"] for r in minted}
    assert not (new_ids & existing_ids), "generated an ID that already exists in the registry"

    registry["exhibitions"].extend(minted)
    REGISTRY_FILE.write_text(
        json.dumps(registry, ensure_ascii=False, allow_nan=False), encoding="utf-8"
    )

    print(f"Registered {len(minted)} new exhibitions:")
    for r in minted:
        print(f"  - {r.get('title_zh') or r.get('title_en')} ({r['exhibition_id']})")
    if skipped_invalid:
        print(f"Skipped (missing museum/title, could not mint): {len(skipped_invalid)}")
    if skipped_duplicate_slot:
        print(f"Skipped (duplicate legacy key within this run): {len(skipped_duplicate_slot)}")
    return True


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    changed = run()
    import sys
    sys.exit(0 if changed else 1)
