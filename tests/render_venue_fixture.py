from pathlib import Path
from jinja2 import Environment, FileSystemLoader, select_autoescape
env = Environment(loader=FileSystemLoader("templates"), autoescape=select_autoescape())
template = env.get_template("venue_index.html")
for lang, title in {"zh":"當代藝術展覽與影像裝置研究"*12,"ja":"現代美術と映像インスタレーションの展覧会"*12,"en":"ContemporaryArtInstallationExhibition"*12}.items():
    Path(f"/tmp/venue-{lang}.html").write_text(template.render(current_lang=lang, museum_id="fixture", venue_name=title, address=title, official_url="https://example.org", has_coordinates=True, exhibitions=[{"title":title,"dates":"2026.11.01 – 2027.02.01","detail_url":"/exhibition/fixture/0"}]), encoding="utf-8")
