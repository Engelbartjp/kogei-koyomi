#!/usr/bin/env python3
"""Build docs/index.html from scripts/page.template.html and data/events.json.

The page loads live data from GitHub at runtime; the embedded copy is only a fallback.
Rebuild only when the template changes:
    python3 scripts/build_page.py --github-user Engelbartjp
"""
import argparse
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser()
ap.add_argument("--github-user", default="Engelbartjp")
args = ap.parse_args()

tpl = (ROOT / "scripts" / "page.template.html").read_text(encoding="utf-8")
data = json.loads((ROOT / "data" / "events.json").read_text(encoding="utf-8"))
blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
out = tpl.replace("/*__FALLBACK__*/", blob).replace("__GITHUB_USER__", args.github_user)
dest = ROOT / "docs" / "index.html"
dest.parent.mkdir(parents=True, exist_ok=True)
dest.write_text(out, encoding="utf-8")
print(f"wrote {dest} ({len(out) // 1024} KB)")
