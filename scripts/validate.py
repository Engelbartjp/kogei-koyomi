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
from datetime import date

ROOT = pathlib.Path(__file__).resolve().parent.parent
DASHES = re.compile("[–—―]")
TYPES = {"pottery_fair", "open_factory", "craft_fair", "market", "festival", "ritual",
         "exhibition", "department_store", "trade_fair", "design_week", "workshop_day"}
CRAFTS = {"keramik", "porzellan", "lack", "holz", "zimmerei", "bambus", "klingen", "metall",
          "textil", "papier", "glas", "puppen", "kalligrafie_werkzeug", "stein", "leder",
          "mingei", "kogei_kunst", "sonstiges"}
DATE_STATUS = {"confirmed", "tentative", "month", "season"}
SCALES = {"major", "medium", "small"}
ENGLISH = {"yes", "partly", "no", "unknown"}
GEO = {"venue", "city"}
BILINGUAL_REQ = ("title", "summary", "why", "practical", "prefecture", "city", "venue")
BILINGUAL_OPT = ("combine", "time", "admission")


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
        if not cr or any(c not in CRAFTS for c in cr):
            errors.append(f"{eid}: crafts must be non-empty and from the fixed list")
        if ev.get("kogei") not in (1, 2, 3):
            errors.append(f"{eid}: kogei must be 1, 2 or 3")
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
        geo(r, errors)

    for r in data.get("recurring", []):
        rid = r.get("id")
        if rid in ids:
            errors.append(f"duplicate id {rid}")
        ids.add(rid)
        for k in ("title", "rule", "city"):
            bi(r, k, errors)
        geo({**r, "geo_precision": r.get("geo_precision", "venue")}, errors)

    for key, hl in (data.get("highlights") or {}).items():
        hd = d(key)
        if not hd:
            errors.append(f"highlight key {key} not a date")
            continue
        soon = events.get(hl.get("soon"))
        plan = [events.get(i) for i in hl.get("plan", [])]
        if not soon:
            errors.append(f"highlight {key}: soon id missing")
        if len(plan) != 2 or not all(plan):
            errors.append(f"highlight {key}: plan needs exactly 2 existing ids")
        bi({**hl, "id": f"highlight {key}"}, "note", errors)
        if key == today.isoformat() and soon and all(plan):
            ss, se = d(soon["start"]), d(soon["end"])
            if not (se >= today and (ss - today).days <= 28):
                errors.append(f"highlight {key}: soon must take place within 4 weeks")
            for p in plan:
                days = (d(p["start"]) - today).days
                if not (56 <= days <= 275):
                    errors.append(f"highlight {key}: plan {p['id']} must start 2 to 9 months ahead")
            if not any(x.get("hidden_gem") for x in [soon] + plan):
                errors.append(f"highlight {key}: needs at least one hidden_gem")

    if errors:
        for e in errors:
            print("ERROR", e)
        print(f"{len(errors)} error(s)")
        sys.exit(1)
    print(f"events {len(data.get('events', []))}, radar {len(data.get('radar', []))}, "
          f"recurring {len(data.get('recurring', []))}")
    print("OK")


if __name__ == "__main__":
    main()
