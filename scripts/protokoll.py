#!/usr/bin/env python3
"""Änderungsprotokoll des Kalenders: vergleicht den letzten dokumentierten Stand mit data/events.json.

    python3 scripts/protokoll.py --wer Agent --grund "Zweiwöchentlicher Lauf"    # vor jedem Commit, der events.json ändert
    python3 scripts/protokoll.py --seite "Karte startet mit 30 Tagen"            # zusätzlich: Änderung an der Seite selbst (nur kogei-koyomi)
    python3 scripts/protokoll.py --pruefen                                       # endet mit OK, wenn alles dokumentiert ist (läuft in validate.py)

Ergebnis: data/aenderungen.json (liest die Seite „Was ist neu“) und AENDERUNGEN.md (zum Lesen). Beides nie von Hand ändern.
Der Vergleichsstand ist die Prüfsumme in "stand". So geht auch dann nichts verloren, wenn ein Lauf das Protokoll vergessen hat.
"""
import argparse, json, pathlib, subprocess, sys
from datetime import datetime
from zoneinfo import ZoneInfo
R = pathlib.Path(__file__).resolve().parent.parent; F = R / "data/aenderungen.json"; E = R / "data/events.json"
ap = argparse.ArgumentParser(); ap.add_argument("--wer", default="Agent", choices=["Agent", "Gerd", "Claude"]); ap.add_argument("--grund", default=""); ap.add_argument("--seite", action="append", default=[])
ap.add_argument("--pruefen", action="store_true"); ap.add_argument("--aufbau", action="store_true", help="einmalig: Verlauf aus der Versionsgeschichte nachtragen"); a = ap.parse_args()
git = lambda *x: subprocess.run(["git", "-C", str(R), *x], capture_output=True, text=True)
FELD = {"start": "Beginn", "end": "Ende", "date_status": "Status", "city": "Stadt", "venue": "Ort", "address": "Adresse", "time": "Uhrzeit", "price": "Preis", "admission": "Preis", "url": "Quelle", "status": "Hinweis", "title": "Titel", "tip_until": "Tipp bis"}
flach = lambda v: (v.get("de") or v.get("en") or v.get("ja") or "") if isinstance(v, dict) else ("" if v is None else str(v))
def stand(): return git("hash-object", str(E)).stdout.strip()
def kurz(e): return {k: v for k, v in {"id": e["id"], "titel": e.get("title"), "start": e.get("start"), "ende": e.get("end"), "ort": flach(e.get("city")), "url": e.get("url")}.items() if v}
def vergleich(alt, neu, tag):
    A, N = ({k: {e["id"]: e for e in d.get(k, []) if e.get("id")} for k in ("events", "radar")} for d in (alt, neu)); z = {}
    def put(k, v): z.setdefault(k, []).append(v)
    for i, e in N["events"].items():
        if i not in A["events"]: put("neu", {**kurz(e), **({"aus_radar": True} if i in A["radar"] else {})}); continue
        o = A["events"][i]; d = [{"feld": n, "alt": flach(o.get(k)), "neu": flach(e.get(k))} for k, n in FELD.items() if flach(o.get(k)) != flach(e.get(k))]
        if not d: continue
        art = "abgesagt" if e.get("status") == "cancelled" and o.get("status") != "cancelled" else "verschoben" if any(x["feld"] in ("Beginn", "Ende") for x in d) else "geaendert"
        put(art, {**kurz(e), "details": d})
    for i, e in A["events"].items():
        if i not in N["events"] and str(e.get("end") or e.get("start")) >= tag: put("entfernt", kurz(e))   # Abgelaufenes ist keine Änderung
    r = [len([i for i in N["radar"] if i not in A["radar"]]), len([i for i in A["radar"] if i not in N["radar"]])]
    if any(r): z["radar"] = {"neu": r[0], "weg": r[1]}
    return z
