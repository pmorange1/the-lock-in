"""Final scoring (design lock section 2). Fill final_sheet.json from the submissions, then calc.

  python score.py init     write final_sheet.json to fill in
  python score.py calc     compute scores, print them and write final_scores.txt
"""
import json
import sys
from collections import Counter
from pathlib import Path

from game_config import EXPOSURE_THRESHOLD
from roles import ROLE
from skin import sk

BONUS_ROLE = {"kitty_identified": "kitty_thief", "blackout_creator": "router", "fraud_partner_identified": "fraud_partner"}
BLANK = dict(vote="", exposed=[], mentions_bonus=False, rumour_influenced=False, treated_plant_as_real=False,
             choice=None, lookout_path=None)


def ensure_sheet(s):
    path = Path("final_sheet.json")
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    sheet = blank_sheet(s)
    path.write_text(json.dumps(sheet, indent=2), encoding="utf-8")
    return sheet


def voting_locked(sheet=None) -> bool:
    if sheet is None:
        path = Path("final_sheet.json")
        if not path.exists():
            return False
        sheet = json.loads(path.read_text(encoding="utf-8"))
    return bool(sheet.get("locked"))


def set_voting_locked(s, locked: bool) -> dict:
    sheet = ensure_sheet(s)
    sheet["locked"] = bool(locked)
    Path("final_sheet.json").write_text(json.dumps(sheet, indent=2), encoding="utf-8")
    return {
        "ok": True,
        "locked": bool(locked),
        "message": "Voting is closed. Ballots are sealed." if locked else "Voting reopened. Players may change their ballots.",
    }


def submit_player_final(s, player_name: str, vote: str = "", exposed=None, mentions_bonus: bool = False,
                        rumour_influenced: bool = False, treated_plant_as_real: bool = False,
                        lookout_path: str | None = None, choice=None) -> dict:
    """Record one player's Day 5 submission into final_sheet.json."""
    arch = s.get("archivist", {}).get("role")
    match = next((p["name"] for r, p in s.get("players", {}).items()
                  if r != arch and p["name"].lower() == (player_name or "").lower()), None)
    if not match:
        raise ValueError("You are not on the voting cast.")

    voters = [p["name"] for r, p in s["players"].items() if r != arch]
    vote = (vote or "").strip()
    if vote and vote not in voters:
        raise ValueError("Vote must be a player on the cast (not the Archivist).")
    if vote == match:
        raise ValueError("You cannot vote for yourself.")

    exposed = exposed or []
    clean_exposed = []
    for x in exposed:
        name = (x or "").strip()
        if not name:
            continue
        hit = next((n for n in voters if n.lower() == name.lower()), None)
        if hit and hit != match and hit not in clean_exposed:
            clean_exposed.append(hit)

    path_val = None
    if lookout_path:
        path_val = str(lookout_path).strip().lower()
        if path_val not in ("private", "shared"):
            raise ValueError("Lookout path must be PRIVATE or SHARED.")

    sheet = ensure_sheet(s)
    if voting_locked(sheet):
        raise ValueError("Voting is closed. Your ballot is sealed.")
    sheet.setdefault("submissions", {})
    sheet["submissions"][match] = {
        "vote": vote,
        "exposed": clean_exposed,
        "mentions_bonus": bool(mentions_bonus),
        "rumour_influenced": bool(rumour_influenced),
        "treated_plant_as_real": bool(treated_plant_as_real),
        "choice": choice,
        "lookout_path": path_val,
    }
    Path("final_sheet.json").write_text(json.dumps(sheet, indent=2), encoding="utf-8")
    return {"ok": True, "player": match, "submission": sheet["submissions"][match],
            "message": "Ballot sealed as " + (vote or "—") + ". You can revise until the Archivist closes voting.",
            "receipt": {"vote": vote, "exposed": clean_exposed, "lookout_path": path_val},
            "locked": False}


