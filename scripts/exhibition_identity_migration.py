"""Offline migration planning only. No redirects or production writes."""
from collections import defaultdict
from scripts.exhibition_identity import valid_id
from scripts.exhibition_public_url import public_path, LANGUAGES

def resolve_legacy(evidence, registry):
    """Evidence must be independently reviewed; current ordinal is not evidence."""
    grouped = defaultdict(list)
    for row in evidence:
        grouped[row["legacy_path"]].append(row)
    resolved, unresolved = {}, {}
    for path, rows in grouped.items():
        ids = {r.get("exhibition_id") for r in rows}
        if len(ids) != 1 or not all(r.get("verified") is True and r.get("source") for r in rows):
            unresolved[path] = "ambiguous_or_unverified"
            continue
        identity = next(iter(ids))
        if not valid_id(identity) or registry.lookup(identity) is None:
            unresolved[path] = "unknown_identity"
            continue
        resolved[path] = identity
    return resolved, unresolved

def sitemap_candidates(records):
    """Return candidates, not an indexable sitemap; caller must approve eligibility."""
    paths, rejected = [], []
    seen = set()
    for record in records:
        identity = record.get("exhibition_id")
        if not valid_id(identity) or identity in seen:
            raise ValueError("Invalid or duplicate identity")
        seen.add(identity)
        try:
            localized = [public_path(record, lang) for lang in LANGUAGES]
        except (ValueError, TypeError, AttributeError):
            rejected.append(identity)
            continue
        paths.extend(localized)
    return paths, rejected
