import json
import re
from datetime import datetime, timedelta, timezone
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

# ---- want/seen preservation (review-only addition; production code and the checks above are untouched) ----
# Everything below is hermetic: the home page is rendered by the real app with fetch_all_exhibitions() replaced by a
# SYNTHETIC list (no scrape, no cache, no real data), localStorage fixtures are synthetic and injected into a fresh
# browser context (never the owner's logged-in Chrome), every non-GET request to the origin and every request to
# another origin is aborted (nothing is ever written to a server). Dates are derived from ONE "today" computed once
# (Taiwan time), and the baseline and the appended render are compared within the same run, so no clock freezing is
# needed. Excluded on purpose: the server-side subscriber sync and Messenger/Web-Push state (their requests are
# aborted, not exercised), and languages other than zh (the key is language-independent; the href differs only by
# ?lang=).
TAIWAN=timezone(timedelta(hours=8))
KEY_RE=re.compile(r"[^a-zA-Z0-9\u4e00-\u9fff\u3400-\u4dbf]")

def want_seen_rows(museum_a,museum_b,today):
    d=lambda n:(today+timedelta(days=n)).strftime("%Y.%m.%d")
    row=lambda m,t,a,b:{"museum":m,"title_zh":t,"title_en":t,"dates":d(a)+" - "+d(b),"status":"current","link":"https://example.invalid/"+t}
    return [row(museum_a,"同名展",-5,30),row(museum_a,"同名展",-40,-1+60),row(museum_a,"雙重標記展",-3,20),
            row(museum_b,"同名展",-2,25),row(museum_b,"保存展",-1,40)]

def want_seen_appended(museum_a,today):
    d=lambda n:(today+timedelta(days=n)).strftime("%Y.%m.%d")
    return {"museum":museum_a,"title_zh":"新規追加展","title_en":"New","dates":d(-1)+" - "+d(45),"status":"current","link":"https://example.invalid/new"}

def independent_key(row):
    """museum__title__YYYYMMDD re-derived from the fixture's own date string (never calls the app's helper), then the
    page's own _normalizeKey rule (every character outside ASCII alnum / CJK becomes '_')."""
    m=re.match(r"(\d{4})\.(\d{2})\.(\d{2})",row["dates"])
    return KEY_RE.sub("_",row["museum"]+"__"+row["title_zh"]+"__"+"".join(m.groups()))

SNAP_JS="""()=>[...document.querySelectorAll('.ex-item[data-fav-key]')].map(i=>({
 key:_normalizeKey(i.getAttribute('data-fav-key')), href:i.getAttribute('href'),
 cls:{visited:i.classList.contains('visited-item'),fav:i.classList.contains('favorited-item')},
 fav:[...i.querySelectorAll('.ex-action-btn[data-action=fav]')].map(b=>({a:b.classList.contains('active-fav'),t:b.querySelector('.act-icon').textContent})),
 vis:[...i.querySelectorAll('.ex-action-btn[data-action=visited]')].map(b=>({a:b.classList.contains('active-visited'),t:b.querySelector('.act-icon').textContent}))}))"""

def render_snapshot(browser,origin,favs,visited):
    ctx=browser.new_context(viewport={"width":390,"height":844})
    ctx.add_init_script("if(!localStorage.getItem('__seeded')){localStorage.setItem('__seeded','1');localStorage.setItem('taiwan_art_favs',%s);localStorage.setItem('taiwan_art_visited',%s);localStorage.setItem('taiwan_art_visited_before','1');}"%(json.dumps(json.dumps(favs)),json.dumps(json.dumps(visited))))
    blocked=[]
    def gate(route):
        r=route.request
        if r.url.startswith(origin+"/") and r.method in ("GET","HEAD"):
            return route.continue_()
        blocked.append((r.method,r.url)); route.abort()
    ctx.route("**/*",gate)
    page=ctx.new_page(); errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    assert page.goto(origin+"/?lang=zh").status==200
    page.wait_for_selector(".ex-item[data-fav-key]")
    first=page.evaluate(SNAP_JS)
    stored1=page.evaluate("[localStorage.getItem('taiwan_art_favs'),localStorage.getItem('taiwan_art_visited')]")
    page.reload(); page.wait_for_selector(".ex-item[data-fav-key]")
    second=page.evaluate(SNAP_JS)
    stored2=page.evaluate("[localStorage.getItem('taiwan_art_favs'),localStorage.getItem('taiwan_art_visited')]")
    ctx.close()
    return {"first":first,"second":second,"stored1":stored1,"stored2":stored2,"errors":errors,"blocked":blocked}

