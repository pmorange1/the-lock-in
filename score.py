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
        sheet = json.loads(path.read_text(encoding="utf-8"))
    else:
        sheet = blank_sheet(s)

    group = sheet.setdefault("group", {})

    confirmations = (
        "witness_clue_used",
        "archivist_secret_undisclosed",
        "killer_motive_identified",
        "rumour_influenced_group",
    )

    changed = False

    for key in confirmations:
        if key not in group:
            group[key] = False
            changed = True

    if not path.exists() or changed:
        path.write_text(
            json.dumps(sheet, indent=2),
            encoding="utf-8",
        )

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
    return {
        "submissions": {
            p["name"]: dict(BLANK)
            for r, p in s["players"].items()
            if r != s["archivist"]["role"]
        },
        "group": {
            "reconstructed_door2": False,
            "bonus_correct": False,
            "claimed_plant_ids": [],
            "witness_clue_used": False,
            "archivist_secret_undisclosed": False,
            "killer_motive_identified": False,
            "rumour_influenced_group": False,
        },
        "locked": False,
    }


def compute_scores(s, sheet, threshold=EXPOSURE_THRESHOLD):
    P, ids, X = s["players"], s["ids"], s["extras"]
    raw, grp, ovr = sheet["submissions"], sheet.get("group", {}), sheet.get("overrides", {})
    AR = s["archivist"]["role"]
    voters = [P[r]["name"] for r in ids if r != AR]
    sub = {n: {**BLANK, **raw.get(n, {})} for n in voters}
    maj, killer = s["majority"], P["killer"]["name"]
    votes = Counter(sub[n]["vote"] for n in voters if sub[n]["vote"])
    named = votes[killer] >= maj
    split = not any(c >= maj for c in votes.values())
    expo = Counter(x for n in voters for x in set(sub[n].get("exposed", [])) if x != n)
    exposed = lambda n: expo[n] >= threshold
    
    b = s["bonus"]["key"]

    if b == "vessel_switched":
        bonus = bool(grp.get("bonus_correct"))
    elif b in BONUS_ROLE:
        bonus = expo[P[BONUS_ROLE[b]]["name"]] >= maj
    else:
        bonus = (
            sum(
                1
                for n in voters
                if sub[n].get("mentions_bonus")
            ) >= maj
        )

    top = max(votes.values()) if votes else 0
    out = {}

    def objective(role, n):
        g = lambda k: sub[n].get(k)
        others = [m for m in voters if m != n]
        if role == "killer": return not grp.get("reconstructed_door2")
        if role == "router": return not exposed(n) or votes[n] < maj
        if role == "lock_specialist": return (not grp.get("reconstructed_door2")) or votes[n] < maj
        if role == "lookout":
            return {"private": not exposed(n), "shared": named}.get((g("lookout_path") or "").lower(), False)
        if role in ("keyholder", "kitty_thief", "skimmer", "fraud_partner", "blackmailer"): return not exposed(n)
        if role == "witness":
            return named and bool(grp.get("witness_clue_used"))
        if role == "misinformed": return bool(g("vote")) and g("vote") not in X["misinformed"]["shortlist"]
        if role == "record_keeper": return named and not exposed(n)
        if role == "rumourmonger":
            return bool(grp.get("rumour_influenced_group"))
        if role == "frame_artist": return sum(1 for m in others if sub[m].get("treated_plant_as_real")) >= 2
        if role == "protector": return votes[X["protector"]["target"]] < maj
        if role == "chaos_agent": return not named
        if role == "double_dealer":
            t = X["double_dealer"]["target"]
            b_ok = votes[t] == top and top > 0 and list(votes.values()).count(top) == 1
            return (g("choice") == "A" and named and not b_ok) or (g("choice") == "B" and b_ok and not named)
        return False

    for r in ids:
        n = P[r]["name"]
        pts = []
        if r == AR:
            v = s["archivist"]["variant"]
            agenda = {
                "loyal": named,
                "corrupt": not named,
                "chaotic": split and len(votes) >= 3,
                "self_interested": bool(
                    grp.get("archivist_secret_undisclosed")
                ),
                "vengeful": named and bool(
                    grp.get("killer_motive_identified")
                ),
            }[v]
            if n in ovr: agenda = ovr[n]
            pts.append((f"agenda ({v.replace('_', '-')})", 2 if agenda else 0))
        else:
            pts.append(("voted for the correct Killer", 2 if sub[n]["vote"] == killer else 0))
            if r == "killer":
                pts.append(("not named by the majority", 3 if not named else 0))
            else:
                pts.append(("majority named the Killer", 1 if named else 0))
            ok = ovr.get(n, objective(r, n))
            pts.append((f"special objective ({ROLE[r]['name']})", 2 if ok else 0))
        pts.append(("secret stayed hidden", 0 if exposed(n) else 1))
        pts.append(("scenario bonus", 1 if bonus else 0))
        out[n] = dict(role=r, points=pts, total=sum(p for _, p in pts))
    return out, dict(votes=dict(votes), named=named, split=split, bonus=bonus, exposures=dict(expo))


def scoreboard(s, res, meta):
    rows = sorted(res.items(), key=lambda kv: -kv[1]["total"])
    L = ["*FINAL SCORES*", "", "Votes: " + ", ".join(f"{n} {c}" for n, c in meta["votes"].items()) +
         f" (majority = {s['majority']}). Killer {'named' if meta['named'] else 'NOT named'}. Scenario bonus {'achieved' if meta['bonus'] else 'missed'}.", ""]
    for n, d in rows:
        L.append(f"*{n}* ({ROLE[d['role']]['name']}): *{d['total']}*  " + ", ".join(f"{k} +{p}" for k, p in d["points"] if p))
    return sk("\n".join(L), s)


if __name__ == "__main__":
    s = json.loads(Path("scenario.json").read_text(encoding="utf-8"))
    if sys.argv[1:] == ["init"]:
        Path("final_sheet.json").write_text(json.dumps(blank_sheet(s), indent=2), encoding="utf-8")
        print("Wrote final_sheet.json. Fill vote/exposed/flags for each player, then run: python score.py calc")
    elif sys.argv[1:] == ["calc"]:
        res, meta = compute_scores(s, json.loads(Path("final_sheet.json").read_text(encoding="utf-8")))
        text = scoreboard(s, res, meta)
        Path("final_scores.txt").write_text(text, encoding="utf-8")
        print(text)
    else:
        sys.exit(__doc__)
