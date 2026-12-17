"""Disaster-alert coverage for every supported region (synthetic data only).

All CWA responses are fixtures served by a patched urlopen: no real CWA call,
no real key, no network, no file writes.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import app as webapp

TW = timezone(timedelta(hours=8))
FMT = "%Y-%m-%d %H:%M:%S"
LANGS = ("zh", "ja", "en")
# One representative county name per region id (taken from the real mapping).
REGION_COUNTY = {}
for _county, _rid in webapp.CWA_COUNTY_TO_REGION.items():
    REGION_COUNTY.setdefault(_rid, _county)


def _regions():
    return list(webapp._load_master()["regions"])


class _Resp:
    def __init__(self, payload):
        self._b = json.dumps(payload).encode()

    def read(self):
        return self._b

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _hazard(county, phenomena="颱風", end_delta=timedelta(hours=6)):
    end = (datetime.now(TW) + end_delta).strftime(FMT)
    return {"locationName": county, "hazardConditions": {"hazards": [
        {"info": {"phenomena": phenomena}, "validTime": {"endTime": end}}]}}


def _quake(areas, age=timedelta(hours=1)):
    return {"records": {"Earthquake": [{
        "EarthquakeInfo": {
            "OriginTime": (datetime.now(TW) - age).strftime(FMT),
            "EarthquakeMagnitude": {"MagnitudeValue": 5.9},
            "Epicenter": {"Location": "synthetic"}},
        "Intensity": {"ShakingArea": areas}}]}}


def _call_api(hazard_locations=None, quake=None):
    warn = {"records": {"location": hazard_locations or []}}
    eq = quake or {"records": {"Earthquake": []}}

    def fake_urlopen(req, timeout=None, context=None):
        url = req.full_url if hasattr(req, "full_url") else str(req)
        assert url.startswith("https://opendata.cwa.gov.tw/"), url
        return _Resp(warn if "W-C0033-001" in url else eq)

    with patch.dict(os.environ, {"CWA_API_KEY": "synthetic-test-key"}), \
            patch("urllib.request.urlopen", side_effect=fake_urlopen):
        response = webapp.app.test_client().get("/api/disaster-alerts")
    assert response.status_code == 200, response.status_code
    return json.loads(response.get_data(as_text=True))["regions"]


class DisasterAlertBackendTest(unittest.TestCase):
    def test_mapping_covers_every_supported_region(self):
        self.assertEqual(set(webapp.CWA_COUNTY_TO_REGION.values()), set(_regions()))
        self.assertEqual(webapp.CWA_COUNTY_TO_REGION["苗栗縣"], "miaoli")
        self.assertEqual(webapp.CWA_COUNTY_TO_REGION["澎湖縣"], "penghu")
        self.assertNotIn("金門縣", webapp.CWA_COUNTY_TO_REGION)
        self.assertNotIn("連江縣", webapp.CWA_COUNTY_TO_REGION)

    def test_typhoon_reaches_all_regions(self):
        regions = _call_api([_hazard(REGION_COUNTY[r]) for r in _regions()])
        self.assertEqual(set(regions), set(_regions()))
        for r in _regions():
            self.assertEqual(regions[r]["weather"], ["颱風"])

    def test_earthquake_reaches_all_regions_incl_multi_county_row(self):
        areas = [{"AreaIntensity": "4級", "CountyName": REGION_COUNTY[r]}
                 for r in _regions() if r not in ("miaoli", "penghu")]
        areas.append({"AreaIntensity": "5級", "CountyName": "苗栗縣、澎湖縣"})
        regions = _call_api(quake=_quake(areas))
        self.assertEqual(set(regions), set(_regions()))
        self.assertEqual(regions["miaoli"]["earthquake"]["max_intensity"], 5)
        self.assertEqual(regions["penghu"]["earthquake"]["max_intensity"], 5)
        self.assertEqual(regions["taipei"]["earthquake"]["max_intensity"], 4)

    def test_only_miaoli_and_only_penghu(self):
        for rid in ("miaoli", "penghu"):
            with self.subTest(region=rid):
                regions = _call_api([_hazard(REGION_COUNTY[rid])])
                self.assertEqual(list(regions), [rid])
                regions = _call_api(quake=_quake([{"AreaIntensity": "4級", "CountyName": REGION_COUNTY[rid]}]))
                self.assertEqual(list(regions), [rid])

    def test_unsupported_counties_stay_excluded(self):
        regions = _call_api([_hazard("金門縣"), _hazard("連江縣")],
                            _quake([{"AreaIntensity": "5級", "CountyName": "金門縣、連江縣"}]))
        self.assertEqual(regions, {})

    def test_expired_irrelevant_weak_and_old_alerts_stay_excluded(self):
        regions = _call_api(
            [_hazard("苗栗縣", end_delta=timedelta(hours=-1)), _hazard("澎湖縣", phenomena="大雨")],
            _quake([{"AreaIntensity": "3級", "CountyName": "苗栗縣"}]))
        self.assertEqual(regions, {})
        regions = _call_api(quake=_quake([{"AreaIntensity": "6級", "CountyName": "澎湖縣"}], age=timedelta(hours=7)))
        self.assertEqual(regions, {})

    def test_empty_data_yields_no_regions(self):
        self.assertEqual(_call_api(), {})


NODE = shutil.which("node")

HARNESS = r"""
const vm = require('vm'), fs = require('fs');
const cfg = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const els = {};
function el(id) {
  if (!els[id]) els[id] = {id, textContent: '', style: {}, classList: {add(){}, remove(){}, toggle(){}, contains(){return false;}},
    addEventListener(){}, setAttribute(){}, getAttribute(){return null;}, querySelector(){return null;}, querySelectorAll(){return [];}};
  return els[id];
}
const document = {getElementById: el, querySelector(){return null;}, querySelectorAll(){return [];},
  addEventListener(){}, createElement(){return el('_x'+Math.random());}, body: el('body'), documentElement: el('html'), cookie: ''};
