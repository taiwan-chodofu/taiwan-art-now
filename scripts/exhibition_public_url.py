"""Pure URL construction, no automatic slug regeneration."""
import unicodedata
from urllib.parse import quote
from scripts.exhibition_identity import valid_id

LANGUAGES = ("zh", "ja", "en")

def public_path(record, lang):
    if lang not in LANGUAGES:
        raise ValueError("Unsupported language")
    identity = record.get("exhibition_id")
    if not valid_id(identity):
        raise ValueError("Invalid exhibition ID")
    slug = record.get("slugs", {}).get(lang)
    if not isinstance(slug, str) or not slug or len(slug)>160 or not all(c=="-" or unicodedata.category(c)[0] in ("L","N","M") for c in slug) or not any(c.isalnum() for c in slug):
        raise ValueError("Invalid stored slug")
    return f"/exhibition/id/{identity}/{quote(slug, safe='')}?lang={lang}"
