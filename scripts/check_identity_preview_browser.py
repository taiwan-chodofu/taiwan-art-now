import collections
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
# Everything below is hermetic and offline. The home page is rendered by the real app in a fresh headless browser
# context (never the owner's logged-in Chrome) with localStorage seeded from SYNTHETIC saved states only (no real user
# data). Every non-GET request to the origin and every request to another origin is aborted, so nothing is ever written
# to a server and nothing leaves the machine. Two row sources are used:
#   1. SYNTHETIC rows (fixed shape: same title in two museums, same title with two start dates, an overlapping
#      want+seen key) -> strict assertions: exactly one card per row, unique keys, exactly one want and one seen control
#      per card, and baseline + exactly ONE appended card.
#   2. The REAL PUBLIC repository snapshot (manual_exhibitions.json assembled offline by scraper._do_scrape_all with its
#      network enrichment, validation, cache and archive side effects replaced by no-ops, and the working-tree files
#      verified unchanged) -> multiset assertions, because the real page legitimately renders some keys twice with the
#      same href and state; "one card per key" must NOT be asserted there.
# Dates derive from ONE "today" (Taiwan time) and baseline and appended renders are compared inside the same run, so no
# clock freezing is needed. Excluded on purpose: server-side subscriber sync and Messenger/Web-Push state (their
# requests are aborted, not exercised), and languages other than zh (the key is language independent).
TAIWAN=timezone(timedelta(hours=8))
KEY_RE=re.compile(r"[^a-zA-Z0-9一-鿿㐀-䶿]")
STAMP={"date":"2026-01-01T00:00:00.000Z"}

def want_seen_rows(museum_a,museum_b,today):
    d=lambda n:(today+timedelta(days=n)).strftime("%Y.%m.%d")
    row=lambda m,t,a,b:{"museum":m,"title_zh":t,"title_en":t,"dates":d(a)+" - "+d(b),"status":"current","link":"https://example.invalid/"+t}
    return [row(museum_a,"同名展",-5,30),row(museum_a,"同名展",-40,-1+60),row(museum_a,"雙重標記展",-3,20),
            row(museum_b,"同名展",-2,25),row(museum_b,"保存展",-1,40)]

def want_seen_appended(museum_a,today):
    d=lambda n:(today+timedelta(days=n)).strftime("%Y.%m.%d")
    return {"museum":museum_a,"title_zh":"新規追加展","title_en":"New","dates":d(-1)+" - "+d(45),"status":"current","link":"https://example.invalid/new"}

DATE_RE=re.compile(r"(\d{4})[./\-](\d{1,2})[./\-](\d{1,2})")

def independent_key(row):
    """museum__title[__YYYYMMDD] re-derived from the row's own fields (never calls the app's helpers), then the page's own
    _normalizeKey rule (every character outside ASCII alnum / CJK becomes '_'). The first date in the string is the start
    date; '.', '/' and '-' separators and 1- or 2-digit month/day are all valid (the full-width slash is folded first).
    A row with no valid calendar start date (e.g. the title-only '常設展覽' rows) gets the explicit title-only key, never
    a skipped row and never an invented date. Never returns None."""
    m=DATE_RE.search((row.get("dates") or "").replace("／","/"))
    stamp=""
    if m:
        try: stamp="__"+datetime(int(m.group(1)),int(m.group(2)),int(m.group(3))).strftime("%Y%m%d")
        except ValueError: stamp=""
    return KEY_RE.sub("_",row["museum"]+"__"+(row.get("title_zh") or row.get("title_en") or "")+stamp)

def eligible_rows(rows,master_museums,region_order):
    """Split rows into those the home page can render (venue exists in the master AND its region is iterated by the page)
    and those it cannot, with the reason. Excluded rows are REPORTED, never silently accepted as a legitimate loss."""
    region={m["id"]:m["region"] for m in master_museums}
    elig,excluded=[],[]
    for r in rows:
        mid=r.get("museum")
        if mid not in region: excluded.append((r,"unknown venue"))
        elif region[mid] not in region_order: excluded.append((r,"region %r is not in REGION_ORDER"%region[mid]))
        else: elig.append(r)
    return elig,excluded

def assert_all_rows_eligible(excluded):
    """Fail (after the caller has reported each row) when any public snapshot row cannot be rendered by the home page."""
    assert not excluded,"%d public snapshot row(s) have no home-page card: %s"%(len(excluded),"; ".join("%s | %s (%s)"%(r.get("museum"),(r.get("title_zh") or r.get("title_en") or "")[:30],why) for r,why in excluded))

