#!/usr/bin/env python3
"""Prüft die lesbare Fassung (shared/lesbar.py): Terminliste im HTML, Listenseiten, Sitemap, strukturierte Daten.

    python3 shared/test_lesbar.py --de <koyomi-events/data/events.json> [--ohne-browser]

Ohne Browser läuft die Prüfung in wenigen Sekunden und ohne Fremdpakete, so nutzt sie auch .github/workflows/seiten.yml.
"""
import argparse, functools, html, http.server, json, pathlib, re, sys, threading, xml.etree.ElementTree as ET
from html.parser import HTMLParser
ROOT = pathlib.Path(__file__).resolve().parent.parent; DOCS = ROOT / "docs"; U = "https://calendar.craftkai.com/"
ap = argparse.ArgumentParser(); ap.add_argument("--de", required=True); ap.add_argument("--ohne-browser", action="store_true"); a = ap.parse_args(); bad = []
def ok(c, t, i=""): print("OK    " if c else "FEHLER", t, "" if c else str(i)[:600]); c or bad.append(t)
class P(HTMLParser):
    """Text, Links und Anker, wie ein Crawler ohne JavaScript sie sieht"""
    def __init__(s, f): super().__init__(); s.t, s.h, s.id, s.off, s.ld, s.meta, s.alt = [], [], set(), None, [], {}, {}; s.feed(f.read_text(encoding="utf-8")); s.text = re.sub(r"\s+", " ", " ".join(s.t))
    def handle_starttag(s, t, at):
        d = dict(at); s.id.add(d.get("id")); s.off = (t, d.get("type")) if t in ("script", "style", "noscript") else s.off
        if t == "a" and d.get("href"): s.h.append(d["href"])
        if t == "meta": s.meta[d.get("name") or d.get("property")] = d.get("content")
        if t == "link" and d.get("rel") == "canonical": s.meta["canonical"] = d["href"]
        if t == "link" and d.get("hreflang"): s.alt[d["hreflang"]] = d["href"]
    def handle_endtag(s, t): s.off = None if s.off and s.off[0] == t else s.off
    def handle_data(s, d):
        if s.off and s.off[1] == "application/ld+json": s.ld.append(json.loads(d))
        elif not s.off: s.t.append(d)
D = {"de": json.load(open(a.de)), "jp": json.load(open(ROOT / "data/events.json"))}
G = {f.relative_to(DOCS).parent.as_posix().replace(".", "", 1): P(f) for f in DOCS.rglob("index.html") if f.relative_to(DOCS).parts[0] not in ("archiv", "melden", "neu", "strassenkarte")}
G = {(k + "/" if k else ""): v for k, v in G.items()}; LIST = {k: v for k, v in G.items() if k not in ("", "deutschland/")}
HOME = {"jp": {"de": "termine/", "en": "en/", "ja": "ja/"}, "de": {"de": "deutschland/termine/", "en": "en/germany/", "ja": "ja/germany/"}}
sq = lambda s: re.sub(r"\s+", " ", s).strip()
import datetime; far = (datetime.date.today() + datetime.timedelta(1)).isoformat()   # Termine, die heute enden, dürfen fehlen oder da sein
for k, app in (("jp", ""), ("de", "deutschland/")):
    ev = [e for e in D[k]["events"] if (e.get("end") or e["start"]) >= far and e.get("status") != "cancelled"]
    miss = [e["id"] for e in ev if sq(e["title"]["de"]) not in G[app].text]; ok(not miss, f"{k}: alle {len(ev)} Termine ohne JavaScript im Kalender lesbar", miss)
    for l, p in HOME[k].items():
        miss = [e["id"] for e in ev if sq(e["title"].get(l) or e["title"]["en"]) not in G[p].text or e["id"] not in G[p].id]; ok(not miss, f"{k} {l}: alle Termine auf {p}", miss)
    old = {e["id"] for e in D[k]["events"] if (e.get("end") or e["start"]) < (datetime.date.today() - datetime.timedelta(1)).isoformat()}; ok(not any(old & G[p].id for p in HOME[k].values()), f"{k}: keine abgelaufenen Termine", old & G[HOME[k]["de"]].id)
dead = []
for k, g in G.items():
    for h in set(g.h):
        if re.match(r"[a-z]+:", h): continue
        q, _, an = h.partition("#"); q = q.split("?")[0]; z = (DOCS / k / q).resolve() if q else (DOCS / k).resolve()
        if not (z / "index.html").exists(): dead.append((k, h)); continue
        r = z.relative_to(DOCS).as_posix(); r = "" if r == "." else r + "/"
        if an and r in LIST and an not in LIST[r].id: dead.append((k, h))
