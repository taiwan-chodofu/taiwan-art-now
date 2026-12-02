import json
import re
import unittest
from pathlib import Path
from html.parser import HTMLParser
from jinja2 import Environment

class MetaParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.descriptions = []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta" and attrs.get("name") == "description":
            self.descriptions.append(attrs.get("content"))

class ExhibitionSEOTest(unittest.TestCase):
    def render(self, lang, **overrides):
        source = (Path(__file__).resolve().parents[1] / "templates/exhibition_detail_page.html").read_text(encoding="utf-8")
        # Compile the full template; render only the SEO section to isolate its contract.
        env = Environment(autoescape=True)
        env.parse(source)
        start = source.index("{%- set summary")
        end = source.index('<meta property="og:title"', start)
        data = dict(title='展覽 "A" & B', dates="2026.10.31 – 2027.03.01", description="<b>Artwork</b>", artists=["Artist A"])
        data.update(overrides)
        html = env.from_string(source[start:end]).render(exhibition=data, museum={"name":"Museum"}, current_lang=lang)
        parser = MetaParser()
        parser.feed(html)
        self.assertEqual(len(parser.descriptions), 1)
        return parser.descriptions[0]

    def test_full_template(self):
        from jinja2 import FileSystemLoader
        env = Environment(loader=FileSystemLoader(str(Path(__file__).resolve().parents[1] / "templates")), autoescape=True)
        env.globals["config"] = {}  # Flask injects this automatically; this standalone env does not.
        template = env.get_template("exhibition_detail_page.html")
        for lang in ("zh", "ja", "en"):
            exhibition = dict(title="Example", title_zh="展覽", stable_key="fixture__Example", dates="2026.10.31 – 2027.03.01", description="Artwork", artists=["Artist"], days_left=None, days_until_start=None, notices=[], activities=[], status="current", link="")
            html = template.render(exhibition=exhibition, museum={"name":"Museum"}, current_lang=lang, museum_id="fixture", idx=0, structured_data={}, other_exhibitions=[], has_coordinates=False)
            parser = MetaParser()
            parser.feed(html)
            self.assertEqual(len(parser.descriptions), 1)
            self.assertIn("Artwork", parser.descriptions[0])
            self.assertIn("<h1>Example</h1>", html)
            self.assertIn('id="visitedText"', html)
            self.assertIn('id="favText"', html)

    def test_languages(self):
        for lang, venue, dates in [("zh","展覽地點：","展期："),("ja","会場：","会期："),("en"," at ","Dates: ")]:
            with self.subTest(lang=lang):
                value = self.render(lang)
                for expected in [venue, dates, '展覽 "A" & B', "Museum", "Artwork"]:
                    self.assertIn(expected, value)
                self.assertNotIn("<b>", value)

    def test_missing_description_and_dates(self):
        for lang, label in [("zh","藝術家："),("ja","作家："),("en","Artists: ")]:
            value = self.render(lang, description=None, dates=None, artists=["A","B","C","D"])
            self.assertIn(label, value)
            self.assertNotIn("None", value)
            self.assertNotIn(", D", value)
            self.assertNotIn("、D", value)

    def test_fav_key_survives_titles_with_js_breaking_characters(self):
        # exId (the key used by this page's own favorite/visited toggles) is
        # built from exhibition.stable_key, which embeds the raw title. A
        # title containing a quote must not break the <script> block, and
        # the decoded value must match what index.html/nearby.html compute
        # for the same stable_key via their own _normalizeKey() -- otherwise
        # a favorite set on this page silently fails to match on others.
        from jinja2 import FileSystemLoader
        env = Environment(loader=FileSystemLoader(str(Path(__file__).resolve().parents[1] / "templates")), autoescape=True)
        env.globals["config"] = {}  # Flask injects this automatically; this standalone env does not.
        template = env.get_template("exhibition_detail_page.html")
        raw_key = 'fixture__Baby C\'mon! "Lin" & <Co>'
        exhibition = dict(title="Example", title_zh="展覽", stable_key=raw_key, dates="2026.10.31 – 2027.03.01", description="Artwork", artists=["Artist"], days_left=None, days_until_start=None, notices=[], activities=[], status="current", link="")
        html = template.render(exhibition=exhibition, museum={"name":"Museum"}, current_lang="en", museum_id="fixture", idx=0, structured_data={}, other_exhibitions=[], has_coordinates=False)
        match = re.search(r"var exId = (.+?)\.replace\(", html)
        self.assertIsNotNone(match)
        decoded = json.loads(match.group(1))
        self.assertEqual(decoded, raw_key)
        expected_key = re.sub(r"[^a-zA-Z0-9一-鿿㐀-䶿]", "_", raw_key)
        actual_key = re.sub(r"[^a-zA-Z0-9一-鿿㐀-䶿]", "_", decoded)
        self.assertEqual(actual_key, expected_key)

    def test_empty_and_long(self):
        self.assertNotIn("None", self.render("zh", description=None, dates=None, artists=[]))
        value = self.render("zh", description="藝"*500)
        self.assertLessEqual(value.count("藝"), 120)
        self.assertTrue(value.endswith("…"))

if __name__ == "__main__":
    unittest.main()
