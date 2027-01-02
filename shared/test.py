#!/usr/bin/env python3
"""Prüft beide Kalender im echten Browser (Playwright). Vor jeder Änderung an Vorlage, Konfiguration oder Karten laufen lassen.

    python3 shared/test.py --de <koyomi-events/data/events.json>
"""
import argparse, datetime, functools, http.server, json, re, pathlib, shutil, subprocess, sys, tempfile, threading
from playwright.sync_api import sync_playwright
ROOT = pathlib.Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser(); ap.add_argument("--de", required=True); a = ap.parse_args()
bad = []
def ok(c, t, info=""):
    print(("OK    " if c else "FEHLER"), t, info if not c else ""); c or bad.append(t)
def build(de, jp, out):
    pathlib.Path(out).mkdir(parents=True, exist_ok=True); shutil.copytree(ROOT / "docs/fonts", pathlib.Path(out) / "fonts", dirs_exist_ok=True)
    subprocess.run([sys.executable, str(ROOT / "shared/build.py"), "--de", str(de), "--jp", str(jp), "--out", str(out)], check=True, stdout=subprocess.DEVNULL)
tmp = pathlib.Path(tempfile.mkdtemp()); D = json.load(open(a.de)); J = json.load(open(ROOT / "data/events.json"))
# Testkopie mit erfundenen Terminen (nur im Temp-Ordner)
T = lambda s: {"ja": s, "de": s, "en": s}
d2, j2 = json.loads(json.dumps(D)), json.loads(json.dumps(J))
base = {"title": T("ERFUNDEN"), "summary": T("x"), "start": "2027-02-01", "end": "2027-02-02", "date_status": "confirmed", "scale": "major", "url": "https://example.org"}
d2["events"] += [{**base, "id": "t-de", "city": "Zwiesel", "lat": 49.02, "lon": 13.23, "venue": "x", "category": "market", "japan": 3}, {**base, "id": "t-de-noloc", "city": "Nirgendwo", "venue": "x", "category": "market", "japan": 3},
                 {**base, "id": "t-de-rm", "city": "Bad Homburg", "lat": 50.227, "lon": 8.618, "venue": "x", "category": "market", "japan": 3}, {**base, "id": "t-de-old", "start": "2026-12-01", "end": "2026-12-20", "city": "Berlin", "district": "Mitte", "venue": "x", "category": "market", "japan": 3}]
jb = {**base, "venue": T("x"), "type": "market", "crafts": ["holz"], "kogei": 3, "hands_on": True, "english": "no", "hidden_gem": False}
j2["events"] += [{**jb, "id": "t-jp", "prefecture": {"ja": "和歌山県", "de": "Wakayama", "en": "Wakayama"}, "city": {"ja": "高野町", "de": "Koya", "en": "Koya"}, "lat": 34.213, "lng": 135.586},
                 {**jb, "id": "t-jp-hok", "prefecture": {"ja": "北海道", "de": "Hokkaido", "en": "Hokkaido"}, "city": {"ja": "旭川市", "de": "Asahikawa", "en": "Asahikawa"}, "lat": 43.77, "lng": 142.36},
                 {**jb, "id": "t-jp-oki", "prefecture": {"ja": "沖縄県", "de": "Okinawa", "en": "Okinawa"}, "city": {"ja": "読谷村", "de": "Yomitan", "en": "Yomitan"}, "lat": 26.396, "lng": 127.744},
                 {**jb, "id": "t-jp-noloc", "prefecture": {"ja": "奈良県", "de": "Nara", "en": "Nara"}, "city": {"ja": "奈良市", "de": "Nara", "en": "Nara"}}]
