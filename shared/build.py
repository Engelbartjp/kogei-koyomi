#!/usr/bin/env python3
"""Baut beide Kalender aus EINER Vorlage (shared/template.html).

    python3 shared/build.py --de <koyomi-events/data/events.json>             # docs/index.html und docs/deutschland/index.html
    python3 shared/build.py --de <...> --out <Ordner>                         # woanders hin (Test)
    python3 shared/build.py --de <...> --preview <datei.html>                 # eine Datei mit beiden Ländern, zum Verschicken

Unterschiede der Länder stehen nur in shared/config_de.json und shared/config_jp.json, Grenzen in shared/maps_*.json.
Termine holt die Seite beim Öffnen von GitHub; die eingebaute Fassung ist nur die Reserve.
Dazu entsteht die lesbare Fassung für Suchmaschinen und KI-Suchen (shared/lesbar.py): Terminliste im HTML, Listenseiten je
Sprache, Region und Monat, sitemap.xml, robots.txt. Sie muss den Daten folgen, darum baut .github/workflows/seiten.yml
täglich und nach jeder Änderung neu. Von Hand bauen nur, wenn sich Vorlage, Konfiguration oder Karten ändern.
"""
import argparse, base64, datetime, json, pathlib, sys, zoneinfo
sys.dont_write_bytecode = True
import lesbar
ROOT = pathlib.Path(__file__).resolve().parent.parent; SH = ROOT / "shared"
ap = argparse.ArgumentParser(); ap.add_argument("--de", required=True); ap.add_argument("--jp", default=str(ROOT / "data/events.json")); ap.add_argument("--out", default=str(ROOT / "docs")); ap.add_argument("--preview"); ap.add_argument("--today", help="JJJJ-MM-TT, nur für Tests"); a = ap.parse_args()
J = lambda p: json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
DROP = {"source", "sources", "organizer", "last_checked", "note_internal", "craftkai_note", "tags", "parent", "geo_precision", "stops", "found_via"}   # nicht angezeigt oder intern
def slim(d):
    d = dict(d)
    for k in ("events", "radar", "permanent", "recurring"):
        if k in d: d[k] = [{q: v for q, v in e.items() if q not in DROP} for e in d[k]]
    d["highlights"] = {k: v for k, v in sorted(d.get("highlights", {}).items())[-8:]}
    return d
part = {k: {"config": J(SH / f"config_{k}.json"), "maps": J(SH / f"maps_{k}.json"), "data": slim(J(p))} for k, p in (("de", a.de), ("jp", a.jp))}
LAT = "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD"
EXT = "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+1E00-1E9F,U+1EF2-1EFF,U+20A0-20AB,U+20AD-20C0"
def fonts(base):
    src = (lambda f: "data:font/woff2;base64," + base64.b64encode((ROOT / "docs/fonts" / f).read_bytes()).decode()) if base is None else (lambda f: base + f)
    ff = lambda fam, w, f, u: f'@font-face{{font-family:"{fam}";font-weight:{w};font-display:swap;src:url({src(f)}) format("woff2")' + (f";unicode-range:{u}" if u else "") + "}\n"
    s = ""
    for n, u in (("latin", LAT), ("latin-ext", EXT)):
        if base is None and n == "latin-ext": continue
        s += ff("Fraunces", "100 900", f"fraunces-{n}-wght-normal.woff2", u) + "".join(ff("Inter Tight", w, f"inter-tight-{n}-{w}-normal.woff2", u) for w in (400, 500, 600))
    return s + ff("Craftkai Kanji", "400 600", "noto-serif-jp-logo.woff2", "U+66A6,U+4F1A")
tpl = (SH / "template.html").read_text(encoding="utf-8")
def page(bundle, cfg, base, links, liste=""):
    blob = json.dumps(bundle, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    s = tpl.replace("__TITLE__", cfg["title"]["de"]).replace("__DESC__", cfg["tagline"]["de"] + " Alle zwei Wochen aktualisiert.").replace("__HEADLINKS__", links).replace("/*__FONTS__*/", fonts(base)).replace("__LESBAR__", liste)
    return s.replace("/*__BUNDLE__*/null", blob)
BASE = {"jp": {"de": "deutschland/"}, "de": {"jp": "../"}}
if a.preview:
    h = page({"start": "de", "preview": True, "base": BASE, **part}, part["de"]["config"], None, '<meta name="robots" content="noindex">')
    pathlib.Path(a.preview).write_text(h, encoding="utf-8"); print("wrote", a.preview, len(h.encode()) // 1024, "KB")
else:
    U = "https://calendar.craftkai.com/"
    heute = lambda k: datetime.date.fromisoformat(a.today) if a.today else datetime.datetime.now(zoneinfo.ZoneInfo(part[k]["config"]["tz"])).date()
    land = {k: lesbar.Land(k, part[k]["config"], part[k]["maps"], J(q), heute(k)) for k, q in (("jp", a.jp), ("de", a.de))}
    if min(len(z.ev) for z in land.values()) < 10: sys.exit("Abbruch: weniger als 10 kommende Termine, die Daten sind wohl unvollständig")
    for k, rel, fb in (("jp", "", "fonts/"), ("de", "deutschland/", "../fonts/")):
        og = {"de": ("Japan in Deutschland: Termine auf einer Karte", "Ausstellungen, Feste, Märkte, Konzerte und Messen mit Japanbezug."), "jp": ("Handwerk in Japan: Märkte, Werkstätten, Feste auf einer Karte", "Der Craftkai-Kalender für Reisende, die Handwerk erleben wollen.")}[k]
        meta = "".join(f'<meta property="og:{a_}" content="{b_}">\n' for a_, b_ in (("type", "website"), ("site_name", "Craftkai"), ("title", og[0]), ("description", og[1]), ("url", U + rel), ("image", f"{U}bilder/teilen-{k}.png"), ("image:width", "1200"), ("image:height", "630"))) + '<meta name="twitter:card" content="summary_large_image">\n'
        links = meta + f'<link rel="canonical" href="{U}{rel}">\n<link rel="preload" href="{fb}inter-tight-latin-500-normal.woff2" as="font" type="font/woff2" crossorigin>\n<link rel="preconnect" href="https://raw.githubusercontent.com" crossorigin>'
        h = page({"start": k, "base": BASE, k: part[k]}, part[k]["config"], fb, links, lesbar.block(land[k]))
        p = pathlib.Path(a.out) / rel / "index.html"; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(h, encoding="utf-8"); print("wrote", p, len(h.encode()) // 1024, "KB")
    print("wrote", lesbar.pages(land.values(), a.out, fonts), "Listenseiten, sitemap.xml, robots.txt")
