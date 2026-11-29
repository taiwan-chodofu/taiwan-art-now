# Public exhibition URL contract (proposal, #102)

Use /exhibition/id/<full UUID>/<slug>?lang=zh|ja|en initially, preserving the existing language query convention. Full UUID is the sole identity; no truncated UUID collision risk. Slug is a persisted, editorially assigned localized label, not an identity. Keep slugs unchanged on ordinary title edits. Unicode Traditional Chinese and Japanese are supported; use hyphens between words where appropriate. No automatic transliteration requirement.

Canonical URL per language uses the stored slug and explicit language. A valid ID with a different slug redirects to the canonical URL only after registry lookup; unknown IDs return 404, unavailable registry 503. Do not redirect ambiguous legacy positional URLs. Keep old URLs unchanged until historical mapping is verified. No production redirects or indexing in this research PR.

Before launch: verify canonical and reciprocal hreflang (zh-Hant, ja, en), sitemap canonical entries, internal links, event structured data, OG URL and image identity, language switch, share links, ended exhibitions, noindex staging, and Search Console baseline. Test percent-encoded Unicode, reserved characters, title edits, slug mismatch, duplicate titles, unknown IDs, and rollback. Preserve existing layout and user storage. SEO benefit is not guaranteed; monitor actual impressions and clicks.
