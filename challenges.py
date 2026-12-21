"""Daily and signature challenges.

Rewards reuse the existing power log and lead system. Taking or skipping a
challenge is never shown to other players; only the chosen public posts are.
"""
import random

import abilities as A
from skin import sk, verbatim

# Settled rules (see docs/CHALLENGES.md):
# - at most two rewards per player per game, and at most one of them a lead (Insight);
# - the Killer can never hold a Shield (a Shield reward becomes a refreshed power instead);
# - answers are posted to the case feed by default. Only challenges whose whole point is a
#   private message (Day 2 "Pass a clue", the Blackmailer's note) go privately to one guest.
CAP, INSIGHT_CAP = 2, 1
PRIVATE_DAILY = {2}  # daily challenges delivered privately rather than posted

DAILY = {
    1: dict(name="Anonymous note", prompt="Leave an anonymous note for everyone. What have you noticed since you arrived?", fields=["text"], benefit="insight"),
    2: dict(name="Pass a clue", prompt="Choose one guest and privately pass them a clue.", fields=["target", "text"], benefit="extra_use"),
    3: dict(name="Pair two guests", prompt="Pair two guests to show who you think belongs together.", fields=["target", "target2"], benefit="insight"),
    4: dict(name="Public statement", prompt="Tell the room where you were when the lights went out.", fields=["text"], benefit="shield"),
    5: dict(name="Vouch for someone", prompt="Publicly vouch for one guest. Everyone will see who you trust.", fields=["target"], benefit="shield"),
}
SIGNATURE = {
    "skimmer": dict(name="Cover the gap", prompt="Post an anonymous note giving a plausible reason for a missing amount.", fields=["text"], mode="anon", benefit="shield"),
    "fraud_partner": dict(name="Paper over it", prompt="Post a signed note vouching for one public clue.", fields=["text"], mode="signed", benefit="insight"),
    "blackmailer": dict(name="Turn the screw", prompt="Send one anonymous private message (140 characters) to a guest.", fields=["target", "text"], mode="tip", benefit="insight", limit=140),
    "record_keeper": dict(name="Read the log", prompt="Share one line from your notes on the case feed.", fields=["text"], mode="signed", benefit="insight"),
    "chaos_agent": dict(name="Stir the pot", prompt="Post a pointed question to the case feed.", fields=["text"], mode="signed", benefit="insight"),
}


def _role(s, name):
    r = next((k for k, p in s["players"].items() if p["name"].lower() == name.lower()), None)
    if r is None or r == s["archivist"]["role"]:
        raise ValueError("Only investigators take challenges.")
    return r


def _mine(st, name, code):
    return [u for u in st["uses"] if u.get("challenge") and u["player"] == name and str(u["date"]).startswith(code + ":")]


def _daily_def(s, day):
    d = dict(DAILY.get(day) or DAILY[5])
    d.update(((s.get("case") or {}).get("challenges") or {}).get(str(day)) or {})  # optional per-pack wording
    d.setdefault("public", day not in PRIVATE_DAILY)  # public unless the challenge is a private message
    return d


def _sig_def(s, role):
    sig = SIGNATURE.get(role)
    if not sig:
        return None
    return dict(sig, name=sk(sig["name"], s), prompt=sk(sig["prompt"], s), public=sig["mode"] != "tip")


def status(s, name, code, day, st=None):
    if not enabled(s):
        raise ValueError("Challenges are not switched on for this game.")
    role = _role(s, name)
    mine = _mine(st if st is not None else A._load(), name, code)
    sig = _sig_def(s, role)
    daily = _daily_def(s, day)
    daily.update(name=sk(daily["name"], s), prompt=sk(daily["prompt"], s))
    return dict(
        day=day,
        enabled=True,
        daily=dict(daily, done=any(u["kind"] == "daily" and u["date"] == f"{code}:day{day}" for u in mine)),
        signature=dict(sig, done=any(u["kind"] == "signature" for u in mine)) if sig and 2 <= day <= 4 else None,
        benefits_left=max(0, CAP - sum(1 for u in mine if u.get("benefit"))),
    )


def enabled(s):
    """Challenges are opt-in per game, chosen when the case is started."""
    return bool((s.get("features") or {}).get("challenges"))


def shields_for(name, code):
    """Shields this player earned in the given game only. No code, no shields."""
    if not code:
        return 0
    return sum(1 for u in A._load()["uses"]
               if u.get("shield") and u["player"] == name and str(u["date"]).startswith(code + ":"))


