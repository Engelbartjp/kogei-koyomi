#!/usr/bin/env python3
"""Eingriffe der Redaktion (Gerd). Sie haben Vorrang vor allem, was ein Lauf findet, und stehen in data/redaktion.json.

    python3 scripts/redaktion.py --ausblenden <id>                      # verschwindet aus dem Kalender, der Eintrag bleibt gesichert
    python3 scripts/redaktion.py --einblenden <id>                      # kommt unverändert zurück
    python3 scripts/redaktion.py --korrektur <id> venue='"Neuer Ort"'   # Feld festschreiben, Wert als JSON (auch {"de":..,"en":..,"ja":..})
    python3 scripts/redaktion.py --freigeben <id>                       # Korrekturen lösen, Läufe dürfen die Felder wieder ändern
    python3 scripts/redaktion.py --tipp <id> 2027-01-31                 # „Tipp der Redaktion“ bis zu diesem Tag; Datum weglassen = Tipp entfernen
    python3 scripts/redaktion.py                                        # alle Eingriffe erneut anwenden (am Ende jedes Laufs)
    python3 scripts/redaktion.py --pruefen                              # OK, wenn events.json alle Eingriffe enthält (läuft in validate.py)

Das Repository ist öffentlich: keine Gründe, Namen oder internen Notizen eintragen, die stehen nur in der Redaktion.
"""
import argparse, json, pathlib, sys
R = pathlib.Path(__file__).resolve().parent.parent; F = R / "data/redaktion.json"; E = R / "data/events.json"
ap = argparse.ArgumentParser(); ap.add_argument("--ausblenden"); ap.add_argument("--einblenden"); ap.add_argument("--freigeben"); ap.add_argument("--korrektur", nargs="+"); ap.add_argument("--tipp", nargs="+"); ap.add_argument("--pruefen", action="store_true"); a = ap.parse_args()
raw = E.read_text(encoding="utf-8"); D = json.loads(raw); ein = len(raw.split("\n", 2)[1]) - len(raw.split("\n", 2)[1].lstrip()) if raw.startswith("{\n") else None
S = json.loads(F.read_text(encoding="utf-8")) if F.exists() else {"ausgeblendet": {}, "korrekturen": {}, "tipps": {}}
ev = {e["id"]: e for e in D["events"]}
def da(i): return ev.get(i) or sys.exit(f"FEHLER: {i} nicht in events.json")
if a.ausblenden: S["ausgeblendet"][a.ausblenden] = da(a.ausblenden)
if a.einblenden:
    e = S["ausgeblendet"].pop(a.einblenden, None) or sys.exit("FEHLER: nicht ausgeblendet")
    if a.einblenden not in ev: D["events"].append(e); ev[a.einblenden] = e
if a.freigeben: S["korrekturen"].pop(a.freigeben, None)
if a.korrektur:
    da(a.korrektur[0])
    for z in a.korrektur[1:]: k, v = z.split("=", 1); S["korrekturen"].setdefault(a.korrektur[0], {})[k] = json.loads(v)
if a.tipp:
    da(a.tipp[0])
    if len(a.tipp) > 1: S["tipps"][a.tipp[0]] = a.tipp[1]
    else: S["tipps"].pop(a.tipp[0], None)
fehler = []
for i in S["ausgeblendet"]:
    if i in ev:
        fehler.append(f"{i} ist ausgeblendet, steht aber im Kalender")
        if not a.pruefen: D["events"].remove(ev.pop(i))
for i, f in S["korrekturen"].items():
    for k, v in f.items():
        if i in ev and ev[i].get(k) != v: fehler.append(f"{i}.{k} weicht von der Korrektur der Redaktion ab"); ev[i][k] = v
for i, e in ev.items():
    t = S["tipps"].get(i)
    if e.get("tip_until") != t: fehler.append(f"{i}: Tipp fehlt oder ist veraltet"); e.pop("tip_until", None); t and e.update(tip_until=t)
if a.pruefen: [print("FEHLER", f) for f in fehler]; print("OK" if not fehler else "Bitte python3 scripts/redaktion.py ausführen"); sys.exit(bool(fehler))
F.write_text(json.dumps(S, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
neu = json.dumps(D, ensure_ascii=False, indent=ein) + ("\n" if raw.endswith("\n") else "")
if json.loads(raw) != D: E.write_text(neu, encoding="utf-8")
print(f"{len(S['ausgeblendet'])} ausgeblendet, {len(S['korrekturen'])} korrigiert, {len(S['tipps'])} Tipps; {len(fehler)} angewendet"); print("OK")
