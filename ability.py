"""Resolve an investigator's ability. You (the Archivist) run this, then paste the reply.

  python ability.py list "Sophie Bowell"
  python ability.py use "Sophie Bowell" trace "#3"
  python ability.py use "Sam Alexander" ping 23:10 --preview
"""
import argparse
import json
from pathlib import Path

from abilities import status_for, use_ability
from dispatch_due_batch import wa_link


def _scenario():
    return json.loads(Path("scenario.json").read_text(encoding="utf-8"))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    l = sub.add_parser("list")
    l.add_argument("player")
    u = sub.add_parser("use")
    u.add_argument("player")
    u.add_argument("key")
    u.add_argument("arg", nargs="*")
    u.add_argument("--preview", action="store_true", help="Show the answer without spending the ability")
    u.add_argument("--date", help="YYYY-MM-DD (default: today)")
    a = ap.parse_args()
    s = _scenario()
    try:
        if a.cmd == "list":
            role, rows = status_for(s, a.player)
            for ab, used in rows:
                print(f"{ab['key']:10} {ab['name']:18} {'USED' if used else 'ready':6} ({'daily' if ab['limit'] == 'day' else 'once per game'})")
            return
        r = use_ability(s, a.player, a.key, " ".join(a.arg) or None, day=a.date, preview=a.preview)
    except ValueError as e:
        print(f"Cannot use: {e}")
        return
    print(f"=== REPLY to {r['player']} (copy/paste) ===\n{r['reply']}")
    link = wa_link(r["phone"], r["reply"])
    if link:
        print(f"Tap-to-send: {link}")
    for name, phone, msg in r["tips"]:
        print(f"\n=== EXTRA DM to {name} ===\n{msg}")
        if wa_link(phone, msg):
            print(f"Tap-to-send: {wa_link(phone, msg)}")
    if r.get("public"):
        print(f"\n=== POST TO GROUP ===\n{r['public']}")
    print(f"\nGM NOTE: {r['gm_note']}" + ("  [PREVIEW: not spent]" if a.preview else "  [logged]"))


if __name__ == "__main__":
    main()