def expected_keys(rows):
    """Distinct expected card keys of the eligible rows; fails on an ambiguous collision instead of merging rows."""
    keys=[independent_key(r) for r in rows]
    dup=[k for k,n in collections.Counter(keys).items() if n>1]
    assert not dup,"ambiguous key collision between distinct rows: %s"%dup[:3]
    return keys

SNAP_JS="""()=>[...document.querySelectorAll('.ex-item[data-fav-key]')].map(i=>({
 key:_normalizeKey(i.getAttribute('data-fav-key')), href:i.getAttribute('href'),
 cls:{visited:i.classList.contains('visited-item'),fav:i.classList.contains('favorited-item')},
 fav:[...i.querySelectorAll('.ex-action-btn[data-action=fav]')].map(b=>({a:b.classList.contains('active-fav'),t:b.querySelector('.act-icon').textContent})),
 vis:[...i.querySelectorAll('.ex-action-btn[data-action=visited]')].map(b=>({a:b.classList.contains('active-visited'),t:b.querySelector('.act-icon').textContent}))}))"""

def render_snapshot(browser,origin,favs,visited,mutate_html=None):
    """mutate_html (negative controls only) rewrites the served home-page HTML, e.g. to remove buttons or duplicate a card."""
    ctx=browser.new_context(viewport={"width":390,"height":844},service_workers="block")  # a page service worker would fetch outside the route gate
    ctx.add_init_script("try{if(!localStorage.getItem('__seeded')){localStorage.setItem('__seeded','1');localStorage.setItem('taiwan_art_favs',%s);localStorage.setItem('taiwan_art_visited',%s);localStorage.setItem('taiwan_art_visited_before','1');}}catch(e){}"%(json.dumps(json.dumps(favs)),json.dumps(json.dumps(visited))))
    blocked=[]
    def gate(route):
        r=route.request
        if r.url.startswith(origin+"/") and r.method in ("GET","HEAD"):
            if r.url.startswith(origin+"/api/"):
                # every /api/ GET is a server/network-backed side feature (weather, disaster banner, push and subscriber
                # status) unrelated to the saved-state rendering; answer with an empty JSON body so the page never parses
                # an error page (observed as an intermittent, unrelated "Unexpected token '<'" page error)
                body='{"regions":{}}' if r.url.split("?")[0]==origin+"/api/disaster-alerts" else "{}"
                return route.fulfill(status=200,content_type="application/json",body=body)
            if mutate_html and r.url.split("?")[0]==origin+"/":
                resp=route.fetch()
                return route.fulfill(response=resp,body=mutate_html(resp.text()))
            return route.continue_()
        blocked.append((r.method,r.url)); route.abort()
    ctx.route("**/*",gate)
    page=ctx.new_page(); errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)+" | "+(getattr(e,"stack","") or "")[:300].replace("\n"," / ")))
    bad=[]
    page.on("response",lambda r:bad.append((r.status,r.url,r.headers.get("content-type","")[:30])) if r.request.resource_type!="document" and (r.status>=400 or "html" in r.headers.get("content-type","")) else None)
    external=[]
    page.on("response",lambda r:external.append(r.url) if not r.url.startswith(origin+"/") and not r.url.startswith("data:") else None)
    page.on("requestfailed",lambda r:bad.append(("FAILED",r.url,r.resource_type)) if r.url.startswith(origin) else None)
    assert page.goto(origin+"/?lang=zh").status==200
    page.wait_for_selector(".ex-item[data-fav-key]")
    first=page.evaluate(SNAP_JS)
    stored1=page.evaluate("[localStorage.getItem('taiwan_art_favs'),localStorage.getItem('taiwan_art_visited')]")
    page.reload(); page.wait_for_selector(".ex-item[data-fav-key]")
    second=page.evaluate(SNAP_JS)
    stored2=page.evaluate("[localStorage.getItem('taiwan_art_favs'),localStorage.getItem('taiwan_art_visited')]")
    ctx.close()
    return {"first":first,"second":second,"stored1":stored1,"stored2":stored2,"errors":errors,"blocked":blocked,"bad_fetches":bad,"external":external}

def card_tuple(it):
    """Hashable, order-free description of one rendered card (key, href, both controls, both card classes)."""
    return (it["key"],it["href"],tuple((b["a"],b["t"]) for b in it["fav"]),tuple((b["a"],b["t"]) for b in it["vis"]),
            it["cls"]["visited"],it["cls"]["fav"])