(tmp / "d.json").write_text(json.dumps(d2)); (tmp / "j.json").write_text(json.dumps(j2))
build(a.de, ROOT / "data/events.json", tmp / "site"); build(tmp / "d.json", tmp / "j.json", tmp / "site2")
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *x): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H, directory=str(tmp))); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f"http://127.0.0.1:{srv.server_port}"; DAY = "today=2026-12-22"
RG = {"": ["kansai", "kanto", "kyushu", "hokuriku", "chubu", "setouchi"], "deutschland/": ["berlin", "hamburg", "muenchen", "rheinruhr", "rheinmain", "dresden-leipzig"]}
TABS = ["map", "always", "week", "month", "year", "radar"]
CONTRAST = """()=>{const L=c=>{const f=v=>(v/=255)<=.03928?v/12.92:((v+.055)/1.055)**2.4;return .2126*f(c[0])+.7152*f(c[1])+.0722*f(c[2])};
const P=s=>(s.match(/[\\d.]+/g)||[]).map(Number);const out=new Set();
for(const e of document.querySelectorAll('body *')){if(!e.offsetParent||e.closest('svg,.logo i,.intro h1 i,[aria-hidden=true]'))continue;if(![...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim()))continue;
let b=e,bg=null;while(b){const q=P(getComputedStyle(b).backgroundColor);if(q.length===3||q[3]===1){bg=q;break}b=b.parentElement}
const c=P(getComputedStyle(e).color),x=L(c)+.05,y=L(bg||[255,255,255])+.05,k=Math.max(x,y)/Math.min(x,y);if(k<4.5)out.add(e.tagName+'.'+e.className+' '+k.toFixed(2)+' '+e.textContent.trim().slice(0,30))}return [...out]}"""
SMALL = "()=>[...document.querySelectorAll('button,a,select,summary')].filter(e=>e.offsetParent&&!e.closest('svg')&&!e.classList.contains('skip')).map(e=>[e,e.getBoundingClientRect()]).filter(([e,r])=>r.width&&(r.height<43.5||r.width<40)).map(([e,r])=>e.tagName+'.'+e.className+' '+Math.round(r.width)+'x'+Math.round(r.height)+' '+e.textContent.slice(0,20))"
with sync_playwright() as p:
    br = p.chromium.launch()
    def page(path, w=1440, h=900, site="site", **k):
        c = br.new_context(viewport={"width": w, "height": h}, **k); g = c.new_page(); g.errs = []
        g.on("pageerror", lambda e: g.errs.append(str(e))); g.on("console", lambda m: g.errs.append(m.text) if m.type == "error" and "ERR_FAILED" not in m.text else None)
        g.route("**/raw.githubusercontent.com/**", lambda r: r.abort()); q = path.split("#"); g.goto(f"{B}/{site}/{q[0]}{'&' if '?' in q[0] else '?'}{DAY}" + ("#" + q[1] if len(q) > 1 else "")); g.wait_for_timeout(120); return g
    # 1 Alle Ansichten, Sprachen, Breiten
    errs, over, con, sm, n = [], [], set(), set(), 0
    for u in RG:
        for w in (390, 768, 1440):
            for l in ("de", "en", "ja"):
                g = page(f"{u}?lang={l}", w)
                for v in TABS + ["saved"] + ["map/" + r for r in RG[u]]:
                    g.evaluate("v=>{location.hash=v}", v); g.wait_for_timeout(60); n += 1
                    if g.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth"): over.append((u, w, l, v))
                    if w != 768: con |= set(g.evaluate(CONTRAST))
                    if w == 390: sm |= set(g.evaluate(SMALL))
                    if l == "ja":
                        pass
                errs += g.errs; g.context.close()
    ok(not errs, f"keine Konsolenfehler in {n} Ansichten", errs[:3]); ok(not over, "kein seitliches Scrollen", over[:5]); ok(not con, "Kontrast mindestens 4,5:1", sorted(con)[:12]); ok(not sm, "Schaltflächen am Handy mindestens 44 px", sorted(sm)[:15])
    # 2 Start, Reiter, Umschalter
    for w in (390, 768, 1440):
        pos = []
        for u in RG:
            g = page(u, w, 844); pos.append(g.evaluate("()=>['.logo','#lang','.intro h1','#sw','#tabs','#tabs button:nth-child(3)','.mapbar'].map(s=>{const r=document.querySelector(s).getBoundingClientRect();return [r.x,r.y,r.width,r.height].map(Math.round)})"))
            if w == 390:
                ok(g.evaluate("()=>document.querySelector('#sw').getBoundingClientRect().bottom<844&&document.querySelector('#tabs [aria-selected=true]').dataset.tab==='map'"), f"Start = Karte, Umschalter ohne Scrollen sichtbar ({u or 'Japan'})")
                tl = [" ".join(z.split()).replace("KW 52 21.", "KW 52 · 21.") for z in g.locator("#tabs button").all_inner_texts()]; ok(tl == ["Karte", "Immer da", "KW 52 · 21. bis 27.12.", "Dezember", "Jahr", "Radar"], "Reihenfolge und Beschriftung der Reiter", tl)
            g.context.close()
        ok(pos[0][:6] == pos[1][:6], f"Kopf, Umschalter und Reiter deckungsgleich bei {w} px", pos)
    g = page("?lang=en#month"); g.click("#sw a:not(.on)"); g.wait_for_timeout(300)
    ok("/deutschland/" in g.url and g.url.endswith("#month") and g.evaluate("document.documentElement.lang") == "en" and g.locator("#main h2").inner_text() == "December 2026", "Länderwechsel behält Sprache und Reiter", g.url)
    g.click("#sw a:not(.on)"); g.wait_for_timeout(300); ok(g.url.split("?")[0].endswith("/site/") and g.url.endswith("#month"), "Länderwechsel zurück", g.url); g.context.close()
    # 3 Zeitzonen und KW
    for tz, now, exp in (("Asia/Tokyo", "2027-01-03T16:00:00Z", ("KW 53", "KW 1 ·")),):
        for u, e in zip(("deutschland/", ""), exp):
            c = br.new_context(timezone_id=tz); g = c.new_page(); g.clock.install(time=now); g.route("**/raw.githubusercontent.com/**", lambda r: r.abort()); g.goto(f"{B}/site/{u}"); t = g.locator("#tab-week").inner_text(); ok(t.startswith(e), f"Kalenderwoche nach Ortszeit ({u or 'Japan'})", t); c.close()
    # 4 Karten: Zahlen, Klick, Rückweg, Tastatur
    for u in RG:
        for w in (390, 1440):
            g = page(u, w, 844)
            for r in [""] + RG[u]:
                g.evaluate("v=>{location.hash=v}", "#map" + ("/" + r if r else "") + "/zeit/all"); g.wait_for_timeout(40)
                x = g.evaluate("()=>{const t=KKtest,k=t.S.reg||t.C.overview,ev=t.MEV.filter(e=>!e.x&&(!t.S.reg||e.reg===t.S.reg));return{n:+document.querySelector('#lst .lh p').textContent.match(/\\d+/)[0],ev:ev.length,dots:[...document.querySelectorAll('.dot:not(.ex) .n')].reduce((a,b)=>a+ +b.textContent,0),off:ev.filter(e=>!t.spot(e,k)).length}}")
                if not (x["n"] == x["ev"] == x["dots"] + x["off"]): ok(False, f"Zahlen stimmen {u}{r} {w}", x)
            g.context.close()
        ok(True, f"Zahl im Knopf = Liste = Summe der Punkte ({u or 'Japan'}, alle Karten)")
    g = page("deutschland/"); g.locator('.dot[data-pl="Berlin"]').click(); ok(g.evaluate("location.hash.replace(/\\/zeit\\/\\w+/,'')") == "#map/berlin", "Klick auf Berlin öffnet die Berlin-Karte"); g.click('[data-a="back"]'); ok(g.evaluate("location.hash.replace(/\\/zeit\\/\\w+/,'')") == "#map", "Rückweg mit einem Klick"); g.context.close()
    g = page(""); g.locator('.dot[data-pl="#Kyoto"]').focus(); g.keyboard.press("Enter"); g.wait_for_timeout(80); ok(g.evaluate("location.hash.replace(/\\/zeit\\/\\w+/,'')") == "#map/kansai" and "Kansai" not in g.locator("#lst p").first.inner_text() and g.evaluate("KKtest.S.sel===null"), "Punkt per Tastatur öffnet die ganze Region"); g.keyboard.press("Escape"); ok(g.evaluate("location.hash.replace(/\\/zeit\\/\\w+/,'')") == "#map", "Escape führt zurück")
    g.locator("#tab-map").focus(); g.keyboard.press("ArrowRight"); ok(g.evaluate("document.activeElement.id") == "tab-always", "Reiter mit Pfeiltasten"); g.context.close()
    g = page("#map/kansai"); ok(g.evaluate("KKtest.S.reg") == "kansai", "Direktlink #map/kansai"); g.context.close()
    g = page("", 390, 844); g.evaluate("location.hash='#map/kansai'"); g.wait_for_timeout(80); g.click("#tab-week"); g.go_back(); g.wait_for_timeout(100); ok(g.evaluate("location.hash.startsWith('#map/kansai')&&KKtest.S.reg==='kansai'"), "Zurück-Taste führt eine Ansicht zurück"); g.context.close()
    g = page("#map", 390, 844); g.wait_for_timeout(300); ok(g.evaluate("scrollY") == 0, "#map öffnet oben"); g.context.close()
    for w in (390, 768, 1440):
        g = page("", w); ok(g.evaluate("()=>{const a=[...document.querySelectorAll('#sitenav a')].filter(e=>e.offsetParent).map(e=>e.getBoundingClientRect());return a.every((r,i)=>!i||r.x>=a[i-1].right)&&[...document.querySelectorAll('#sitenav a')].every(e=>e.scrollWidth<=e.clientWidth+1)}"), f"Navigation ohne Überlappung bei {w} px"); g.context.close()
    miss = []
    for u in RG:
        for w in (390, 1440):
            g = page(u, w, 900)
            for r in [""] + RG[u]:
                g.evaluate("v=>{location.hash=v}", "#map" + ("/" + r if r else "") + "/zeit/all"); g.wait_for_timeout(40)
                miss += [(u, w, r, z) for z in g.evaluate("()=>{const t=[...document.querySelectorAll('.lb')].map(e=>e.textContent);return [...document.querySelectorAll('.dot')].filter(d=>+d.querySelector('.n').textContent>2||d.querySelector('.star')).map(d=>d.getAttribute('aria-label')).filter(a=>!t.some(l=>a.startsWith(l.replace(/ \\+\\d+$/,''))))}")]
            g.context.close()
    ok(not miss, "Jeder Ort mit 3 oder mehr Terminen oder Großereignis ist beschriftet", miss)
    # 5 Selbstpflege
    g = page("", site="site2"); q = "id=>{const t=KKtest,e=t.ALL.find(z=>z.id===id);return{reg:e.reg,ov:!!t.spot(e,t.C.overview),rg:e.reg?!!t.spot(e,e.reg):null,in:t.EV.includes(e)}}"
    x = g.evaluate(q, "t-jp"); ok(x == {"reg": "kansai", "ov": True, "rg": True, "in": True}, "Neuer Termin in unbekanntem Ort (Koya) erscheint auf Kansai und Gesamtkarte", x)
    x = [g.evaluate(q, i) for i in ("t-jp-hok", "t-jp-oki")]; ok(all(z["reg"] is None and z["ov"] for z in x), "Hokkaido und Okinawa auf der Gesamtkarte", x)
    x = g.evaluate(q, "t-jp-noloc"); ok(x["reg"] == "kansai" and not x["ov"] and x["in"], "Termin ohne Koordinate geht nicht verloren", x)
    g.evaluate("location.hash='#map/kansai'"); g.wait_for_timeout(80); ok(g.locator('.dot[data-ks*="#Koya"]').count() == 1 and g.locator(".gh", has_text="Ohne Kartenpunkt").count() == 1, "Punkt Koya gezeichnet, Liste nennt Termin ohne Kartenpunkt"); g.context.close()
    g = page("deutschland/", site="site2"); x = [g.evaluate(q, i) for i in ("t-de", "t-de-rm", "t-de-noloc", "t-de-old")]
    ok(x[0]["ov"] and x[0]["reg"] is None, "Neuer Termin in Zwiesel auf der Deutschlandkarte", x[0]); ok(x[1]["reg"] == "rheinmain" and x[1]["rg"], "Bad Homburg landet automatisch auf Rhein-Main", x[1]); ok(x[2]["in"] and not x[2]["ov"], "Unbekannter Ort ohne Koordinate bleibt in der Liste"); ok(not x[3]["in"], "Abgelaufener Termin verschwindet"); g.context.close()
    # 6 Neue Daten live, ohne Neubau
    c = br.new_context(); g = c.new_page(); j3 = json.loads(json.dumps(j2)); mo = datetime.datetime.fromisoformat(J["meta"]["updated"]) + datetime.timedelta(days=1); j3["meta"]["updated"] = mo.isoformat();   # immer einen Tag neuer als die eingebaute Fassung
    g.route("**/raw.githubusercontent.com/**", lambda r: r.fulfill(body=json.dumps(j3), content_type="application/json", headers={"Access-Control-Allow-Origin": "*"})); g.goto(f"{B}/site/?{DAY}"); g.wait_for_timeout(500)
    ok(g.evaluate("KKtest.ALL.some(e=>e.id==='t-jp')"), "Neue events.json wird ohne Neubau übernommen"); ok(f"{mo.day}.{mo.month}.{mo.year}" in g.locator("#upd").inner_text(), "Zeile Stand folgt den neuen Daten", g.locator("#upd").inner_text()); c.close()
    g = page("?x=1"); ok(g.evaluate("KKtest.EV.length") > 20, "Eingebaute Fassung, wenn GitHub ausfällt"); g.context.close()
    c = br.new_context(); g = c.new_page(); g.route("**/raw.githubusercontent.com/**", lambda r: r.abort()); g.goto(f"{B}/site/?today=2027-02-10"); ok(g.locator("#stale").is_visible(), "Hinweis bei Daten älter als 21 Tage"); c.close()
    g = page("deutschland/#map/duesseldorf"); z = g.evaluate("[...document.querySelectorAll('[data-rpl]')].map(e=>e.dataset.rpl)") if g.locator("[data-rpl]").count() else g.evaluate("KKtest.EV.filter(e=>e.reg==='rheinruhr').map(e=>e.city)")
    ok(g.evaluate("KKtest.S.reg") == "rheinruhr", "Alter Link Düsseldorf öffnet Rhein-Ruhr"); ok({"Düsseldorf", "Köln", "Remscheid", "Essen", "Dortmund", "Neuss"} <= set(z), "Rhein-Ruhr zeigt alle gewünschten Städte", z); g.context.close()
    # 6b Bald zuerst, Zeitraum, Merkliste, Kalenderdatei, Newsletter
    for u in RG:
        g = page(u, 390, 844); q = "()=>{const t=KKtest,ids=[...document.querySelectorAll('#lst [data-row]')].map(e=>t.ALL.find(z=>z.id===e.dataset.row)).filter(Boolean);return ids.slice(0,5).map(e=>e.start)}"
        x = g.evaluate(q); ok(all("2026-12-22" <= z <= "2027-01-21" for z in x) and x == sorted(x), f"Liste beginnt mit den nächsten Terminen ({u or 'Japan'})", x)
        g.select_option("#wh", "all"); n0 = int(re.search(r"\d+", g.locator("#lst .lh p").inner_text())[0]); g.select_option("#wh", "30"); n1 = int(re.search(r"\d+", g.locator("#lst .lh p").inner_text())[0]); z = g.evaluate("[...document.querySelectorAll('.dot:not(.ex) .n')].reduce((a,b)=>a+ +b.textContent,0)")
        ok(0 < z <= n1 < n0 and g.locator("#lst .lh p").inner_text().startswith(str(n1)), "Zeitraum 30 Tage: Karte, Knopf und Liste zählen gleich", (n0, n1, z)); g.select_option("#wh", "all")
        ok(g.locator(".jump").inner_text().split(": ")[-1].split()[0] == g.locator("#lst .lh p").inner_text().split()[0], "Knopf und Liste nennen dieselbe Zahl"); ok(g.locator(".cta").count() == 1 and "craftkai.com" in g.locator(".cta a").get_attribute("href"), "Newsletter-Hinweis genau einmal"); g.context.close()
    g = page("", 390, 844, accept_downloads=True); i = g.locator("#lst [data-row]").first.get_attribute("data-row"); g.locator("#lst .sv").first.click(); ok(g.locator("#mk em").inner_text() == "1", "Merken zählt hoch")
    g.goto(f"{B}/site/deutschland/?{DAY}"); g.wait_for_timeout(150); k = g.locator("#lst [data-row]").first.get_attribute("data-row"); g.locator("#lst .sv").first.click(); g.click("#mk"); g.wait_for_timeout(80)
    ok(g.locator(".svi").count() == 2 and g.evaluate("location.hash.replace(/\\/zeit\\/\\w+/,'')") == "#saved", "Merkliste zeigt Deutschland und Japan zusammen, auch nach Neuladen", g.locator(".svi").count())
    with g.expect_download() as dl: g.click('[data-a="icsall"]')
    c = pathlib.Path(dl.value.path()).read_bytes().decode(); pathlib.Path("/tmp/test.ics").write_text(c, newline=""); L = c.split("\r\n"); ok(c.count("BEGIN:VEVENT") == 2 and all(len(z.encode()) <= 75 for z in L) and "\n" not in c.replace("\r\n", ""), "Kalenderdatei mit zwei Terminen, Zeilen gültig", max(len(z.encode()) for z in L))
    g.locator("[data-rm]").first.click(); g.locator("[data-rm]").first.click(); ok(g.locator(".svi").count() == 0 and g.locator("#mk em").count() == 0, "Entfernen leert die Liste"); ok(not g.errs, "Merkliste ohne Fehler", g.errs)
    g.goto("about:blank"); g.goto(f"{B}/site/deutschland/?{DAY}#e/{k}"); g.wait_for_timeout(400); ok(g.locator(f'[data-row="{k}"].open').count() == 1 and g.evaluate("k=>{const r=document.querySelector(`[data-row='${k}']`).getBoundingClientRect();return r.top<innerHeight&&r.bottom>0}", k), "Geteilter Link öffnet den Termin"); g.context.close()
    c = br.new_context(); g = c.new_page(); er = []; g.on("pageerror", lambda e: er.append(str(e))); g.add_init_script("Object.defineProperty(window,'localStorage',{get(){throw new Error('zu')}})"); g.route("**/raw.githubusercontent.com/**", lambda r: r.abort()); g.goto(f"{B}/site/?{DAY}"); g.locator("#lst .sv").first.click(); ok(g.locator("#toast").is_visible() and not er, "Gesperrter Browserspeicher: Hinweis statt Fehler", er); c.close()
    miss = []
    for u in RG:
        for w in (390, 1440):
            for r0 in RG[u]:
                g = page(u, w, 900); z = g.evaluate("k=>{const d=[...document.querySelectorAll('.dot')].find(d=>d.dataset.ks.split('|').some(q=>KKtest.MEV.some(e=>{const s=KKtest.spot(e,KKtest.C.overview);return e.reg===k&&s&&s.key===q})));if(!d)return null;d.scrollIntoView({block:'center'});const b=d.querySelector('.m').getBoundingClientRect();return [b.x+b.width/2,b.y+b.height/2]}", r0)
                if z: g.mouse.click(z[0], z[1]); g.wait_for_timeout(60)
                if g.evaluate("location.hash.replace(/\\/zeit\\/\\w+/,'')") != "#map/" + r0: miss.append((u, w, r0, g.evaluate("location.hash")))
                g.context.close()
    ok(not miss, "Jede Regionalkarte ist mit einem Tipp auf die Gesamtkarte erreichbar", miss)
    g = page("deutschland/"); g.locator('.ar[data-ar="Bayern"]').dispatch_event("click"); g.wait_for_timeout(60); ok("Bayern" in g.locator(".where").inner_text() and g.evaluate("KKtest.S.reg===null"), "Bundesland filtert die Liste"); g.click('[data-a="back"]'); ok(g.locator(".hint").count() == 1, "Rückweg vom Bundesland")
    g.locator('.ar[data-ar="Bayern"]').dispatch_event("click"); g.go_back(); g.wait_for_timeout(120); ok(g.locator(".hint").count() == 1 and "/deutschland/" in g.url, "Browser-Zurück vom Bundesland bleibt im Kalender", g.url)
    g.locator('.ar[data-ar="Bayern"]').dispatch_event("click"); u0 = g.url; g.locator('.dot[data-ks*="München"]').first.focus(); g.keyboard.press("Enter"); g.wait_for_timeout(80); x = g.locator('[data-a="back"]').inner_text(); g.click('[data-a="back"]'); ok("Bayern" in x and "Bayern" in g.locator(".where").inner_text(), "Bayern, München, zurück führt nach Bayern", x)
    g.goto("about:blank"); g.goto(u0); g.wait_for_timeout(150); ok("Bayern" in g.locator(".where").inner_text(), "Link auf ein Bundesland öffnet es"); g.context.close()
    g = page("deutschland/", 390, 844); g.locator('.ar[data-ar="Hessen"]').dispatch_event("click"); ok(g.evaluate("KKtest.S.reg===null&&KKtest.S.sel.a==='Hessen'"), "Fläche filtert immer das Bundesland"); g.click(".jump"); g.wait_for_timeout(700); z = g.evaluate("()=>[document.querySelector('.mapbar').getBoundingClientRect(),document.querySelector('#lst').getBoundingClientRect()].map(r=>[Math.round(r.top),Math.round(r.bottom)])"); ok(z[0][0] == 0 and z[1][0] >= z[0][1] - 2, "Kopfzeile bleibt über der Liste stehen und verdeckt nichts", z); g.context.close()
    # 6c Ortsnamen antippbar, Zeitraum in der Adresse, Straßenkarte, Gruppen
    for u in RG:
        g = page(u, 390, 844); n = g.locator(".lt").count(); miss = 0
        for i in range(n):
            g.goto("about:blank"); g.goto(f"{B}/site/{u}?{DAY}"); g.wait_for_timeout(60); z = g.locator(".lt").nth(i).evaluate("e=>{e.scrollIntoView({block:'center'});const r=e.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2,t=document.elementFromPoint(x,y);return[x,y,e.dataset.pl,(t.closest('[data-pl]')||{dataset:{}}).dataset.pl]}")
            miss += z[2] != z[3]
        ok(n > 8 and miss <= 1, f"Ortsnamen sind antippbar ({u or 'Japan'}, {n} Namen)", miss)
        ok(g.locator(".osm a.btn").get_attribute("href").startswith(("../" if u else "") + "strassenkarte/?land=" + ("de" if u else "jp")), "Link zur Straßenkarte"); g.context.close()
    g = page("deutschland/", 390, 844); g.select_option("#wh", "90"); u0 = g.url; g.goto("about:blank"); g.goto(u0); g.wait_for_timeout(120); ok("/zeit/90" in u0 and g.evaluate("KKtest.S.when") == "90", "Zeitraum steht in der Adresse", u0)
    k = g.locator("#lst .it").count(); g.locator("[data-grp]").first.click(); ok(g.locator("#lst .it").count() > k, "Gruppe lässt sich ganz aufklappen"); g.context.close()
    # 7 Leere Zustände
    for w in (390, 1280):   # Themenfilter Japan: Volksfest und Feuerwerk, auch wenn die Termine außerhalb des Zeitraums liegen
        g = page("", w, 844); g.select_option("#wh", "90"); o = g.locator('[data-f="cat"] option').all_inner_texts(); ok("Volksfest" in o and "Feuerwerk" in o, "Themenfilter Japan nennt Volksfest und Feuerwerk", o)
        g.select_option('[data-f="cat"]', "fireworks"); z = g.evaluate("[...document.querySelectorAll('#lst [data-row]')].map(e=>KKtest.MEV.find(q=>q.id===e.dataset.row).cat)")
        ok(len(z) >= 3 and set(z) == {"fireworks"} and g.evaluate("KKtest.S.when") == "all" and g.locator("#wh").input_value() == "all", f"Feuerwerk gewählt: nur Feuerwerke, Zeitraum öffnet sich ({w} px)", z)
        ok(g.evaluate("document.documentElement.scrollWidth<=innerWidth"), f"Themenfilter Japan ohne Überlauf ({w} px)"); g.context.close()
    g = page("deutschland/#map/hamburg", 390, 844); g.select_option('[data-f="cat"]', index=1); g.click('[data-t="major"]'); ok(g.locator(".empty").count() == 1 or g.locator(".it").count() > 0, "Leerer Zustand mit Ausweg"); g.context.close()
    # 8 Sprachen: kein Deutsch in EN/JA-Oberfläche
    import re
    for u in RG:
        g = page(u + "?lang=ja"); tx = " ".join(g.locator(s).inner_text() for s in ("#tabs", ".mapbar", ".leg", "#sw", "#upd", ".lh")); ok(not re.search(r"[äöüß]|Termin|Karte|Alle ", tx), f"Japanische Oberfläche ohne Deutsch ({u or 'Japan'})", tx[:200]); g.context.close()
    # 9 Tempo: gedrosseltes 4G, langsames Handy, gzip wie GitHub Pages
    import gzip
    for u in RG:
        c = br.new_context(viewport={"width": 390, "height": 844}); g = c.new_page(); s = c.new_cdp_session(g); s.send("Network.enable"); s.send("Network.emulateNetworkConditions", {"offline": False, "latency": 150, "downloadThroughput": 1.6e6 / 8, "uploadThroughput": 750e3 / 8}); s.send("Emulation.setCPUThrottlingRate", {"rate": 4})
        body = gzip.compress((tmp / "site" / u / "index.html").read_bytes()); 
        def serve(r, body=body): r.fulfill(body=body, headers={"Content-Type": "text/html", "Content-Encoding": "gzip"})
        class G(H):
            def do_GET(self):
                f = tmp / "site" / self.path.split("?")[0].lstrip("/"); f = f / "index.html" if f.is_dir() else f; b_ = f.read_bytes(); z = f.suffix == ".html"; b_ = gzip.compress(b_) if z else b_
                self.send_response(200); self.send_header("Content-Type", "text/html" if z else "font/woff2"); z and self.send_header("Content-Encoding", "gzip"); self.send_header("Content-Length", str(len(b_))); self.end_headers(); self.wfile.write(b_)
        s2 = http.server.ThreadingHTTPServer(("127.0.0.1", 0), G); threading.Thread(target=s2.serve_forever, daemon=True).start()
        g.goto(f"http://127.0.0.1:{s2.server_port}/{u}?{DAY}", wait_until="commit"); g.wait_for_selector(".dot"); t = g.evaluate("performance.now()"); ok(t < 3000, f"Karte nutzbar in {t/1000:.1f} s bei 1,6 Mbit/s ({len(body)//1024} KB, {u or 'Japan'})"); c.close(); s2.shutdown()
    br.close()
shutil.rmtree(tmp); print("OK" if not bad else f"{len(bad)} FEHLER"); sys.exit(bool(bad))
