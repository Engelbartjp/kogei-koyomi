#!/usr/bin/env python3
"""Schema check for KOGEI-KOYOMI data/events.json.

Usage:
    python3 scripts/validate.py [--today YYYY-MM-DD]
Ends with "OK" (exit 0) or lists errors (exit 1). Standard library only.
"""
import argparse
import json
import pathlib
import re
import sys
from datetime import date, timedelta

ROOT = pathlib.Path(__file__).resolve().parent.parent
DASHES = re.compile("[–—―]")
TYPES = {"pottery_fair", "open_factory", "craft_fair", "market", "festival", "fireworks", "ritual",
         "exhibition", "department_store", "trade_fair", "design_week", "workshop_day"}
CRAFTS = {"keramik", "porzellan", "lack", "holz", "zimmerei", "bambus", "klingen", "metall",
          "textil", "papier", "glas", "puppen", "kalligrafie_werkzeug", "stein", "leder",
          "mingei", "kogei_kunst", "sonstiges"}
OHNE_HANDWERK = {"festival", "fireworks"}   # Volksfeste und Feuerwerke dürfen ohne Gewerk stehen (AGENT.md, seit 25.12.2026)
DATE_STATUS = {"confirmed", "tentative", "month", "season"}
SCALES = {"major", "medium", "small"}
ENGLISH = {"yes", "partly", "no", "unknown"}
GEO = {"venue", "city"}
BILINGUAL_REQ = ("title", "summary", "why", "practical", "prefecture", "city", "venue")
BILINGUAL_OPT = ("combine", "time", "admission")


PORTALS = ("event21.", "activityjapan.", "hankyu-travel.", "rurubu.", "tabi-mag.", "iwafu.", "matcha-jp.", "japantravel.",
           "jalan.net", "walkerplus.", "enjoytokyo.")

def d(s):
    try:
        return date.fromisoformat(s)
    except (TypeError, ValueError):
        return None


def walk_text(obj, path, errors):
    if isinstance(obj, str):
        if DASHES.search(obj):
            errors.append(f"{path}: contains a dash character")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            walk_text(v, f"{path}.{k}", errors)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            walk_text(v, f"{path}[{i}]", errors)


def bi(ev, key, errors, required=True):
    v = ev.get(key)
    if v is None:
        if required:
            errors.append(f"{ev.get('id')}.{key}: missing")
        return
    if not isinstance(v, dict) or not v.get("ja") or not v.get("de") or not v.get("en"):
        errors.append(f"{ev.get('id')}.{key}: needs ja, de and en")