def want_seen_problems(rows,favs,visited,snap,strict=True):
    """Every way the saved states can be lost, changed or hidden; [] means preserved. Expected states come ONLY from the
    fixtures and independently derived keys, never from the page. strict=True (synthetic rows) additionally requires one
    card per row and unique keys; strict=False (real public snapshot) tolerates legitimately repeated cards but still
    checks every card, using multisets rather than key->value maps."""
    out=[]
    exp_keys=expected_keys(rows)
    for tag in ("first","second"):
        items=snap[tag]
        if not items: out.append(f"{tag}: no cards rendered"); continue
        counts=collections.Counter(it["key"] for it in items)
        if strict:
            if len(items)!=len(rows): out.append(f"{tag}: {len(items)} cards for {len(rows)} rows")
            for k,n in counts.items():
                if n>1: out.append(f"{tag}: key rendered {n} times: {k}")
        for it in items:
            k=it["key"]; ef,ev=k in favs,k in visited
            if it["cls"]!={"visited":ev,"fav":ef and not ev}: out.append(f"{tag}: card state classes wrong for {k}: {it['cls']}")
            nf,nv=len(it["fav"]),len(it["vis"])
            if (nf,nv)==(0,0) and not strict:
                continue  # a control-less repeat of a card; validated per key group below
            # exactly one want and one seen control per card -- a missing control must never pass vacuously
            if (nf,nv)!=(1,1):
                out.append(f"{tag}: card {k} has {nf} want and {nv} seen controls"); continue
            f,v=it["fav"][0],it["vis"][0]
            if f["a"]!=ef or f["t"]!=("♥" if ef else "♡"): out.append(f"{tag}: want state wrong for {k}")
            if v["a"]!=ev or v["t"]!=("✓" if ev else "○"): out.append(f"{tag}: seen state wrong for {k}")
        if not strict:
            # the real page renders some keys twice: exactly ONE card per key may carry the controls, the repeat has none
            # and must point at the same URL
            for k in counts:
                grp=[it for it in items if it["key"]==k]
                if sum(1 for it in grp if (len(it["fav"]),len(it["vis"]))==(1,1))!=1: out.append(f"{tag}: key {k} has {sum(1 for it in grp if (len(it['fav']),len(it['vis']))==(1,1))} cards with controls, expected exactly 1")
                if len({it["href"] for it in grp})!=1: out.append(f"{tag}: repeated key {k} points at several URLs")
        for k in list(favs)+list(visited):
            if k not in counts: out.append(f"{tag}: saved key not rendered by any card (orphaned): {k}")
        # EXACT coverage in both modes: every expected key (derived only from the eligible input rows) must have a card.
        # Client-side filters hide DOM nodes, they never remove them, and an upcoming row is NOT a legitimate omission.
        for k in exp_keys:
            if k not in counts: out.append(f"{tag}: row has no card with its independent key: {k}")
        if not strict:
            for k in counts:
                if k not in exp_keys: out.append(f"{tag}: card key is not derived from any eligible row: {k}")
        # non-vacuity: the number of active controls must equal what the saved states demand, and must be > 0
        want_fav=sum(1 for it in items if it['key'] in favs and it['fav']); want_vis=sum(1 for it in items if it['key'] in visited and it['vis'])
        got_fav=sum(1 for it in items for b in it["fav"] if b["a"]); got_vis=sum(1 for it in items for b in it["vis"] if b["a"])
        if want_fav==0 or want_vis==0: out.append(f"{tag}: vacuous fixture (no saved want/seen card is rendered)")
        if got_fav!=want_fav or got_vis!=want_vis: out.append(f"{tag}: active controls {got_fav}/{got_vis}, expected {want_fav}/{want_vis}")
    if collections.Counter(map(card_tuple,snap["first"]))!=collections.Counter(map(card_tuple,snap["second"])):
        out.append("rendered states differ after reload")
    if snap["stored1"]!=snap["stored2"] or json.loads(snap["stored2"][0])!=favs or json.loads(snap["stored2"][1])!=visited:
        out.append("localStorage changed by loading/reloading the page")
    if snap["external"]: out.append(f"responses from outside the local origin (not hermetic): {snap['external'][:3]}")
    if snap["errors"]: out.append(f"page errors: {snap['errors']} (non-OK/HTML sub-requests: {[(st,u.split('/',3)[-1]) for st,u,_ in snap['bad_fetches']]})")
    return out

