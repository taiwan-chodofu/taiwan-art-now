"""manual_exhibitions.json に追加された新規展覧会へ、exhibition_identity_registry.json
内で永久的なexhibition_id（UUIDv4）とslugを発行するスクリプト。GitHub Actions日次cron
または手動で実行。変更があればcommit & push。

既にIDを持つ展覧会のフィールド更新・archive連携・本番ルーティングへの組み込みはこのスクリプトの
範囲外（docs/exhibition-identity-contract.md参照、別途承認が必要）。ここでは「新規展覧会に
一度だけIDを発行する」ことのみを行う。

スロット（museum, title, dates）をキーに既存registryと突き合わせ、未登録の行のみ処理する。
IDは一度発行したら絶対に再利用・再生成しないこと（docs/exhibition-identity-cutover-gates.md
「Never reuse dry-run IDs」と同じ原則がここにも適用される）。"""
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
