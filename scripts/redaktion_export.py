#!/usr/bin/env python3
"""Schreibt die drei Dateien, die die Redaktionsseite für dieses Land anzeigt: python3 scripts/redaktion_export.py <Zielordner>"""
import csv, json, pathlib, sys
R = pathlib.Path(__file__).resolve().parent.parent; Z = pathlib.Path(sys.argv[1]); Z.mkdir(parents=True, exist_ok=True); L = "de" if (R / "data/geo").exists() else "jp"
J = lambda f: json.loads((R / "data" / f).read_text(encoding="utf-8")); g = lambda v: (v.get("de") or v.get("en") or v.get("ja") or "") if isinstance(v, dict) else (v or "")
D, S, P = J("events.json"), J("redaktion.json"), J("aenderungen.json"); T = []
def z(e, s): T.append({k: v for k, v in {"i": e["id"], "t": g(e.get("title")), "a": e.get("start"), "e": e.get("end"), "o": g(e.get("city")), "v": g(e.get("venue")), "x": g(e.get("summary")), "u": e.get("url"), "z": g(e.get("time")), "p": g(e.get("price") or e.get("admission")), "k": e.get("last_checked"), "s": s, "d": e.get("date_status") if e.get("date_status") != "confirmed" else None, "m": e.get("expected") or e.get("expected_month"), "tip": e.get("tip_until"), "f": 1 if e["id"] in S["korrekturen"] else None}.items() if v})
for e in sorted(D["events"], key=lambda e: e["start"]): z(e, "online")
for e in S["ausgeblendet"].values(): z(e, "aus")
for e in D.get("radar", []): z(e, "radar")
(Z / f"termine_{L}.json").write_text("[\n" + ",\n".join(json.dumps(t, ensure_ascii=False) for t in T) + "\n]\n", encoding="utf-8")
E_ = [{**e, **{k: [{**v, "titel": g(v.get("titel"))} for v in e[k]] for k in ("neu", "verschoben", "abgesagt", "geaendert", "entfernt") if k in e}} for e in P["eintraege"][:60]]
(Z / f"protokoll_{L}.json").write_text("[\n" + ",\n".join(json.dumps(e, ensure_ascii=False) for e in E_) + "\n]\n", encoding="utf-8"); print(L, len(T), "Einträge,", len(E_), "Protokolle")
L_ = list(csv.reader((R / "data/alle_termine.csv").open(encoding="utf-8", newline="")))
(Z / f"liste_{L}.json").write_text("[\n" + ",\n".join(json.dumps(z, ensure_ascii=False) for z in L_) + "\n]\n", encoding="utf-8"); print(L, len(L_) - 1, "in der Terminliste")
