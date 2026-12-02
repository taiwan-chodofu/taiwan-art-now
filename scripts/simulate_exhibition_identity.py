"""Synthetic migration plan only. IDs generated here are never production IDs."""
import argparse
import json
import uuid
from collections import Counter
from pathlib import Path

def simulate(records):
    keys = [(r.get("museum"), r.get("title_zh") or r.get("title_en")) for r in records]
    counts = Counter(keys)
    candidates, unresolved = [], []
    for i, (museum, title) in enumerate(keys):
        if not museum or not title or counts[(museum, title)] != 1:
            unresolved.append(i)
            continue
        # Deterministic synthetic identifier for repeatable dry runs only.
        key = json.dumps([museum, title], ensure_ascii=False)
        candidates.append(dict(source_index=i, legacy_key=museum+"__"+title,
            simulated_id="dryrun-"+str(uuid.uuid5(uuid.NAMESPACE_OID, key))))
    legacy_counts = Counter(x["legacy_key"] for x in candidates)
    safe = [x for x in candidates if legacy_counts[x["legacy_key"]] == 1]
    unresolved.extend(x["source_index"] for x in candidates if legacy_counts[x["legacy_key"]] != 1)
    return dict(total=len(records), candidates=safe, unresolved=sorted(unresolved),
                production_ready=False, historical_mapping_verified=False)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    a = p.parse_args()
    data = json.loads(a.source.read_text(encoding="utf-8"))
    result = simulate(data if isinstance(data, list) else data["exhibitions"])
    print(json.dumps(result, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
