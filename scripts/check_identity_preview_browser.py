import json
from pathlib import Path
from threading import Thread
from werkzeug.serving import make_server
from playwright.sync_api import sync_playwright
import app as main
from scripts.exhibition_identity_bootstrap import bootstrap
from scripts.exhibition_identity import IdentityRegistry
from scripts.exhibition_identity_preview import preview_app
from scripts.exhibition_public_url import public_path

def run():
    rows=json.loads(Path("manual_exhibitions.json").read_text(encoding="utf-8"))["exhibitions"]
    records,rejected=bootstrap(rows)
    assert not rejected
    registry=IdentityRegistry(records)
    record=next(r for r in records if r.get("artists"))
    app=preview_app(lambda:registry,main._load_master,main._render_exhibition_detail)
    server=make_server("127.0.0.1",0,app)
    thread=Thread(target=server.serve_forever,daemon=True)
    thread.start()
    origin=f"http://127.0.0.1:{server.server_port}"
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch()
            for lang in ("zh","ja","en"):
                context=browser.new_context(user_agent="Instagram test",viewport={"width":390,"height":844})
                context.add_init_script("""localStorage.setItem('taiwan_art_favs','{"sentinel":true}'); localStorage.setItem('taiwan_art_visited','{"sentinel":true}'); localStorage.setItem('taiwan_art_ref','test-only');""")
                page=context.new_page()
                writes=[]
                errors=[]
                page.on("request",lambda r:writes.append(r.url) if r.method not in ("GET","HEAD") else None)
                page.on("pageerror",lambda e:errors.append(str(e)))
                page.route("**/*",lambda route:route.continue_() if route.request.url.startswith(origin+"/") else route.abort())
                assert page.goto(origin+public_path(record,lang)).status==200
                assert page.locator("#favBtn").is_disabled()
                assert page.locator("#visitedBtn").is_disabled()
                page.evaluate("toggleFav(); toggleVisited(); _syncSubscriberData(); submitReport();")
                page.wait_for_timeout(1000)
                assert page.evaluate("localStorage.getItem('taiwan_art_favs')")=='{"sentinel":true}'
                assert page.evaluate("localStorage.getItem('taiwan_art_visited')")=='{"sentinel":true}'
                assert page.evaluate("sessionStorage.getItem('taiwan_art_inapp_banner_seen')") is None
                assert not writes,writes
                assert not errors,errors
                page.locator(".artists-list a").first.click()
                assert page.locator("article a").count()>0
                context.close()
            browser.close()
    finally:
        server.shutdown()
        thread.join()

if __name__=="__main__":
    run()