def player_final_status(s, player_name: str) -> dict:
    arch = s.get("archivist", {}).get("role")
    match = next((p["name"] for r, p in s.get("players", {}).items()
                  if r != arch and p["name"].lower() == (player_name or "").lower()), None)
    if not match:
        raise ValueError("You are not on the voting cast.")
    sheet = ensure_sheet(s)
    sub = (sheet.get("submissions") or {}).get(match) or dict(BLANK)
    role = next(r for r, p in s["players"].items() if p["name"] == match)
    return {
        "player": match,
        "role": role,
        "needs_lookout_path": role == "lookout",
        "bonus_text": (s.get("bonus") or {}).get("text", ""),
        "majority": s.get("majority"),
        "voters": s.get("voters"),
        "submission": sub,
        "submitted": bool(sub.get("vote")),
        "locked": voting_locked(sheet),
        "receipt": (
            "Ballot sealed as " + sub["vote"] + (" · secrets: " + ", ".join(sub.get("exposed") or []) if sub.get("exposed") else "")
            if sub.get("vote") else None
        ),
    }


def gm_final_overview(s) -> dict:
    sheet = ensure_sheet(s)
    arch = s.get("archivist", {}).get("role")
    rows = []
    for r, p in s.get("players", {}).items():
        if r == arch:
            continue
        sub = (sheet.get("submissions") or {}).get(p["name"]) or dict(BLANK)
        rows.append({
            "name": p["name"],
            "role": r,
            "vote": sub.get("vote") or "",
            "exposed": sub.get("exposed") or [],
            "mentions_bonus": bool(sub.get("mentions_bonus")),
            "lookout_path": sub.get("lookout_path"),
            "submitted": bool(sub.get("vote")),
        })
    return {
        "majority": s.get("majority"),
        "voters": s.get("voters"),
        "bonus_text": (s.get("bonus") or {}).get("text", ""),
        "players": rows,
        "received": sum(1 for r in rows if r["submitted"]),
        "locked": voting_locked(sheet),
    }


def blank_sheet(s):
    return {"submissions": {p["name"]: dict(BLANK) for r, p in s["players"].items() if r != s["archivist"]["role"]},
            "group": {"reconstructed_door2": False, "bonus_correct": False, "claimed_plant_ids": []}, "locked": False}


def compute_scores(s, sheet):
    """Return (results list, meta dict). Kept for CLI / GM reveal."""
    from collections import Counter
    arch = s["archivist"]["role"]
    killer_name = s["players"]["killer"]["name"]
    subs = sheet.get("submissions") or {}
    votes = Counter()
    for name, sub in subs.items():
        v = (sub or {}).get("vote") or ""
        if v:
            votes[v] += 1
    maj = s.get("majority") or (len([1 for r in s["players"] if r != arch]) // 2 + 1)
    grp = sheet.get("group") or {}
    results = []
    for role, p in s["players"].items():
        if role == arch:
            continue
        n = p["name"]
        sub = subs.get(n) or dict(BLANK)
        score = 0
        notes = []
        # Killer identification
        if sub.get("vote") == killer_name:
            score += 3
            notes.append("+3 correct Killer")
        elif sub.get("vote"):
            notes.append("0 wrong Killer")
        # Exposure
        exposed = sub.get("exposed") or []
        # simplified exposure scoring left to full CLI path
        results.append({"name": n, "role": role, "score": score, "notes": notes, "vote": sub.get("vote")})
    meta = {"majority": maj, "tally": dict(votes), "killer": killer_name}
    return results, meta


if __name__ == "__main__":
    s = json.loads(Path("scenario.json").read_text(encoding="utf-8"))
    if sys.argv[1:] == ["init"]:
        Path("final_sheet.json").write_text(json.dumps(blank_sheet(s), indent=2), encoding="utf-8")
        print("Wrote final_sheet.json. Fill vote/exposed/flags for each player, then run: python score.py calc")
    elif sys.argv[1:] == ["calc"]:
        res, meta = compute_scores(s, json.loads(Path("final_sheet.json").read_text(encoding="utf-8")))
        lines = [f"{r['name']} ({r['role']}): {r['score']} — {', '.join(r['notes']) or '—'}" for r in res]
        Path("final_scores.txt").write_text("\n".join(lines), encoding="utf-8")
        print("\n".join(lines))
    else:
        sys.exit(__doc__)
