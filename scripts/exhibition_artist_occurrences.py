"""Credit-name lookup, not a verified person identity registry."""
from collections import defaultdict
from scripts.exhibition_identity import IdentityRegistry

def artist_occurrences(records):
    IdentityRegistry(records)
    index = defaultdict(set)
    for record in records:
        artists = record.get("artists")
        if not isinstance(artists,list):
            continue
        for name in artists:
            if isinstance(name,str) and name.strip():
                index[name.strip()].add(record["exhibition_id"])
    return {name:sorted(ids) for name,ids in sorted(index.items())}
