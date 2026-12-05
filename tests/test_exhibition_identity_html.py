import unittest
from pathlib import Path
from jinja2 import Environment, FileSystemLoader
from scripts.exhibition_identity_seo import seo_context

class HTMLTest(unittest.TestCase):
    def test_metadata(self):
        env=Environment(loader=FileSystemLoader("templates"),autoescape=True)
        env.globals["config"] = {}  # Flask injects this automatically; this standalone env does not.
        source=Path("templates/exhibition_detail_page.html").read_text()
        # Render the actual head, isolated from unrelated body dependencies.
        template=env.from_string(source.split("</head>")[0]+"</head>")
        record={"exhibition_id":"c13b2097-03c7-4d8d-9e47-73df7cf8a129","slugs":{"zh":"台南雙年展","ja":"台南ビエンナーレ","en":"tainan-biennial"}}
        legacy_canonical="https://taiwan-art-now.onrender.com/exhibition/m/0?lang=zh"
        legacy_hreflang=[("zh-Hant","https://taiwan-art-now.onrender.com/exhibition/m/0?lang=zh"),
                          ("en","https://taiwan-art-now.onrender.com/exhibition/m/0?lang=en"),
                          ("ja","https://taiwan-art-now.onrender.com/exhibition/m/0?lang=ja"),
                          ("x-default","https://taiwan-art-now.onrender.com/exhibition/m/0?lang=zh")]
        for lang in ("zh","ja","en"):
            args=dict(current_lang=lang,exhibition={"title":"X","dates":"2026","artists":[]},museum={"name":"M"},museum_id="m",idx=0,structured_data={})
            # Legacy (non-identity_seo) path: self-referencing canonical/hreflang,
            # indexable (no noindex) -- see docs/ai-handoff/CURRENT.md 2026-12-05
            # entry (zero canonical tags site-wide was the SEO-audit finding this
            # closes) and the Priority B handoff (2026-12-05/06) that requested it.
            legacy=template.render(**args,canonical_url=legacy_canonical,hreflang_links=legacy_hreflang)
            self.assertEqual(legacy.count('rel="canonical"'),1)
            self.assertIn('href="'+legacy_canonical+'"',legacy)
            self.assertEqual(legacy.count('hreflang='),4)
            self.assertNotIn('content="noindex"',legacy)
            self.assertIn('property="og:url" content="'+legacy_canonical+'"',legacy)
            ctx=seo_context(record,lang)
            html=template.render(**args,identity_seo=ctx)
            self.assertEqual(html.count('rel="canonical"'),1)
            self.assertIn('href="'+ctx["canonical"]+'"',html)
            self.assertEqual(html.count('hreflang='),4)
            self.assertIn('content="noindex"',html)
            self.assertIn('property="og:url" content="'+ctx["canonical"]+'"',html)
