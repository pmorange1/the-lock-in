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


def _resolve(s, name, role, day, kind, data, d, got, rng, lead_state, refund):
    """Work out one challenge answer: what is posted, who is messaged, and the reward.

    got: this player's earlier rewarded challenge entries in this game.
    lead_state: the ability state used for leads (kept so a lead is never repeated).
    refund: callback that refreshes one of today's daily powers and returns True if it did.
    """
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

    benefit = d["benefit"]
    if role == "killer" and benefit == "shield":
        benefit = "extra_use"  # the Killer never gets a Shield
    if len(got) >= CAP:
        benefit = None  # check the cap before refunding anything
    if benefit == "extra_use":
        benefit = "extra_use" if refund(role) else "insight"
    if benefit == "insight" and any(u.get("benefit") == "insight" for u in got):
        benefit = None
    why = "\nNo benefit this time. You have used all your benefits for this game."
    line = "*CHALLENGE COMPLETE*"
    if benefit == "insight":
        if role == "killer":
            line += "\n" + A.cover(s, role, None, rng, lead_state)["reply"]
        else:
            others = [r for r in s["players"] if r not in (role, s["archivist"]["role"])]
            res = A.overhear(s, role, s["ids"][t1 or rng.choice(others)], rng, lead_state)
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
    return dict(player=name, key="challenge:" + kind, challenge=True, kind=kind, benefit=benefit,
                name=d["name"], reply=line, public=public, shield=benefit == "shield", tips=tips,
                arg="", planted=None, gm_note="")


def _daily_keys(role):
    return {a["key"] for a in A.ABILITIES.get(role, []) if a["limit"] == "day"}


def do(s, name, code, day, kind, data, rng=None):
    """Legacy single-game mode: the shared ability log, keyed by room code."""
    rng = rng or random.SystemRandom()
    with A._USE_LOCK:  # one tap, one claim
        st = A._load()
        role = _role(s, name)
        d = status(s, name, code, day, st).get("daily" if kind == "daily" else "signature")
        if not d:
            raise ValueError("That challenge is not available today.")
        if d["done"]:
            raise ValueError("Already completed.")
        got = [u for u in _mine(st, name, code) if u.get("benefit")]

        def refund(role):
            for u in reversed(st["uses"]):
                if u["player"] == name and u["key"] in _daily_keys(role) and u["date"] == f"{code}:day{day}" and not u.get("refunded"):
                    u["refunded"] = True
                    return True
            return False

        ev = _resolve(s, name, role, day, kind, data, d, got, rng, st, refund)
        st["uses"].append(dict(ev, date=f"{code}:day{day}"))
        A._save(st)
    return dict(ok=True, reply=ev["reply"], benefit=ev["benefit"], posted=bool(ev["public"]))


# ---------- account games: history lives in the game's own ability events ----------

def _game_mine(events, name):
    return [r["event"] for r in events
            if (r.get("event") or {}).get("challenge") and str(r["event"].get("player", "")).casefold() == name.casefold()]


def status_game(s, name, game_id, day, day_key, events=None):
    """Challenge status for one player in one account game. day_key is the game's '<x>:day<n>' stamp."""
    if not enabled(s):
        raise ValueError("Challenges are not switched on for this game.")
    from account_store import list_game_ability_events
    role = _role(s, name)
    mine = _game_mine(events if events is not None else list_game_ability_events(game_id), name)
    sig = _sig_def(s, role)
    daily = _daily_def(s, day)
    daily.update(name=sk(daily["name"], s), prompt=sk(daily["prompt"], s))
    return dict(
        day=day,
        enabled=True,
        daily=dict(daily, done=any(u["kind"] == "daily" and u.get("date") == day_key for u in mine)),
        signature=dict(sig, done=any(u["kind"] == "signature" for u in mine)) if sig and 2 <= day <= 4 else None,
        benefits_left=max(0, CAP - sum(1 for u in mine if u.get("benefit"))),
    )


def do_game(s, name, account_id, game_id, day, day_key, kind, data, rng=None):
    """Take one challenge in an account game. Saved as one ability event, so feeds and history pick it up."""
    from account_store import list_game_ability_events, save_game_ability_event
    rng = rng or random.SystemRandom()
    with A._USE_LOCK:  # one tap, one claim
        events = list_game_ability_events(game_id)
        role = _role(s, name)
        d = status_game(s, name, game_id, day, day_key, events).get("daily" if kind == "daily" else "signature")
        if not d:
            raise ValueError("That challenge is not available today.")
        if d["done"]:
            raise ValueError("Already completed.")
        mine_rows = [r for r in events if r.get("account_id") == account_id]
        got = [u for u in _game_mine(mine_rows, name) if u.get("benefit")]
        lead_state = {"used_leads": {}}
        for r in mine_rows:
            if isinstance((r.get("event") or {}).get("used_leads"), dict):
                lead_state["used_leads"] = r["event"]["used_leads"]
        refunded = {}

        def refund(role):
            keys = _daily_keys(role)
            used = [r["event"]["key"] for r in mine_rows
                    if r["event"].get("key") in keys and r["event"].get("date") == day_key]
            back = [r["event"].get("refund_key") for r in mine_rows
                    if r["event"].get("refund_key") and r["event"].get("date") == day_key]
            for k in reversed(used):
                if used.count(k) > back.count(k):
                    refunded["key"] = k
                    return True
            return False

        ev = _resolve(s, name, role, day, kind, data, d, got, rng, lead_state, refund)
        ev.update(date=day_key, used_leads=lead_state.get("used_leads", {}))
        if refunded.get("key"):
            ev["refund_key"] = refunded["key"]
        save_game_ability_event(game_id, account_id, name, ev)
    return dict(ok=True, reply=ev["reply"], benefit=ev["benefit"], posted=bool(ev["public"]))


def shields_for_game(s, game_id):
    """Shields per player in one account game. Empty unless challenges are on."""
    if not enabled(s):
        return {}
    from account_store import list_game_ability_events
    out = {}
    for r in list_game_ability_events(game_id):
        e = r.get("event") or {}
        if e.get("challenge") and e.get("shield") and e.get("player"):
            out[e["player"]] = out.get(e["player"], 0) + 1
    killer = s["players"]["killer"]["name"]
    out.pop(killer, None)  # belt and braces: the Killer never holds a Shield
    return out