def appended_diff(snap0,snap1,new_key,expected_new):
    """Baseline vs appended as multisets: nothing from the baseline may change, and the ONLY difference is exactly
    expected_new unsaved cards carrying the new key. Returns a list of problems."""
    c0=collections.Counter(map(card_tuple,snap0["first"])); c1=collections.Counter(map(card_tuple,snap1["first"]))
    lost=c0-c1; added=c1-c0; out=[]
    if lost: out.append(f"baseline cards changed or disappeared: {sorted(lost)[:3]}")
    if sum(added.values())!=expected_new: out.append(f"{sum(added.values())} added cards, expected {expected_new}")
    for t in added:
        if t[0]!=new_key: out.append(f"unexpected added card {t[0]}")
        elif t[2]!=((False,"♡"),) or t[3]!=((False,"○"),): out.append("appended card is not unsaved")
    if sum(c1.values())!=sum(c0.values())+expected_new: out.append("card count is not baseline + appended")
    return out

def _mutations(snap,favs):
    """Pure negative controls: deviations applied to a clean snapshot that the checks above must flag."""
    import copy
    def mut(fn):
        s=copy.deepcopy(snap)
        for tag in ("first","second"): fn(s[tag])
        return s
    yield "missing controls on every card",mut(lambda items:[(it.update(fav=[]),it.update(vis=[])) for it in items])
    yield "missing want control on one card",mut(lambda items:items[0].update(fav=[]))
    yield "duplicated card (same href)",mut(lambda items:items.append(copy.deepcopy(items[0])))
    yield "duplicated card (other href)",mut(lambda items:items.append(dict(copy.deepcopy(items[0]),href="/other")))
    yield "duplicated control on one card",mut(lambda items:items[0]["fav"].append(dict(items[0]["fav"][0])))
    yield "wrong want icon",mut(lambda items:items[0]["fav"][0].update(t="?"))
    saved=sorted(favs)[0]
    yield "orphaned saved key",mut(lambda items:items.__setitem__(slice(None),[it for it in items if it["key"]!=saved]))

def _strip_controls(html):
    return html.replace("</body>","<script>document.querySelectorAll('.ex-action-btn').forEach(e=>e.remove())</script></body>")

def _duplicate_card(html):
    return html.replace("</body>","<script>var c=document.querySelector('.ex-item[data-fav-key]');c.parentNode.insertBefore(c.cloneNode(true),c.nextSibling)</script></body>")

def _check_controls(rows,favs,visited,snap,strict,go):
    for name,s in _mutations(snap,favs):
        assert want_seen_problems(rows,favs,visited,s,strict),f"pure control not detected: {name}"
    for name,fn in (("browser: controls removed",_strip_controls),("browser: card duplicated",_duplicate_card)):
        s=go(fn)
        assert want_seen_problems(rows,favs,visited,s,strict),f"control not detected: {name}"

def public_snapshot_rows():
    """Rows exactly as the app would serve them from the public repository files, assembled offline: network
    enrichment, validation log, cache write and archive write are replaced by no-ops, and the working-tree data files
    are compared byte-for-byte before and after so the check can never modify the repository."""
    import hashlib, scraper
    files=("manual_exhibitions.json","archive.json","validation_log.txt","cache.json")
    digest=lambda:{f:(hashlib.sha256(Path(f).read_bytes()).hexdigest() if Path(f).exists() else None) for f in files}
    before=digest()
    names=("_enrich_exhibitions","_run_validation","_save_cache","_archive_exhibitions")
    saved={n:getattr(scraper,n) for n in names}
    for n in names: setattr(scraper,n,lambda *a,**k:None)
    try: rows=scraper._do_scrape_all()
    finally:
        for n,f in saved.items(): setattr(scraper,n,f)
    assert digest()==before,"public snapshot assembly modified a repository file"
    return rows

def _serve(rows_holder):
    original=main.fetch_all_exhibitions
    main.fetch_all_exhibitions=lambda:[dict(r) for r in rows_holder["rows"]]
    server=make_server("127.0.0.1",0,main.app)
    thread=Thread(target=server.serve_forever,daemon=True); thread.start()
    def close():
        main.fetch_all_exhibitions=original
        server.shutdown(); thread.join()
    return f"http://127.0.0.1:{server.server_port}",close

def k_dated(key):
    return bool(re.search(r'__\d{8}$',key))

