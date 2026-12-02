"""Pure link policy. Stable mode never guesses a legacy ordinal."""
from scripts.exhibition_public_url import public_path, LANGUAGES

def exhibition_link(record, lang, *, stable=False, legacy_index=None):
    if lang not in LANGUAGES:
        raise ValueError("Unsupported language")
    if stable:
        try:
            return public_path(record, lang)
        except (ValueError, TypeError, AttributeError):
            return None
    museum = record.get("museum")
    if not isinstance(museum, str) or not museum or type(legacy_index) is not int or legacy_index < 0:
        raise ValueError("Invalid legacy locator")
    return f"/exhibition/{museum}/{legacy_index}?lang={lang}"