P = json.loads(F.read_text(encoding="utf-8")) if F.exists() else {"stand": "", "eintraege": []}
if a.pruefen:
    ok = P["stand"] == stand(); print("OK" if ok else "FEHLER: events.json geändert, aber nicht im Protokoll. Bitte python3 scripts/protokoll.py --wer … --grund \"…\" ausführen."); sys.exit(not ok)
if a.aufbau:
    P = {"stand": "", "eintraege": []}; prev = None
    for z in git("log", "--reverse", "--format=%H\t%cI\t%s", "--", "data/events.json").stdout.splitlines():
        h, zeit, s = z.split("\t", 2); zeit = datetime.fromisoformat(zeit).astimezone(ZoneInfo("Europe/Berlin")).isoformat()
        try: cur = json.loads(git("show", f"{h}:data/events.json").stdout)
        except ValueError: continue
        d = vergleich(prev, cur, zeit[:10]) if prev else {"start": len(cur.get("events", []))}
        if d: P["eintraege"].insert(0, {"zeit": zeit[:16], "wer": "Agent", "grund": s.replace("—", ",").replace("–", " bis "), **d})
        prev = cur; P["stand"] = git("rev-parse", f"{h}:data/events.json").stdout.strip()
    for z in git("log", "--format=%cI\t%s", "--", "shared/template.html", "scripts/page.template.html").stdout.splitlines():
        zeit, s = z.split("\t", 1); zeit = datetime.fromisoformat(zeit).astimezone(ZoneInfo("Europe/Berlin")).isoformat()[:16]; v = [e for e in P["eintraege"] if e["zeit"] == zeit]
        if v: v[0]["seite"] = [s.replace("—", ",")]
        else: P["eintraege"].append({"zeit": zeit, "wer": "Claude", "grund": "", "seite": [s.replace("—", ",")]})
    P["eintraege"].sort(key=lambda e: e["zeit"], reverse=True)
neu = json.loads(E.read_text(encoding="utf-8")); alt = None
if P["stand"] != stand():
    for ref in (P["stand"], "HEAD:data/events.json"):
        q = git("cat-file", "-p", ref) if ref else None
        if q and q.returncode == 0 and q.stdout.strip(): alt = json.loads(q.stdout); break
jetzt = datetime.now(ZoneInfo("Europe/Berlin")).isoformat(timespec="minutes"); d = vergleich(alt, neu, jetzt[:10]) if alt else {}
if a.seite: d["seite"] = a.seite
if d: P["eintraege"].insert(0, {"zeit": jetzt[:16], "wer": a.wer, "grund": a.grund, **d})
P["stand"] = stand(); F.write_text(json.dumps(P, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
W = [("neu", "Neu"), ("verschoben", "Verschoben"), ("abgesagt", "Abgesagt"), ("geaendert", "Geändert"), ("entfernt", "Entfernt")]; m = ["# Änderungen am Kalender", "", "Automatisch erzeugt von scripts/protokoll.py, neueste zuerst. Nicht von Hand ändern.", ""]
for e in P["eintraege"]:
    m += [f"## {e['zeit'].replace('T', ' ')} · {e['wer']}", ""] + ([e["grund"], ""] if e.get("grund") else [])
    if e.get("start"): m += [f"- Start des Protokolls mit {e['start']} Terminen"]
    m += [f"- Seite: {s}" for s in e.get("seite", [])]
    for k, n in W:
        for v in e.get(k, []): m.append(f"- **{n}:** {flach(v.get('titel'))} ({v.get('start', '')}, {v.get('ort', '')})" + "".join(f"; {x['feld']}: {x['alt'] or 'leer'} → {x['neu'] or 'leer'}" for x in v.get("details", [])))
    if e.get("radar"): m.append(f"- Radar: {e['radar']['neu']} dazu, {e['radar']['weg']} weniger")
    m.append("")
(R / "AENDERUNGEN.md").write_text("\n".join(m), encoding="utf-8"); print({k: (len(v) if isinstance(v, list) else v) for k, v in d.items()} or "keine Änderung"); print("OK")
