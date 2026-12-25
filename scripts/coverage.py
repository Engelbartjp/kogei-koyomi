#!/usr/bin/env python3
"""Coverage check for the KOGEI-KOYOMI biweekly agent.

Every source in data/sources.json must be checked within its cadence, every item in
data/watchlist.json must be resolved (event/radar/none) and checked within 20 days, and a
run log for the run date must exist.

Usage:
    python3 scripts/coverage.py --today 2026-12-15         # full check before publishing
    python3 scripts/coverage.py --due --today 2026-12-15   # what is due (start of run)
Exit 0 = OK, 1 = gaps. Standard library only.
"""
import argparse
import json
import pathlib
import re
import sys
from datetime import date, timedelta

ROOT = pathlib.Path(__file__).resolve().parent.parent
CADENCE_DAYS = {"biweekly": 15, "monthly": 31, "quarterly": 92}
SOURCE_STATUS = {"new_found", "no_new", "unreachable", "moved"}
KINDS = {"pottery_fair", "open_factory", "craft_fair", "market", "festival", "fireworks", "ritual", "department_store",
         "exhibition", "trade_fair", "design_week", "social", "sonstiges"}
ITEM_STATUS = re.compile(r"^(event|radar|recurring):[a-z0-9][a-z0-9-]*$|^none:.+$|^open$")
WATCH_DAYS = 20


def load(p):
    return json.loads(p.read_text(encoding="utf-8"))


def d(s):
    try:
        return date.fromisoformat(s) if s else None
    except ValueError:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--today")
    ap.add_argument("--due", action="store_true")
    a = ap.parse_args()
    today = d(a.today) if a.today else date.today()
    errors, gaps = [], []
    sources = load(ROOT / "data" / "sources.json")["sources"]
    items = load(ROOT / "data" / "watchlist.json")["items"]
    data = load(ROOT / "data" / "events.json")
    events = {e["id"]: e for e in data.get("events", [])}
    radar = {r["id"] for r in data.get("radar", [])}
    recurring = {r["id"] for r in data.get("recurring", [])}

    for r in data.get("radar", []):  # Radar-Regel 5: Verfall vier Wochen vor dem üblichen Monat
        m = re.match(r"^(\d{4})-(\d\d)$", str(r.get("expected_month") or ""))
        if m and today >= date(int(m[1]), int(m[2]), 1) - timedelta(days=28):
            gaps.append(f"radar expired: {r['id']} (confirm the date or remove it)")
    seen = set()
    for s in sources:
        sid = s.get("id")
        if sid in seen:
            errors.append(f"source {sid}: duplicate")
        seen.add(sid)
        if s.get("cadence") not in CADENCE_DAYS:
            errors.append(f"source {sid}: bad cadence")
        if s.get("last_status") and s["last_status"] not in SOURCE_STATUS:
            errors.append(f"source {sid}: bad last_status")
        lc = d(s.get("last_checked"))
        if not lc or (today - lc).days > CADENCE_DAYS.get(s.get("cadence"), 15):
            gaps.append(f"source due: {sid} ({s.get('cadence')}, last {s.get('last_checked')}) {s.get('name')}")

    seen = set()
    for it in items:
        iid = it.get("id")
        if iid in seen:
            errors.append(f"watch {iid}: duplicate")
        seen.add(iid)
        if it.get("kind") not in KINDS:
            errors.append(f"watch {iid}: bad kind {it.get('kind')}")
        st = it.get("status") or "open"
        if not ITEM_STATUS.match(st):
            errors.append(f"watch {iid}: bad status {st}")
            continue
        kind, _, ref = st.partition(":")
        if st == "open":
            gaps.append(f"watch open: {iid} ({it.get('name_de')})")
            continue
        if kind == "event":
            ev = events.get(ref)
            if not ev:
                errors.append(f"watch {iid}: event {ref} not found")
            elif d(ev["end"]) and d(ev["end"]) < today:
                gaps.append(f"watch {iid}: {ref} is over, find next edition")
        elif kind == "radar" and ref not in radar:
            gaps.append(f"watch {iid}: radar {ref} not found (moved to events?)")
        elif kind == "recurring" and ref not in recurring:
            errors.append(f"watch {iid}: recurring {ref} not found")
        lc = d(it.get("last_checked"))
        if not lc or (today - lc).days > WATCH_DAYS:
            gaps.append(f"watch stale: {iid} (last {it.get('last_checked')})")

    if not a.due:
        log = ROOT / "data" / "runs" / f"{today.isoformat()}.md"
        if not log.exists():
            gaps.append(f"run log missing: data/runs/{today.isoformat()}.md")
        else:
            txt = log.read_text(encoding="utf-8")
            for h in ("## Abdeckung", "## Suchanfragen", "## Kandidaten", "## Verworfen", "## Offen"):
                if h not in txt:
                    gaps.append(f"run log: section {h} missing")

    checked = sum(1 for s in sources if d(s.get("last_checked")) == today)
    open_n = sum(1 for it in items if (it.get("status") or "open") == "open")
    print(f"sources {len(sources)}, checked today {checked}; watchlist {len(items)}, open {open_n}")
    for e in errors:
        print("ERROR", e)
    for g in gaps:
        print("GAP", g)
    if errors or (gaps and not a.due):
        print(f"{len(errors)} error(s), {len(gaps)} gap(s)")
        sys.exit(1)
    print("OK" if not a.due else f"{len(gaps)} item(s) due")


if __name__ == "__main__":
    main()
