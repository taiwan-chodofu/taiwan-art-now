"""Read-only audit; never assigns IDs or modifies source data."""
import argparse
import json
from collections import defaultdict
from pathlib import Path

def audit(records):
    keys, urls, ids = defaultdict(list), defaultdict(list), defaultdict(list)
    missing = []
    for i, ex in enumerate(records):
        museum, title = ex.get("museum"), ex.get("title_zh") or ex.get("title_en")
        if not isinstance(museum, str) or not museum.strip() or not isinstance(title, str) or not title.strip():
            missing.append(i)
        else:
            keys[museum + "__" + title].append(i)
        if ex.get("link"):
            urls[ex["link"]].append(i)
        if ex.get("exhibition_id"):
            ids[ex["exhibition_id"]].append(i)
    collisions = lambda groups: [v for v in groups.values() if len(v) > 1]
    return dict(total=len(records), missing_legacy_key=missing,
                legacy_collisions=collisions(keys), shared_urls=collisions(urls),
                duplicate_ids=collisions(ids),
                existing_id_count=sum(map(len, ids.values())),
                candidate_count=sum(len(v)==1 for v in keys.values()),
                migration_authorized=False)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    data = json.loads(args.source.read_text(encoding="utf-8"))
    records = data if isinstance(data, list) else data["exhibitions"]
    if not isinstance(records, list) or not all(isinstance(x, dict) for x in records):
        raise ValueError("Invalid exhibition dataset")
    print(json.dumps(audit(records), ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