def run_want_seen():
    today=datetime.now(TAIWAN).date()
    master=main._load_master()["museums"]
    ma,mb=master[0]["id"],master[1]["id"]
    # ---- 1. synthetic rows (strict) ----
    base=want_seen_rows(ma,mb,today)
    kb=[independent_key(r) for r in base]
    assert len(set(kb))==len(kb)==5, kb  # same title in two museums / two start dates must not collide
    both=kb[2]
    favs={kb[0]:STAMP,kb[3]:STAMP,both:STAMP}
    visited={kb[4]:STAMP,both:STAMP}
    holder={"rows":base}
    origin,close=_serve(holder)
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch()
            def go(rows,fv,vs,mutate=None):
                holder["rows"]=rows
                return render_snapshot(browser,origin,fv,vs,mutate)
            snap0=go(base,favs,visited)
            assert not want_seen_problems(base,favs,visited,snap0),want_seen_problems(base,favs,visited,snap0)
            assert len(snap0["first"])==len(base)==5
            ov=[it for it in snap0["first"] if it["key"]==both]
            assert len(ov)==1 and ov[0]["fav"][0]["a"] and ov[0]["vis"][0]["a"] and ov[0]["cls"]=={"visited":True,"fav":False},"overlap: both active, visited styling wins"
            assert all(m!="GET" or not u.startswith(origin) for m,u in snap0["blocked"]),snap0["blocked"]
            new=want_seen_appended(ma,today); knew=independent_key(new)
            rows1=base+[new]
            snap1=go(rows1,favs,visited)
            assert not want_seen_problems(rows1,favs,visited,snap1),want_seen_problems(rows1,favs,visited,snap1)
            assert not appended_diff(snap0,snap1,knew,1),appended_diff(snap0,snap1,knew,1)
            # negative controls: the SAME checks must flag each deviation
            _check_controls(rows1,favs,visited,snap1,True,lambda fn:go(rows1,favs,visited,fn))
            ctl_removed=go(rows1[1:],favs,visited)
            assert any("orphaned" in x for x in want_seen_problems(rows1,favs,visited,ctl_removed)),"control: removed row not detected"
            renamed=[dict(r) for r in rows1]; renamed[3]["title_zh"]="改題後"
            ctl_renamed=go(renamed,favs,visited)
            assert any("orphaned" in x for x in want_seen_problems(renamed,favs,visited,ctl_renamed)),"control: changed key not detected"
            ctl_shift=go([new]+base,favs,visited)  # front insert shifts positional URLs
            assert appended_diff(snap0,ctl_shift,knew,1),"control: URL shift not detected"
            # ---- 1b. date-format / title-only / upcoming coverage (strict, synthetic) ----
            d=lambda n,f="%Y.%m.%d":(today+timedelta(days=n)).strftime(f)
            fmt_rows=[
                {"museum":ma,"title_zh":"斜線日期展","title_en":"x","dates":(today-timedelta(days=3)).strftime("%Y/")+str((today-timedelta(days=3)).month)+"/"+str((today-timedelta(days=3)).day)+" - "+d(20,"%Y/%m/%d"),"status":"current","link":"https://example.invalid/slash"},
                {"museum":ma,"title_zh":"連字號日期展","title_en":"x","dates":d(-2,"%Y-%m-%d")+" - "+d(21,"%Y-%m-%d"),"status":"current","link":"https://example.invalid/dash"},
                {"museum":mb,"title_zh":"常設展覽","title_en":"x","dates":"常設展覽","status":"current","link":"https://example.invalid/perm"},
                {"museum":ma,"title_zh":"尚未開始展","title_en":"x","dates":d(10)+" - "+d(60),"status":"upcoming","link":"https://example.invalid/up"},
            ]
            fk=expected_keys(fmt_rows)
            assert re.search(r"__\d{8}$",fk[0]) and re.search(r"__\d{8}$",fk[1]) and fk[2]==independent_key(fmt_rows[2]) and not re.search(r"__\d{8}$",fk[2]) and re.search(r"__\d{8}$",fk[3]),fk
            try:
                expected_keys(fmt_rows+[dict(fmt_rows[2])]); raise SystemExit("control: key collision not detected")
            except AssertionError: pass
            f_favs={fk[0]:STAMP,fk[2]:STAMP,fk[3]:STAMP}; f_vis={fk[1]:STAMP,fk[2]:STAMP}
            fsnap=go(fmt_rows,f_favs,f_vis)
            fprob=want_seen_problems(fmt_rows,f_favs,f_vis,fsnap)
            assert not fprob,fprob
            assert len(fsnap["first"])==len(fmt_rows)==4,len(fsnap["first"])
            fdrop=go(fmt_rows,f_favs,f_vis,lambda h:h.replace("</body>","<script>document.querySelectorAll('.ex-item[data-fav-key]').forEach(function(e){if(e.getAttribute('data-fav-key').indexOf('%s')>=0)e.remove()})</script></body>"%fmt_rows[1]["title_zh"]))
            assert any("no card" in x or "orphan" in x or "cards for" in x for x in want_seen_problems(fmt_rows,f_favs,f_vis,fdrop)),"control: dropped card in format group not detected"
            browser.close()
    finally:
        close()
    # ---- 2. real public repository snapshot (multiset), saved states synthetic ----
    rows=public_snapshot_rows()
    master_museums=main._load_master()["museums"]
    elig,excluded=eligible_rows(rows,master_museums,main.REGION_ORDER)
    for r,why in excluded:
        print("PRE-EXISTING PRODUCT ISSUE, row has NO card on the home page (reported, NOT accepted as a legitimate loss): %s | %s | %s | %s"%(r["museum"],(r.get("title_zh") or r.get("title_en") or "")[:30],r.get("dates"),why))
    print("eligible rows: %d of %d; excluded: %d"%(len(elig),len(rows),len(excluded)))
    assert_all_rows_eligible(excluded)
    keys=expected_keys(elig)
    assert len(keys)>=20,len(keys)
    holder={"rows":rows}
    origin,close=_serve(holder)
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch()
            def go(rows_,mutate=None):
                holder["rows"]=rows_
                return render_snapshot(browser,origin,rfavs,rvis,mutate)
            # saved states are SYNTHETIC deterministic picks from the INDEPENDENTLY derived eligible keys, never from the
            # rendered page, so a card the page stops rendering is still expected (and flagged) instead of silently unseeded
            ek=sorted(set(keys))
            rfavs={k:STAMP for k in ek[0::5]}; rvis={k:STAMP for k in ek[2::7]}; rvis[ek[0]]=STAMP  # overlap
            snap0=go(rows)
            problems=want_seen_problems(elig,rfavs,rvis,snap0,strict=False)
            assert not problems,problems[:5]
            nd=sum(1 for n in collections.Counter(it["key"] for it in snap0["first"]).values() if n>1)
            print(f"real public snapshot: {len(rows)} rows, {len(snap0['first'])} cards, {nd} repeated keys (control-less repeats), "
                  f"{sum(1 for it in snap0['first'] if it['fav'] and it['fav'][0]['a'])} want / {sum(1 for it in snap0['first'] if it['vis'] and it['vis'][0]['a'])} seen cards")
            new=want_seen_appended(ma,today); new["title_zh"]="公開快照追加展"; knew=independent_key(new)
            assert knew not in keys
            snap1=go(rows+[new])
            assert not want_seen_problems(elig+[new],rfavs,rvis,snap1,strict=False),want_seen_problems(elig+[new],rfavs,rvis,snap1,strict=False)[:5]
            assert not appended_diff(snap0,snap1,knew,1),appended_diff(snap0,snap1,knew,1)
            _check_controls(elig+[new],rfavs,rvis,snap1,False,lambda fn:go(rows+[new],fn))
            # negative: ONE eligible, unmarked card disappears from the DOM while the expected input is unchanged; it must be
            # flagged even when it is missing from BOTH the baseline and the appended capture (consistent omission)
            unmarked=next(k for k in ek if k not in rfavs and k not in rvis)
            def drop_one(h):
                js="var K=%s;document.querySelectorAll('.ex-item[data-fav-key]').forEach(function(e){if(e.getAttribute('data-fav-key').replace(/[^a-zA-Z0-9\u4e00-\u9fff\u3400-\u4dbf]/g,'_')===K)e.remove()})"%json.dumps(unmarked)
                return h.replace("</body>","<script>"+js+"</script></body>")
            d0=go(rows,drop_one); d1=go(rows+[new],drop_one)
            assert any(unmarked in x for x in want_seen_problems(elig,rfavs,rvis,d0,strict=False)),"control: one dropped card not detected (baseline)"
            assert any(unmarked in x for x in want_seen_problems(elig+[new],rfavs,rvis,d1,strict=False)),"control: one dropped card not detected (appended)"
            assert not appended_diff(d0,d1,knew,1),"the consistent omission is invisible to appended_diff by design; coverage must catch it"
            browser.close()
    finally:
        close()

if __name__=="__main__":
    run()
    run_want_seen()
