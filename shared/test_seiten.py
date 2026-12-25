#!/usr/bin/env python3
"""Prüft Straßenkarte, „Was ist neu“, „Vergangene und abgesagte Termine“ und „Termin melden“ im echten Browser, ohne Internet (Kartenbilder sind gesperrt, die Orte müssen trotzdem erscheinen).

    python3 shared/test_seiten.py --de <Ordner koyomi-events> [--bilder <Ordner>]
"""
import argparse, functools, http.server, json, pathlib, sys, threading, urllib.parse
from playwright.sync_api import sync_playwright
ROOT = pathlib.Path(__file__).resolve().parent.parent; ap = argparse.ArgumentParser(); ap.add_argument("--de", required=True); ap.add_argument("--bilder"); a = ap.parse_args(); bad = []
def ok(c, t, i=""): print("OK    " if c else "FEHLER", t, "" if c else i); c or bad.append(t)
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *x): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H, directory=str(ROOT / "docs"))); threading.Thread(target=srv.serve_forever, daemon=True).start(); B = f"http://127.0.0.1:{srv.server_port}/"
def raw(r):
    u = r.request.url.split("?")[0]; p = (pathlib.Path(a.de) if "koyomi-events" in u else ROOT) / u.split("/main/")[1]
    if not p.exists(): r.fulfill(status=404, headers={"Access-Control-Allow-Origin": "*"}); return
    r.fulfill(body=p.read_text(encoding="utf-8"), content_type="application/json", headers={"Access-Control-Allow-Origin": "*"})
