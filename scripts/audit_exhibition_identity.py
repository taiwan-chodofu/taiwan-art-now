"""Read-only audit. Never writes IDs or migrates user data."""
import json
import sys
from collections import Counter
from pathlib import Path
from uuid import UUID, uuid5

# Simulation namespace only; not a production identity allocation rule.
NAMESPACE = UUID("28c02d73-96b7-4b36-8c78-432c482fcadb")

def audit(records):
    keys = []
    urls = []
    invalid = []
    for i, record in enumerate(records):
        museum = record.get("museum")
        title = record.get("title_zh") or record.get("title_en")
        if not isinstance(museum, str) or not museum.strip() or not isinstance(title, str) or not title.strip():
            invalid.append(i)
            continue
        keys.append(museum + "__" + title)
        if record.get("link"):
            urls.append(record["link"])
    collisions = {k:n for k,n in Counter(keys).items() if n > 1}
    candidates = [str(uuid5(NAMESPACE, k)) for k in keys]
    return {
        "records": len(records),
        "invalid_record_indices": invalid,
        "legacy_collisions": collisions,
        "shared_urls": {k:n for k,n in Counter(urls).items() if n > 1},
        "distinct_simulation_ids": len(set(candidates)),
        "review_required": bool(invalid or collisions or len(set(candidates)) != len(keys)),
        "production_migration_authorized": False,
    }

if __name__ == "__main__":
    data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    result = audit(data if isinstance(data, list) else data["exhibitions"])
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(1 if result["review_required"] else 0)
