"""SEO context for verified stable records; no indexing side effects."""
from scripts.exhibition_public_url import public_path, LANGUAGES

ORIGIN = "https://taiwan-art-now.onrender.com"

def seo_context(record, lang):
    urls = {language: ORIGIN + public_path(record, language) for language in LANGUAGES}
    canonical = urls[lang]
    return {"canonical": canonical, "og_url": canonical, "event_url": canonical,
            "language_urls": urls,
            "alternates": {"zh-Hant": urls["zh"], "ja": urls["ja"], "en": urls["en"], "x-default": urls["zh"]}}