def want_seen_problems(rows,favs,visited,snap):
    """Every way the saved states can be lost or changed; [] means preserved. Expected states come ONLY from the fixtures
    and independently derived keys, never from the page."""
    out=[]
    for tag in ("first","second"):
        items=snap[tag]
        by={}
        for it in items: by.setdefault(it["key"],[]).append(it)
        for k in list(favs)+list(visited):
            if k not in by: out.append(f"{tag}: saved key not rendered by any card (orphaned): {k}")
        for r in rows:
            k=independent_key(r)
            if k not in by: out.append(f"{tag}: row has no card with its independent key: {k}"); continue
            for it in by[k]:
                ef,ev=k in favs,k in visited
                if any(b["a"]!=ef or b["t"]!=("♥" if ef else "♡") for b in it["fav"]): out.append(f"{tag}: want state wrong for {k}")
                if any(b["a"]!=ev or b["t"]!=("✓" if ev else "○") for b in it["vis"]): out.append(f"{tag}: seen state wrong for {k}")
                if it["cls"]!={"visited":ev,"fav":ef and not ev}: out.append(f"{tag}: card state classes wrong for {k}: {it['cls']}")
    if snap["first"]!=snap["second"]: out.append("rendered states differ after reload")
    if snap["stored1"]!=snap["stored2"] or json.loads(snap["stored2"][0])!=favs or json.loads(snap["stored2"][1])!=visited:
        out.append("localStorage changed by loading/reloading the page")
    if snap["errors"]: out.append(f"page errors: {snap['errors']}")
    return out

def run_want_seen():
    today=datetime.now(TAIWAN).date()
    master=main._load_master()["museums"]
    ma,mb=master[0]["id"],master[1]["id"]
    base=want_seen_rows(ma,mb,today)
    kb=[independent_key(r) for r in base]
    assert len(set(kb))==len(kb)==5, kb  # same title in two museums / two start dates must not collide
    both=kb[2]
    favs={kb[0]:{"date":"2026-01-01T00:00:00.000Z"},kb[3]:{"date":"2026-01-01T00:00:00.000Z"},both:{"date":"2026-01-01T00:00:00.000Z"}}
    visited={kb[4]:{"date":"2026-01-01T00:00:00.000Z"},both:{"date":"2026-01-01T00:00:00.000Z"}}
    current={"rows":base}
    original=main.fetch_all_exhibitions
    main.fetch_all_exhibitions=lambda:[dict(r) for r in current["rows"]]
    server=make_server("127.0.0.1",0,main.app)
    thread=Thread(target=server.serve_forever,daemon=True); thread.start()
    origin=f"http://127.0.0.1:{server.server_port}"
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch()
            def go(rows,fv=favs,vs=visited):
                current["rows"]=rows
                return render_snapshot(browser,origin,fv,vs)
            snap0=go(base)
            assert not want_seen_problems(base,favs,visited,snap0),want_seen_problems(base,favs,visited,snap0)
            assert any(it["cls"]["visited"] and it["key"]==both for it in snap0["first"]) and any(a["a"] for it in snap0["first"] if it["key"]==both for a in it["fav"]), "overlap: both buttons active, visited styling wins"
            assert snap0["blocked"]==[] or all(m!="GET" or not u.startswith(origin) for m,u in snap0["blocked"]), snap0["blocked"]
            hrefs0={it["key"]:it["href"] for it in snap0["first"]}
            # appended: ONE new exhibition at the END (what a mint appends)
            new=want_seen_appended(ma,today); knew=independent_key(new)
            rows1=base+[new]
            snap1=go(rows1)
            assert not want_seen_problems(rows1,favs,visited,snap1),want_seen_problems(rows1,favs,visited,snap1)
            hrefs1={it["key"]:it["href"] for it in snap1["first"]}
            assert {k:v for k,v in hrefs1.items() if k in hrefs0}==hrefs0,"a baseline card's URL changed"
            assert set(hrefs1)-set(hrefs0)=={knew} and len(set(hrefs1.values()))==len(hrefs1),"exactly one new card/URL expected"
            # the new card is unsaved, independently of the baseline's saved states
            newcard=[it for it in snap1["first"] if it["key"]==knew]
            assert newcard and all(not b["a"] for it in newcard for b in it["fav"]+it["vis"])
            # negative controls: the SAME checks must flag each deviation
            ctl_removed=go(rows1[1:])            # a baseline row disappears -> its saved key is orphaned
            assert any("orphaned" in x for x in want_seen_problems(rows1,favs,visited,ctl_removed)),"control: removed row not detected"
            renamed=[dict(r) for r in rows1]; renamed[3]["title_zh"]="改題後"
            ctl_renamed=go(renamed)              # a baseline row's key changes -> saved state lost
            assert any("orphaned" in x for x in want_seen_problems(renamed,favs,visited,ctl_renamed)),"control: changed key not detected"
            ctl_shift=go([new]+base)             # front insert shifts positional URLs (must be visible to the href comparison)
            hs={it["key"]:it["href"] for it in ctl_shift["first"]}
            assert {k:v for k,v in hs.items() if k in hrefs0}!=hrefs0,"control: URL shift not detected"
            browser.close()
    finally:
        main.fetch_all_exhibitions=original
        server.shutdown(); thread.join()

if __name__=="__main__":
    run()
    run_want_seen()