const store = {};
const ctx = {document, console, setTimeout, clearTimeout, URL, Promise, JSON, Math, Date,
  window: {innerWidth: cfg.width, addEventListener(){}, matchMedia(){return {matches:false, addEventListener(){}};}},
  localStorage: {getItem: k => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = String(v); }, removeItem: k => { delete store[k]; }},
  navigator: {}, location: {href: 'http://localhost/', search: '', pathname: '/'},
  fetch: (url) => Promise.resolve({json: () => Promise.resolve(url.indexOf('/api/disaster-alerts') === 0 ? cfg.alerts : {error: 'x'})})};
ctx.window.document = document; ctx.self = ctx.window;
vm.createContext(ctx);
vm.runInContext(cfg.regionNamesLine, ctx);
vm.runInContext(cfg.script, ctx);
setTimeout(() => {
  const out = {banner: {text: els.disasterBanner ? els.disasterBanner.textContent : '', display: els.disasterBanner ? els.disasterBanner.style.display : ''}, badges: {}};
  for (const id in els) if (id.indexOf('alert-') === 0 && els[id].style.display === 'inline') out.badges[id.slice(6)] = els[id].textContent;
  console.log(JSON.stringify(out));
}, 50);
"""


@unittest.skipUnless(NODE, "node is required for the rendered-template JS check")
class DisasterAlertTemplateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        master = webapp._load_master()
        cls.rows = []
        for rid in _regions():
            venue = next(v for v in master["museums"] if v["region"] == rid)
            cls.rows.append({"museum": venue["id"], "title_zh": f"t-{rid}", "title_en": f"t-{rid}",
                             "dates": "2026.12.25 – 2027.03.14", "status": "upcoming",
                             "link": f"https://example.invalid/{rid}"})
        cls.tmp = tempfile.mkdtemp()
        cls.harness = os.path.join(cls.tmp, "h.js")
        with open(cls.harness, "w", encoding="utf-8") as f:
            f.write(HARNESS)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def _render(self, lang):
        with patch.object(webapp, "fetch_all_exhibitions", return_value=self.rows):
            html = webapp.app.test_client().get(f"/?lang={lang}").get_data(as_text=True)
        scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
        script = next(s for s in scripts if "disasterBanner" in s and "labelFor" in s)
        line = re.search(r"^\s*var _regionNames = .*?;\s*$", html, re.M).group(0)
        return html, script, line

    def _run(self, lang, regions, width=1024):
        html, script, line = self._render(lang)
        for rid in _regions():
            self.assertIn(f'id="alert-{rid}"', html)
        cfg = os.path.join(self.tmp, "cfg.json")
        with open(cfg, "w", encoding="utf-8") as f:
            json.dump({"script": script, "regionNamesLine": line, "width": width, "alerts": {"regions": regions}}, f)
        out = subprocess.run([NODE, self.harness, cfg], capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout.strip().splitlines()[-1])

    def test_banner_and_badges_for_each_region_and_language(self):
        names = {l: {r: webapp._get_localized(webapp._load_master()["regions"][r], l) for r in _regions()} for l in LANGS}
        for lang in LANGS:
            for width in (1024, 390):
                for rid in _regions():
                    with self.subTest(lang=lang, width=width, region=rid):
                        res = self._run(lang, {rid: {"weather": ["颱風"], "earthquake": None}}, width)
                        self.assertEqual(list(res["badges"]), [rid])
                        self.assertEqual(res["banner"]["display"], "flex")
                        self.assertIn(names[lang][rid], res["banner"]["text"])

    def test_earthquake_label_is_intensity_not_magnitude(self):
        for rid in ("miaoli", "penghu"):
            res = self._run("en", {rid: {"weather": [], "earthquake": {"max_intensity": 4}}})
            self.assertEqual(res["badges"][rid], "⚠️ Earthquake intensity 4")
            self.assertNotIn("Earthquake M", res["badges"][rid])
        self.assertEqual(self._run("zh", {"penghu": {"weather": [], "earthquake": {"max_intensity": 4}}})["badges"]["penghu"], "⚠️ 地震 4級")
        self.assertEqual(self._run("ja", {"penghu": {"weather": [], "earthquake": {"max_intensity": 4}}})["badges"]["penghu"], "⚠️ 地震 震度4")

    def test_all_regions_listed_and_empty_data_shows_nothing(self):
        res = self._run("en", {r: {"weather": ["颱風"], "earthquake": None} for r in _regions()})
        self.assertEqual(set(res["badges"]), set(_regions()))
        for r in _regions():
            self.assertIn(webapp._load_master()["regions"][r]["en"], res["banner"]["text"])
        res = self._run("en", {})
        self.assertEqual(res["badges"], {})
        self.assertNotEqual(res["banner"]["display"], "flex")


if __name__ == "__main__":
    unittest.main()
