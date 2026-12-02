"""Dry-run bootstrap. Never writes source data or claims historical equivalence."""
import re
import unicodedata
from scripts.exhibition_identity_editor import create_record
from scripts.exhibition_identity import IdentityRegistry
from scripts.exhibition_public_url import public_path, LANGUAGES

def slug_for(title):
    title = unicodedata.normalize("NFC", title).lower()
    slug = re.sub("-+", "-", "".join(c if unicodedata.category(c)[0] in ("L","N","M") else "-" for c in title)).strip("-")[:160].rstrip("-")
    return slug

def bootstrap(rows):
    records, rejected = [], []
    reserved = set()
    for index, row in enumerate(rows):
        if not isinstance(row, dict) or "exhibition_id" in row or not isinstance(row.get("museum"),str) or not row["museum"].strip():
            rejected.append(index)
            continue
        fields = dict(row)
        slugs = {}
        for lang in LANGUAGES:
            title = row.get("title_"+lang) or row.get("title_zh") or row.get("title_en")
            if isinstance(title,str):
                slugs[lang] = slug_for(title)
        fields["slugs"] = slugs
        record = create_record(fields,reserved)
        try:
            for lang in LANGUAGES:
                public_path(record,lang)
        except (ValueError,TypeError,AttributeError):
            rejected.append(index)
            continue
        reserved.add(record["exhibition_id"])
        records.append(record)
    IdentityRegistry(records)
    return records,rejected
