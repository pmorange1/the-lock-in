"""Make and check your own case pack.

  python case_tools.py new mycase     copy the template to cases/mycase.json (then edit the values)
  python case_tools.py check mycase   render a full test game and report any problem
  python case_tools.py preview mycase print the Day 1 briefing and one dossier
"""
import json
import random
import re
import sys
from datetime import datetime

import game_config as g
from build_master_schedule import get_public_drops
from build_day5_reveal import render_reveal
from dossiers import render_dossier
from scenario import build_scenario
from skin import CASE_DIR, load_case


def new(cid):
    dest = CASE_DIR / f"{cid}.json"
    if dest.exists():
        sys.exit(f"{dest} already exists.")
    dest.write_text((CASE_DIR / "_template.json").read_text(encoding="utf-8"), encoding="utf-8")
    print(f"Created {dest}. Edit the values (keep the keys), then run: python case_tools.py check {cid}")


def check(cid):
    base = json.loads((CASE_DIR / "_template.json").read_text(encoding="utf-8"))["tokens"]
    toks = load_case(cid)["tokens"]
    problems = [f"missing token: {k}" for k in base if k not in toks] + [f"unknown token: {k}" for k in toks if k not in base]
    same = [k for k in toks if k in base and toks[k] == base[k] and k not in ("pot", "cash", "skim", "fraud_amount", "fraud_short", "motive_adj", "motive_hint", "lock2", "his")]
    if not problems:
        for seed in range(25):
            s = build_scenario(g.PLAYERS, g.ARCHIVIST_NAME, random.Random(seed), case_id=cid)
            text = render_reveal(s) + "".join(render_dossier(r, s) for r in s["ids"] if r != s["archivist"]["role"])
            text += "".join(d["message"] for d in get_public_drops(datetime(2026, 12, 7), s))
            if re.search(r"<<|>>", text):
                problems.append("an unfilled <<token>> remains")
                break
    for p in problems:
        print("PROBLEM:", p)
    if same:
        print(f"Note: {len(same)} value(s) still match the template: {', '.join(same[:8])}{'...' if len(same) > 8 else ''}")
    print("Case OK." if not problems else f"{len(problems)} problem(s).")


def preview(cid):
    s = build_scenario(g.PLAYERS, g.ARCHIVIST_NAME, random.Random(7), case_id=cid)
    print(get_public_drops(datetime(2026, 12, 7), s)[0]["message"])
    role = next(r for r in s["ids"] if r != s["archivist"]["role"])
    print("\n----- sample dossier -----\n" + render_dossier(role, s))


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("new", "check", "preview"):
        sys.exit(__doc__)
    {"new": new, "check": check, "preview": preview}[sys.argv[1]](sys.argv[2])
