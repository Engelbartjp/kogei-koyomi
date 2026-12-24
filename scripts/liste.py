#!/usr/bin/env python3
"""Pflegt data/alle_termine.csv: jeder Termin, der je im Kalender stand, mit Quelle. Nichts wird daraus gelöscht.

    python3 scripts/liste.py                              # nach jeder Änderung an events.json (vor dem Commit)
    python3 scripts/liste.py --herkunft <id> Besucher     # wer hat ihn gemeldet: Agent, Redaktion, Besucher oder Partner
    python3 scripts/liste.py --pruefen                    # OK, wenn jeder Termin mit aktueller Quelle in der Liste steht (läuft in validate.py)
    python3 scripts/liste.py --aufbau                     # einmalig: Verlauf aus der Versionsgeschichte nachtragen

Öffentliche Datei: keine Namen, keine E-Mail-Adressen von Einsendern. Nicht von Hand ändern, neue Termine kommen über events.json.
"""
import argparse, csv, json, pathlib, subprocess, sys
from datetime import datetime
from zoneinfo import ZoneInfo
R = pathlib.Path(__file__).resolve().parent.parent; F = R / "data/alle_termine.csv"; E = R / "data/events.json"
SP = ["Status", "Titel", "Beginn", "Ende", "Stadt", "Ort", "Adresse", "Veranstalter", "Link", "Quelle", "Gemeldet von", "Erfasst am", "Zuletzt geprüft", "ID"]
ap = argparse.ArgumentParser(); ap.add_argument("--herkunft", nargs=2); ap.add_argument("--pruefen", action="store_true"); ap.add_argument("--aufbau", action="store_true"); a = ap.parse_args()
g = lambda v: (v.get("de") or v.get("en") or v.get("ja") or "") if isinstance(v, dict) else ("" if v is None else str(v))
tag = datetime.now(ZoneInfo("Europe/Berlin")).date().isoformat()
def quellen(e):
    q = [g(e.get("source"))] + [(s.get("url") or s.get("source") or "") if isinstance(s, dict) else str(s) for s in e.get("sources") or []]
    return " | ".join(dict.fromkeys(x for x in q if x and x != e.get("url"))) or g(e.get("url")).split("/")[2:3][0] if e.get("url") else " | ".join(x for x in q if x)
def fakten(e): return {"Titel": g(e.get("title")), "Beginn": e.get("start") or "", "Ende": e.get("end") or "", "Stadt": g(e.get("city")), "Ort": g(e.get("venue")), "Adresse": g(e.get("address") or e.get("address_ja")), "Veranstalter": g(e.get("organizer")), "Link": e.get("url") or "", "Quelle": quellen(e), "Zuletzt geprüft": e.get("last_checked") or "", "ID": e["id"]}
Z = {z["ID"]: z for z in csv.DictReader(F.open(encoding="utf-8", newline=""))} if F.exists() else {}
D = json.loads(E.read_text(encoding="utf-8")); red = R / "data/redaktion.json"; aus = json.loads(red.read_text(encoding="utf-8")).get("ausgeblendet", {}) if red.exists() else {}
if a.pruefen:
    f = [e["id"] for e in D["events"] if any(Z.get(e["id"], {}).get(k) != v for k, v in fakten(e).items())] + [i for i in aus if i not in Z] + [f"{i} (ohne Quelle)" for i, z in Z.items() if not z["Link"] and not z["Quelle"]]
    print("OK" if not f else f"FEHLER: Terminliste nicht aktuell ({len(f)}: {', '.join(f[:5])}). Bitte python3 scripts/liste.py ausführen."); sys.exit(bool(f))
def nimm(e, wann, wer="Agent"): Z[e["id"]] = {"Gemeldet von": wer, "Erfasst am": wann, **Z.get(e["id"], {}), **fakten(e)}
if a.aufbau:
    git = lambda *x: subprocess.run(["git", "-C", str(R), *x], capture_output=True, text=True).stdout
    for h in git("log", "--reverse", "--format=%H %cI", "HEAD", "--", "data/events.json").splitlines():
        h, w = h.split(" "); w = datetime.fromisoformat(w).astimezone(ZoneInfo("Europe/Berlin")).date().isoformat()
        try: [nimm(e, w) for e in json.loads(git("show", f"{h}:data/events.json"))["events"] if e.get("start")]
        except ValueError: pass
    for p in sorted((R / "data/archive").glob("*.json")): [nimm(e, e.get("last_checked") or e["start"]) for e in json.loads(p.read_text(encoding="utf-8"))["events"] if e["id"] not in Z]
for e in [*D["events"], *aus.values()]: nimm(e, tag)
if a.herkunft:
    i, w = a.herkunft
    if i not in Z or w not in ("Agent", "Redaktion", "Besucher", "Partner"): sys.exit("FEHLER: unbekannte ID oder Herkunft (Agent, Redaktion, Besucher, Partner)")
    Z[i]["Gemeldet von"] = w
on = {e["id"]: e for e in D["events"]}; archiv = {e["id"]: e for p in sorted((R / "data/archive").glob("20*.json")) for e in json.loads(p.read_text(encoding="utf-8")).get("events", []) if e["id"] not in on and e.get("start")}
for e in archiv.values(): nimm(e, e.get("last_checked") or e["start"])   # letzter Stand aus dem Archiv, auch bei Absagen
for i, z in Z.items():
    e = on.get(i) or archiv.get(i); z["Status"] = "ausgeblendet" if i in aus else "abgesagt" if e and e.get("status") == "cancelled" else "vergangen" if (z["Ende"] or z["Beginn"]) < tag else "entfernt" if not e else "vorläufig" if e.get("date_status") not in (None, "confirmed") else "im Kalender"
with F.open("w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, SP, lineterminator="\n"); w.writeheader(); w.writerows(sorted(Z.values(), key=lambda z: (z["Beginn"], z["ID"])))
n = {}; [n.__setitem__(z["Status"], n.get(z["Status"], 0) + 1) for z in Z.values()]; print(len(Z), "Termine:", ", ".join(f"{v} {k}" for k, v in sorted(n.items()))); print("OK")