STIL = json.dumps({"version": 8, "sources": {}, "layers": [{"id": "b", "type": "background", "paint": {"background-color": "#e9e2d6"}}]})
with sync_playwright() as p:
    br = p.chromium.launch(args=["--use-gl=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"])
    for w in (390, 1280):
        for land in ("de", "jp"):
            for l in ("de", "en", "ja"):
                c = br.new_context(viewport={"width": w, "height": 844}); g = c.new_page(); er = []; g.on("pageerror", lambda e: er.append(str(e))); c.route("**/raw.githubusercontent.com/**", raw); c.route("**/tiles.openfreemap.org/**", lambda r: r.fulfill(body=STIL, content_type="application/json", headers={"Access-Control-Allow-Origin": "*"}))
                g.goto(f"{B}strassenkarte/?land={land}&lang={l}&ok=1&today=2026-12-23"); g.wait_for_selector(".pin", timeout=15000); n = g.evaluate("KK.P.length"); ev = g.evaluate("KK.P.reduce((s,o)=>s+o.ev.length,0)+KK.OFF.length")
                D = json.loads(((pathlib.Path(a.de) if land == "de" else ROOT) / "data/events.json").read_text()); soll = sum(1 for e in D["events"] if e["end"] >= "2026-12-23" and e.get("status") != "cancelled")
                ok(ev == soll and g.locator(".pl").count() == n, f"{land} {l} {w}: alle {soll} Termine auf Karte oder in der Liste, {n} Orte", (ev, soll))
                if a.bilder and l == "de": g.screenshot(path=f"{a.bilder}/sk-{land}-{w}.png")
                g.locator(".pl").nth(3).click(); g.wait_for_timeout(400); ok(g.locator(".maplibregl-popup h2").count() == 1 and g.evaluate("document.documentElement.scrollWidth<=innerWidth"), f"{land} {l} {w}: Ort öffnet sich, kein Querscrollen")
                if a.bilder and l == "de": g.screenshot(path=f"{a.bilder}/sk-{land}-{w}-ort.png")
                g.goto(f"{B}neu/?land={land}&lang={l}"); g.wait_for_selector("#o li"); ok(g.evaluate("document.documentElement.scrollWidth<=innerWidth"), f"{land} {l} {w}: Was ist neu, {g.locator('#o li').count()} Einträge")
                if a.bilder and l == "de": g.screenshot(path=f"{a.bilder}/neu-{land}-{w}.png")
                g.goto(f"{B}archiv/?land={land}&lang={l}&today=2027-02-15"); g.wait_for_selector("#o li")
                while g.locator("#mo").count(): g.click("#mo")
                E = {e["id"]: e for f in [*sorted(((pathlib.Path(a.de) if land == "de" else ROOT) / "data/archive").glob("20*.json")), (pathlib.Path(a.de) if land == "de" else ROOT) / "data/events.json"] for e in json.loads(f.read_text())["events"]}
                soll = sum(1 for e in E.values() if e.get("status") == "cancelled" or (e.get("end") or e["start"]) < "2027-02-15"); ok(g.locator("#o li").count() == soll and g.evaluate("document.documentElement.scrollWidth<=innerWidth"), f"{land} {l} {w}: Vergangene und abgesagte, {soll} Einträge", g.locator("#o li").count())
                if a.bilder and l == "de": g.goto(f"{B}archiv/?land={land}&lang={l}"); g.wait_for_selector("#o li"); g.screenshot(path=f"{a.bilder}/archiv-{land}-{w}.png")
                post = []; gut = [False]; c.route("**/script.google.com/**", lambda r: (post.append(dict(urllib.parse.parse_qsl(r.request.post_data or ""))), r.fulfill(body=json.dumps({"ok": gut[0]}), content_type="application/json", headers={"Access-Control-Allow-Origin": "*"})))   # nie echt senden
                g.goto(f"{B}melden/?land={land}&lang={l}"); g.click("#f .p"); leer = g.locator("#err").is_visible() and not post; [g.fill("#" + k, v) for k, v in dict(titel="Test", beginn="2027-05-01", stadt="Kassel", link="https://example.org/a").items()]; g.click("#f .p"); g.wait_for_selector("#tx"); notfall = "https://example.org/a" in g.input_value("#tx")
                gut[0] = True; g.click("#f .p"); g.wait_for_selector("#ne"); ok(leer and notfall and len(post) == 2 and post[1]["link"] == "https://example.org/a" and post[1]["land"] == land and post[1]["sprache"] == l and "zeit" in post[1] and g.evaluate("document.documentElement.scrollWidth<=innerWidth"), f"{land} {l} {w}: Termin melden", post)
                ok(not er, "keine Skriptfehler", er); c.close()
    PNG = __import__("base64").b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mN88eLFfwAJcAPYbcVgfwAAAABJRU5ErkJggg==")
    for land in ("de", "jp"):   # Ersatzkarte ohne WebGL
        c = br.new_context(viewport={"width": 1280, "height": 800}); g = c.new_page(); er = []; g.on("pageerror", lambda e: er.append(str(e))); c.route("**/raw.githubusercontent.com/**", raw); c.route("**/tile.openstreetmap.org/**", lambda r: r.fulfill(body=PNG, content_type="image/png"))
        g.goto(f"{B}strassenkarte/?land={land}&ok=1&einfach=1&today=2026-12-23"); g.wait_for_selector(".pin"); n = g.locator(".pin").count(); g.locator(".pl").nth(3).click(); g.wait_for_timeout(500); ok(n > 8 and g.locator(".maplibregl-popup-content h2").count() == 1 and not er, f"{land}: Ersatzkarte ohne Grafikbeschleunigung, {n} Punkte", er); c.close()
    c = br.new_context(viewport={"width": 390, "height": 844}); g = c.new_page(); c.route("**/raw.githubusercontent.com/**", raw); hit = []; c.route("**/tiles.openfreemap.org/**", lambda r: (hit.append(1), r.abort())); g.goto(B + "strassenkarte/?land=de"); g.wait_for_selector(".pl"); g.wait_for_timeout(500); ok(g.locator("#gate").is_visible() and not hit, "Direktaufruf lädt nichts von Dritten vor dem Klick")
    g.click("#go"); g.wait_for_selector(".pin"); g.wait_for_timeout(800); ok(g.locator("#err").is_visible() and g.locator(".pin").count() > 0, "Kartendienst weg: Hinweis erscheint, Orte bleiben"); br.close()
print("OK" if not bad else f"{len(bad)} FEHLER"); sys.exit(bool(bad))