def _target(s, me, arg):
    """Accept a guest's name (from the picker) or their smart-lock ID like '#3'."""
    want = (arg or "").strip().casefold()
    t = next((r for r, p in s["players"].items() if p["name"].casefold() == want), None) if want else None
    if t is None:
        try:
            t = A.role_of(s, arg)
        except Exception:
            raise ValueError("Choose a guest from the list.")
    if t == s["archivist"]["role"] or s["players"][t]["name"] == me:
        raise ValueError("Choose a different guest.")
    return t


def do(s, name, code, day, kind, data, rng=None):
    rng = rng or random.SystemRandom()
    with A._USE_LOCK:  # one tap, one claim
        st = A._load()
        role = _role(s, name)
        d = status(s, name, code, day, st).get("daily" if kind == "daily" else "signature")
        if not d:
            raise ValueError("That challenge is not available today.")
        if d["done"]:
            raise ValueError("Already completed.")
        text = (data.get("text") or "").strip()
        if "text" in d["fields"] and not 1 <= len(text) <= d.get("limit", 280):
            raise ValueError(f"Write between 1 and {d.get('limit', 280)} characters.")
        t1 = _target(s, name, data.get("target")) if "target" in d["fields"] else None
        t2 = _target(s, name, data.get("target2")) if "target2" in d["fields"] else None
        if t1 and t2 and t1 == t2:
            raise ValueError("Choose two different guests.")
        n1 = s["players"][t1]["name"] if t1 else ""
        n2 = s["players"][t2]["name"] if t2 else ""
        quote = verbatim(text)  # the player's own words are never re-skinned or time-shifted
        public, tips = None, []
        if kind == "daily" and not d["public"]:
            tips = [{"name": n1, "message": f"*A CLUE FROM A FELLOW GUEST (unverified)*\n\n\u201c{quote}\u201d"}]
        elif kind == "daily":
            if day == 1: public = f"*GUESTBOOK NOTE (anonymous)*\n\n\u201c{quote}\u201d"
            if day == 3: public = f"*SEATING PLAN*\n{name} paired {n1} with {n2}."
            if day == 4: public = f"*STATEMENT from {name}*\n\n\u201c{quote}\u201d"
            if day == 5: public = f"*{name} vouches for {n1}.*"
        elif d["mode"] == "anon": public = f"*ANONYMOUS NOTE*\n\n\u201c{quote}\u201d"
        elif d["mode"] == "signed": public = f"*NOTE from {name}*\n\n\u201c{quote}\u201d"
        else: tips = [{"name": n1, "message": f"*ANONYMOUS MESSAGE*\n\n\u201c{quote}\u201d"}]

        got = [u for u in _mine(st, name, code) if u.get("benefit")]
        benefit = d["benefit"]
        if role == "killer" and benefit == "shield":
            benefit = "extra_use"  # the Killer never gets a Shield
        if len(got) >= CAP:
            benefit = None  # check the cap before refunding anything
        if benefit == "extra_use":
            refunded = False
            daily_keys = {a["key"] for a in A.ABILITIES.get(role, []) if a["limit"] == "day"}
            for u in reversed(st["uses"]):
                if u["player"] == name and u["key"] in daily_keys and u["date"] == f"{code}:day{day}" and not u.get("refunded"):
                    u["refunded"] = refunded = True
                    break
            benefit = "extra_use" if refunded else "insight"
        if benefit == "insight" and any(u["benefit"] == "insight" for u in got):
            benefit = None
        why = "\nNo benefit this time. You have used all your benefits for this game."
        line = "*CHALLENGE COMPLETE*"
        if benefit == "insight":
            if role == "killer":
                line += "\n" + A.cover(s, role, None, rng, st)["reply"]
            else:
                others = [r for r in s["players"] if r not in (role, s["archivist"]["role"])]
                res = A.overhear(s, role, s["ids"][t1 or rng.choice(others)], rng, st)
                if res.get("spent", True):
                    line += "\n" + res["reply"]
                else:
                    benefit, why = None, "\nNo new lead turned up this time."
        elif benefit == "extra_use":
            line += "\nOne of your daily powers is ready to use again."
        elif benefit == "shield":
            line += "\nShield armed: one naming that would expose your secret is cancelled."
        if benefit is None and why not in line:
            line += why
        line = sk(line, s)
        public = sk(public, s) if public else None
        tips = [dict(t, message=sk(t["message"], s)) for t in tips]
        st["uses"].append(dict(date=f"{code}:day{day}", player=name, key="challenge:" + kind, challenge=True,
                               kind=kind, benefit=benefit, name=d["name"], reply=line, public=public,
                               shield=benefit == "shield", tips=tips, arg="", planted=None, gm_note=""))
        A._save(st)
    return dict(ok=True, reply=line, benefit=benefit, posted=bool(public))
