"""index.html builds `museumCoords` (used by the "near me" feature) as a
hand-written JS object literal via Jinja, instead of a single tojson call.
It used to manually escape only double quotes (`|replace('"','\\"')`),
which breaks on a title/hours string ending in a backslash or containing a
literal newline -- a real JS SyntaxError, not just a display glitch (see
exId fix in exhibition_detail_page.html, #102/#108, same bug class). This
renders the real block via Jinja, then actually executes the result with
Node and reads the value back, instead of just checking it "looks safe"."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path
from jinja2 import Environment

TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "index.html"

DANGEROUS_TITLES = {
    "quote": 'Say "Hi"',
    "backslash_end": "Path C:\\",
    "backslash_quote": 'He said \\"Hi\\"',
    "apostrophe": "O'Brien's Show",
    "newline": "Line1\nLine2",
    "script_close": "</script><script>alert(1)</script>",
    "ampersand": "Light & Color",
}


@unittest.skipUnless(shutil.which("node"), "node is required to execute the rendered script")
class MuseumCoordsJSSafetyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = TEMPLATE.read_text(encoding="utf-8")
        start = source.index("// Museum coordinates data with exhibitions")
        end = source.index("};", start) + len("};")
        cls.snippet = source[start:end]
        cls.env = Environment(autoescape=True)
        cls.template = cls.env.from_string(cls.snippet)

    def render_and_run(self, title):
        region = {"museums": [{"id": "m1", "name": "Museum", "lat": 1, "lng": 2,
                                "closed_today": False, "hours": "",
                                "exhibitions": [{"title": title, "days_left": 1,
                                                  "detail_url": "/x", "stable_key": "k"}]}]}
        js = self.template.render(regions=[region])
        js += "\nconsole.log(JSON.stringify(museumCoords.m1.exhibitions[0].title));"
        return subprocess.run(["node", "-e", js], capture_output=True, text=True)

    def test_dangerous_titles_round_trip_through_real_js(self):
        for name, title in DANGEROUS_TITLES.items():
            with self.subTest(case=name):
                result = self.render_and_run(title)
                self.assertEqual(result.returncode, 0, msg=result.stderr)
                self.assertEqual(json.loads(result.stdout.strip()), title)

    def test_no_bare_double_quoted_dynamic_fields_remain(self):
        # Guard against a future edit reintroducing the manual-escaping
        # pattern this test exists to catch.
        self.assertNotIn("|replace('\"'", self.snippet)
        for expected in ("{{ museum.id|tojson }}", "{{ museum.name|tojson }}",
                         "{{ museum.hours|default('')|tojson }}", "{{ ex.title|tojson }}",
                         "{{ ex.detail_url|tojson }}", "{{ ex.stable_key|tojson }}"):
            self.assertIn(expected, self.snippet)


if __name__ == "__main__":
    unittest.main()
