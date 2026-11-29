"""Offline synthetic history review. No storage, sync, or telemetry access."""
from copy import deepcopy
from collections import defaultdict
from scripts.exhibition_identity import valid_id

def review_history(favorites, visited, evidence, registry):
    grouped = defaultdict(list)
    for row in evidence:
        grouped[row["legacy_key"]].append(row)
    result = {"favorites":deepcopy(favorites),"visited":deepcopy(visited),"associations":{},"unresolved":[]}
    for key in sorted(set(favorites) | set(visited)):
        rows = grouped.get(key, [])
        ids = {r.get("exhibition_id") for r in rows}
        if len(ids) != 1 or not all(r.get("verified") is True and r.get("source") for r in rows):
            result["unresolved"].append(key)
            continue
        identity = next(iter(ids))
        if not valid_id(identity) or registry.lookup(identity) is None:
            result["unresolved"].append(key)
            continue
        result["associations"][key] = identity
    return result