def geo(ev, errors):
    lat, lng = ev.get("lat"), ev.get("lng")
    if not isinstance(lat, (int, float)) or not isinstance(lng, (int, float)):
        errors.append(f"{ev.get('id')}: lat/lng missing")
        return
    if not (24 <= lat <= 46 and 122 <= lng <= 154):
        errors.append(f"{ev.get('id')}: lat/lng outside Japan")
    if ev.get("geo_precision") not in GEO:
        errors.append(f"{ev.get('id')}: geo_precision must be venue or city")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--today")
    a = ap.parse_args()
    today = d(a.today) if a.today else date.today()
    data = json.loads((ROOT / "data" / "events.json").read_text(encoding="utf-8"))
    errors = []
    walk_text({k: v for k, v in data.items()}, "data", errors)
    content_dir = pathlib.Path(__file__).resolve().parent.parent / "content"
    if content_dir.is_dir():
        for f in sorted(content_dir.glob("*.md")):
            if DASHES.search(f.read_text(encoding="utf-8")):
                errors.append(f"content/{f.name}: contains a dash character")

    ids = set()
    events = {}
    for ev in data.get("events", []):
        eid = ev.get("id")
        if not eid or not re.match(r"^[a-z0-9][a-z0-9-]*$", eid):
            errors.append(f"event id invalid: {eid}")
        if eid in ids:
            errors.append(f"duplicate id {eid}")
        ids.add(eid)
        events[eid] = ev
        for k in BILINGUAL_REQ:
            bi(ev, k, errors)
        for k in BILINGUAL_OPT:
            if ev.get(k) is not None:
                bi(ev, k, errors)
        s, e = d(ev.get("start")), d(ev.get("end"))
        if not s or not e:
            errors.append(f"{eid}: start/end not YYYY-MM-DD")
        elif e < s:
            errors.append(f"{eid}: end before start")
        if ev.get("date_status") not in DATE_STATUS:
            errors.append(f"{eid}: bad date_status")
        if ev.get("type") not in TYPES:
            errors.append(f"{eid}: bad type {ev.get('type')}")
        cr = ev.get("crafts") or []
        frei = ev.get("type") in OHNE_HANDWERK
        if not cr and not frei or any(c not in CRAFTS for c in cr):
            errors.append(f"{eid}: crafts must be non-empty and from the fixed list")
        if ev.get("kogei") not in ((0, 1, 2, 3) if frei else (1, 2, 3)):
            errors.append(f"{eid}: kogei must be 1, 2 or 3 (0 only for festival and fireworks)")
        if (ev.get("kogei") == 0) != (not cr):
            errors.append(f"{eid}: kogei 0 and empty crafts belong together")
        if ev.get("scale") not in SCALES:
            errors.append(f"{eid}: bad scale")
        if ev.get("english") not in ENGLISH:
            errors.append(f"{eid}: bad english")
        if not isinstance(ev.get("hands_on"), bool) or not isinstance(ev.get("hidden_gem"), bool):
            errors.append(f"{eid}: hands_on and hidden_gem must be booleans")
        if not str(ev.get("url", "")).startswith("https://") and not str(ev.get("url", "")).startswith("http://"):
            errors.append(f"{eid}: url missing")
        if not d(ev.get("last_checked")):
            errors.append(f"{eid}: last_checked missing")
        geo(ev, errors)
        for st in ev.get("stops", []) or []:
            geo({**st, "id": f"{eid}.stop", "geo_precision": st.get("geo_precision", "venue")}, errors)

    for r in data.get("radar", []):
        rid = r.get("id")
        if rid in ids:
            errors.append(f"duplicate id {rid}")
        ids.add(rid)
        for k in ("title", "typical", "prefecture", "city"):
            bi(r, k, errors)
        if not re.match(r"^\d{4}-\d{2}$", str(r.get("expected_month", ""))):
            errors.append(f"radar {rid}: expected_month YYYY-MM")
        if r.get("type") not in TYPES:
            errors.append(f"radar {rid}: bad type")
        if any(h in str(r.get("url", "")) for h in PORTALS):  # Radar-Regel 3 (AGENT.md)
            errors.append(f"radar {rid}: portal is not a valid source")
        geo(r, errors)

    for r in data.get("recurring", []):
        rid = r.get("id")
        if rid in ids:
            errors.append(f"duplicate id {rid}")
        ids.add(rid)
        for k in ("title", "rule", "city", "prefecture"):
            bi(r, k, errors)
        geo({**r, "geo_precision": r.get("geo_precision", "venue")}, errors)

    cfg = json.loads((ROOT / "shared" / "config_jp.json").read_text(encoding="utf-8"))
    maps = json.loads((ROOT / "shared" / "maps_jp.json").read_text(encoding="utf-8"))
    region = {p: r["k"] for r in cfg["regions"] for p in maps[r["k"]]["areas"]}
    for kind in ("events", "radar", "recurring", "permanent"):
        for x in data.get(kind, []):
            if (x.get("prefecture") or {}).get("ja") not in cfg["names"]:
                errors.append(f"{kind} {x.get('id')}: unknown prefecture, event would miss its region map")

    covered = set()
    for r in data.get("permanent", []):
        rid = r.get("id")
        if rid in ids:
            errors.append(f"duplicate id {rid}")
        ids.add(rid)
        for k in ("title", "summary", "hours", "prefecture", "city"):
            bi(r, k, errors)
        if not str(r.get("url", "")).startswith("https://"):
            errors.append(f"permanent {rid}: official https url missing")
        if any(c not in CRAFTS for c in r.get("crafts") or ["?"]):
            errors.append(f"permanent {rid}: crafts must be from the fixed list")
        if not d(r.get("last_checked")):
            errors.append(f"permanent {rid}: last_checked missing")
        covered.add(region.get((r.get("prefecture") or {}).get("ja")))
    for r in cfg["regions"]:
        if r["k"] not in covered:
            errors.append(f"permanent: no place for region {r['k']}")

    for key, hl in (data.get("highlights") or {}).items():
        hd = d(key)
        if not hd:
            errors.append(f"highlight key {key} not a date")
            continue
        if "picks" not in hl:      # altes Format vor dem Umbau, wird nicht mehr angezeigt
            continue
        bi({**hl, "id": f"highlight {key}"}, "note", errors)
        ps = [events.get(i) for i in hl["picks"]]
        if hd.weekday() != 0:
            errors.append(f"highlight {key}: key must be a Monday")
        if hd + timedelta(days=6) < today:
            continue
        if len(ps) != 3 or not all(ps):
            errors.append(f"highlight {key}: needs exactly 3 existing ids")
            continue
        for p in ps:
            if d(p["end"]) < hd or d(p["start"]) > hd + timedelta(days=6):
                errors.append(f"highlight {key}: {p['id']} does not run in this week")
        regs = [region.get(p["prefecture"]["ja"], p["prefecture"]["ja"]) for p in ps]
        if len(set(regs)) != 3:
            errors.append(f"highlight {key}: picks must come from three different regions {regs}")
    mon = today - timedelta(days=today.weekday())
    for i in range(4):
        k = (mon + timedelta(days=7 * i)).isoformat()
        if "picks" not in (data.get("highlights") or {}).get(k, {}):
            print(f"HINWEIS Empfehlungen für die Woche ab {k} fehlen")
    n = {}
    for ev in events.values():
        p = ev["prefecture"]["ja"]
        if d(ev["end"]) and d(ev["end"]) >= today and p not in region:
            g = {"北海道": "Hokkaido", "沖縄県": "Okinawa"}.get(p, "Tohoku"); n[g] = n.get(g, 0) + 1
    for g, c in n.items():
        if c >= 8:
            print(f"HINWEIS {g} hat {c} kommende Termine: eigene Karte vorschlagen")

    if errors:
        for e in errors:
            print("ERROR", e)
        print(f"{len(errors)} error(s)")
        sys.exit(1)
    print(f"events {len(data.get('events', []))}, radar {len(data.get('radar', []))}, "
          f"recurring {len(data.get('recurring', []))}, permanent {len(data.get('permanent', []))}")
    print("OK")


def redaktion_und_protokoll():
    """Eingriffe der Redaktion angewendet und jede Änderung dokumentiert? (scripts/redaktion.py, scripts/protokoll.py)"""
    import pathlib, subprocess, sys as _s
    q = pathlib.Path(__file__).resolve().parent; bad = 0
    for f in ("redaktion.py", "protokoll.py", "liste.py"):
        r = subprocess.run([_s.executable, str(q / f), "--pruefen"], capture_output=True, text=True)
        if r.returncode: print(r.stdout.strip() or r.stderr.strip()); bad += 1
    return bad


if __name__ == "__main__":
    if redaktion_und_protokoll():
        print("FEHLER: Redaktion oder Protokoll")
        sys.exit(1)
    main()
