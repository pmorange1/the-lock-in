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


def blank_sheet(s):
    return {"submissions": {p["name"]: dict(BLANK) for r, p in s["players"].items() if r != s["archivist"]["role"]},
            "group": {"reconstructed_door2": False, "killer_damaged": False}, "overrides": {}}


def compute_scores(s, sheet, threshold=EXPOSURE_THRESHOLD):
    P, ids, X = s["players"], s["ids"], s["extras"]
    raw, grp, ovr = sheet["submissions"], sheet.get("group", {}), sheet.get("overrides", {})
    AR = s["archivist"]["role"]
    voters = [P[r]["name"] for r in ids if r != AR]
    sub = {n: {**BLANK, **raw.get(n, {})} for n in voters}   # a missing or partial entry counts as blank
    maj, killer = s["majority"], P["killer"]["name"]
    votes = Counter(sub[n]["vote"] for n in voters if sub[n]["vote"])
    named = votes[killer] >= maj
    split = not any(c >= maj for c in votes.values())
    expo = Counter(x for n in voters for x in set(sub[n].get("exposed", [])) if x != n)
    exposed = lambda n: expo[n] >= threshold
    b = s["bonus"]["key"]
    bonus = (expo[P[BONUS_ROLE[b]]["name"]] >= maj if b in BONUS_ROLE
             else sum(1 for n in voters if sub[n].get("mentions_bonus")) >= maj)
    top = max(votes.values()) if votes else 0
    out = {}

    def objective(role, n):
        g = lambda k: sub[n].get(k)
        others = [m for m in voters if m != n]
        if role == "killer": return not grp.get("reconstructed_door2")   # the method stays secret
        if role == "router": return not exposed(n) or votes[n] < maj
        if role == "lock_specialist": return (not grp.get("reconstructed_door2")) or votes[n] < maj
        if role == "lookout":   # must declare a path; a blank path scores nothing
            return {"private": not exposed(n), "shared": named}.get((g("lookout_path") or "").lower(), False)
        if role in ("keyholder", "kitty_thief", "skimmer", "fraud_partner", "blackmailer"): return not exposed(n)
        if role == "witness": return named
        if role == "misinformed": return bool(g("vote")) and g("vote") not in X["misinformed"]["shortlist"]
        if role == "record_keeper": return named and not exposed(n)
        if role == "rumourmonger": return any(sub[m].get("rumour_influenced") for m in others)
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
            agenda = {"loyal": named, "corrupt": not named, "chaotic": split and len(votes) >= 3,
                      "self_interested": not exposed(n), "vengeful": named and bool(grp.get("killer_damaged"))}[v]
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