ok(not dead, f"alle Links in {len(G)} Seiten führen ans Ziel", dead[:8])
ok(all(g.meta["canonical"] == U + k for k, g in LIST.items()), "jede Listenseite nennt sich selbst als Adresse")
rec = [(k, l, v) for k, g in LIST.items() for l, v in g.alt.items() if l != "x-default" and U + k not in G[v[len(U):]].alt.values()]; ok(not rec, "Sprachfassungen verweisen gegenseitig aufeinander", rec[:5])
leer = lambda g: "noindex" in (g.meta.get("robots") or ""); sm = [e.text[len(U):] for e in ET.parse(DOCS / "sitemap.xml").iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
ok(len(sm) == len(set(sm)) and set(sm) == {k for k, g in G.items() if not leer(g)}, f"Sitemap nennt genau die {len(sm)} Seiten mit Inhalt", set(sm) ^ {k for k, g in G.items() if not leer(g)})
ok(all(10 < len(g.meta["description"]) < 320 for g in G.values()), "jede Seite hat eine Beschreibung"); n = 0; no = []
for k, g in LIST.items():
    st = {e["id"]: e for d in D.values() for e in d["events"]}
    for e in (q for z in g.ld for q in z["@graph"] if q["@type"] == "Event"):
        n += 1; o = st[e["@id"].split("#")[1]]
        if o["date_status"] not in ("confirmed", "until") or (e["startDate"], e["endDate"]) != (o["start"], o.get("end") or o["start"]) or not e["location"]["name"]: no.append(e["@id"])
ok(n > 100 and not no, f"{n} strukturierte Termine: nur bestätigte, Daten stimmen mit events.json überein", no[:5])
ds = [(k, m[0]) for k, g in G.items() for m in re.finditer(r".{15}[–—].{15}", g.text)]; ok(not ds, "keine Gedankenstriche", ds[:8])
lang = [k for k, g in LIST.items() if k.startswith(("en/", "ja/")) and re.search(r"\b(Termine|Veranstaltungen|Großereignis|vorläufig|beginnt|Uhr)\b", g.text)]; ok(not lang, "kein Deutsch in den englischen und japanischen Seiten", lang[:5])
if not a.ohne_browser:
    from playwright.sync_api import sync_playwright
    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *x): pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H, directory=str(DOCS))); threading.Thread(target=srv.serve_forever, daemon=True).start(); B = f"http://127.0.0.1:{srv.server_port}/"
    import argparse as _; sys.path.insert(0, str(ROOT / "shared")); sys.dont_write_bytecode = True; import lesbar
    J = lambda p: json.loads((ROOT / "shared" / p).read_text(encoding="utf-8"))
    with sync_playwright() as p:
        br = p.chromium.launch()
        def page(u, w=1280, h=900, **k): c = br.new_context(viewport={"width": w, "height": h}, **k); g = c.new_page(); g.errs = []; g.on("pageerror", lambda e: g.errs.append(str(e))); g.route("**/raw.githubusercontent.com/**", lambda r: r.abort()); g.goto(B + u); return g
        for k, app in (("jp", ""), ("de", "deutschland/")):
            g = page(app); ok(g.locator("#lesbar").count() == 0 and g.locator("#mapsvg").count() == 1 and not g.errs, f"{k}: im Browser ersetzt der Kalender die Liste", g.errs); L = lesbar.Land(k, J(f"config_{k}.json"), J(f"maps_{k}.json"), D[k], datetime.date.fromisoformat(g.evaluate("(()=>{const d=KKtest.TODAY||new Date();return d.getFullYear()+'-'+('0'+(d.getMonth()+1)).slice(-2)+'-'+('0'+d.getDate()).slice(-2)})()")))
            js = g.evaluate("Object.fromEntries(KKtest.ALL.map(e=>[e.id,e.reg]))"); df = [(e["id"], e["reg"], js[e["id"]]) for e in L.ev if e["reg"] != js[e["id"]]]; ok(not df, f"{k}: Regionen wie auf der Karte", df[:8]); g.context.close()
            for l in ("de", "en", "ja"):   # Datum und Ort wie im Kalender
                g = page(f"{app}?lang={l}#map/zeit/all"); g.evaluate("()=>{for(let i=0;i<9;i++){const b=document.querySelector('[data-grp]');if(!b)break;b.click()}}"); r = g.evaluate("Object.fromEntries([...document.querySelectorAll('#lst [data-row]')].map(e=>[e.dataset.row,[e.querySelector('.d').firstChild.textContent.trim(),e.querySelector('.p').textContent]]))")
                df = [(e["id"], lesbar.when(e, l), r[e["id"]][0]) for e in L.ev if e["id"] in r and lesbar.when(e, l) != r[e["id"]][0]]; ok(len([e for e in L.ev if e["id"] in r]) > .9 * len(L.ev) and not df, f"{k} {l}: Datumsangaben wie im Kalender ({len(r)} verglichen)", df[:5]); g.context.close()
        g = page("", java_script_enabled=False); ok(g.locator("#lesbar").is_visible(), "ohne JavaScript ist die Liste sichtbar"); g.context.close()
        over = []; er = []
        for u in LIST:
            if re.search(r"(januar|january|berlin|kansai|termine|en|ja|germany)/$", u):
                for w in (360, 1280):
                    g = page(u, w); er += g.errs
                    if g.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth"): over.append((u, w))
                    g.context.close()
        ok(not over and not er, "Listenseiten ohne seitliches Scrollen und ohne Fehler", (over, er)); br.close()
print("OK" if not bad else f"{len(bad)} FEHLER"); sys.exit(bool(bad))
