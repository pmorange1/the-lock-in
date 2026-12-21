"""Role abilities for The Lock-In. Results are system-true, except the Killer's Misdirect tip,
the Rumourmonger's hearsay and the Frame Artist's plant, which are deliberately unreliable."""
import json
import random
import re
import threading
import os
from datetime import date
from pathlib import Path

from evidence import WIFI_WINDOWS, _m, below_at, pin_holders
from skin import sk, verbatim
from variations import to_canonical, to_display

from paths import data_file
LOG_PATH = data_file("ability_log.json")
PLANT_ITEMS = {"glove": "torn black nitrile glove finger", "coaster": "folded black silicone coaster",
               "bottle": "small brown dropper bottle", "keycard": "spare keycard"}


def role_of(s, text):
    m = re.search(r"(\d+)", text or "")
    if not m:
        raise ValueError("Give an ID like '#3'.")
    want = f"ID #{int(m.group(1))}"
    for r, i in s["ids"].items():
        if i == want:
            return r
    raise ValueError(f"{want} is not in this game.")


def yn(b):
    return "*YES*" if b else "*NO*"


def cover(s, role, arg, rng, st):
    v = s["variants"]
    return dict(reply="*COVER TRACKS*\n"
                f"• Wi-Fi gap points at you: {yn(v['wifi_owner'] == 'killer')}\n"
                f"• Silicone coaster points at you: {yn(v['coaster_owner'] == 'killer')}\n"
                f"• Glove finger points at you: {yn(v['glove_by'] == 'killer')}", gm_note="Truthful.")


def misdirect(s, role, arg, rng, st):
    target = role_of(s, arg)
    if target == "killer":
        raise ValueError("Pick an ID other than your own.")
    pool = [r for r in s["ids"] if r not in ("killer", s["archivist"]["role"], target)]
    chosen = rng.sample(pool, min(2, len(pool)))
    msg = (f"*UNVERIFIED TIP (anonymous)*\n\nA source says *{s['ids'][target]}* was seen near Door 2 around `23:10`.\n\n"
           "_Source unknown. Treat as testimony, not evidence._")
    return dict(reply=f"*MISDIRECT*\nYour anonymous tip about *{s['ids'][target]}* has been delivered privately to two players.",
                tips=[(s["players"][r]["name"], s["players"][r]["phone"], msg) for r in chosen],
                gm_note="Unverified tip from the Killer. Send the DMs below as written; never confirm or deny.")


def eavesdrop_door(s, role, arg, rng, st):
    others = [r for r in below_at(s, "23:10") if r != "kitty_thief"]
    if not others:
        return dict(reply="*EAVESDROP*\nBehind the <<hide>>, you heard nobody else near Door 2 at `23:10`.", gm_note="Truthful (nobody).")
    return dict(reply=f"*EAVESDROP*\nBehind the <<hide>>, you caught a voice near Door 2 at `23:10`: *{s['ids'][rng.choice(others)]}*.", gm_note="Truthful.")


def lucky_find(s, role, arg, rng, st):
    return dict(reply=f"*LUCKY FIND*\nThe silicone coaster near Door 1 belongs to *{s['ids'][s['variants']['coaster_owner']]}*.", gm_note="Truthful.")


def keyholder(s, role, arg, rng, st):
    t = role_of(s, arg)
    ph = pin_holders(s)
    return dict(reply=f"*KEYHOLDER*\n*{s['ids'][t]}* holds a PIN: {yn(t in ph['host'] or t in ph['inner'])}.", gm_note="Truthful.")


def paper_trail(s, role, arg, rng, st):
    other = [r for r in pin_holders(s)["host"] if r != role]
    txt = f"The other <<pin_host>> holder is *{s['ids'][other[0]]}*." if other else "You are the only <<pin_host>> holder."
    return dict(reply=f"*PAPER TRAIL*\n{txt}", gm_note="Truthful.")


def _night_time(s, arg, lo, hi):
    """Read a time the player typed on this game's clock and return it on the engine's clock."""
    off = s["case"].get("clock_offset", 0)
    t = (arg or "").strip()
    c = to_canonical(t, off) if re.fullmatch(r"\d{2}:\d{2}", t) else ""
    if not c or not (lo <= c <= hi):
        a, b, eg = to_display(lo, off), to_display(hi, off), to_display("23:10", off)
        raise ValueError(f"Give a time between {a} and {b} like '{eg}'.")
    return c


def sensor_ping(s, role, arg, rng, st):
    t = _night_time(s, arg, "23:00", "23:20")
    return dict(reply=f"*SENSOR PING*\nAt `{t}` the <<sensor_name>> counted *{len(below_at(s, t))}* people below Door 1.", gm_note="Truthful (count only).")


def forensics(s, role, arg, rng, st):
    how = "a *tool* (something wedged the door)" if s["variants"]["entry_method"] == "coaster" else "*bare hands* (no tool, no trace)"
    return dict(reply=f"*DOOR FORENSICS*\nThe untapped entry through Door 1 was made with {how}.", gm_note="Truthful.")


def signal_trace(s, role, arg, rng, st):
    t = role_of(s, arg)
    return dict(reply=f"*SIGNAL TRACE*\nThe phone that left the upstairs Wi-Fi belongs to *{s['ids'][t]}*: {yn(s['variants']['wifi_owner'] == t)}.", gm_note="Truthful.")


def router_logs(s, role, arg, rng, st):
    a, b = WIFI_WINDOWS[s["variants"]["wifi_owner"]]
    return dict(reply="*ROUTER LOGS*\nPublished anonymously to the group.",
                public=f"*ROUTER LOGS RECOVERED*\n\nThe phone that left the upstairs Wi-Fi dropped at `{a}` and rejoined at `{b}`.",
                gm_note="Post the PUBLIC message to the group chat (do not say who requested it).")


def hallway_watch(s, role, arg, rng, st):
    t = _night_time(s, arg, "22:30", "23:40")
    hit = [p for p in s["door_passes"] if _m(t) <= _m(p["time"]) < _m(t) + 5]
    people, beeps = sum(p["people"] for p in hit), sum(p["beeps"] for p in hit)
    end = f"{(_m(t) + 5) // 60:02d}:{(_m(t) + 5) % 60:02d}"
    return dict(reply=f"*HALLWAY WATCH*\nFrom `{t}` to `{end}` Door 1 opened *{len(hit)}* time(s): *{beeps}* beep(s), *{people}* people crossed.",
                gm_note="Truthful (counts only).")


def overhear(s, role, arg, rng, st):
    from dossiers import intel_leads
    t = role_of(s, arg)
    used = st.setdefault("used_leads", {}).setdefault(t, [])
    fresh = [l for l in intel_leads(s) if l["role"] == t and l["text"] not in used]
    if not fresh:
        return dict(reply=f"*OVERHEARD*\nNothing new on *{s['ids'][t]}*.", gm_note="No unused leads.", spent=False)
    pick = rng.choice(fresh)
    used.append(pick["text"])
    return dict(reply=f"*OVERHEARD*\n{pick['text']}", gm_note="Truthful lead.")


def rumour(s, role, arg, rng, st):
    text = (arg or "").strip()
    if not text or len(text) > 280:
        raise ValueError("Give the rumour text (up to 280 characters).")
    return dict(reply="*RUMOUR*\nYour hearsay is now on the case feed, anonymously.",
                public=f"*HEARSAY (unverified)*\n\n\"{verbatim(text)}\"\n\n_Passed along by someone who heard it. Treat as testimony, not evidence._",
                gm_note="Post the PUBLIC message on the day the player asked for. Content is the player's, true or not.")


def plant(s, role, arg, rng, st):
    words = (arg or "").lower().split()
    item = next((k for k in PLANT_ITEMS if k in words), None)
    if item is None:
        raise ValueError(f"Give '<ID> <item>' where item is one of: {', '.join(PLANT_ITEMS)}.")
    target = role_of(s, arg)
    text = (f"*EVIDENCE ADDENDUM*\n\nA {PLANT_ITEMS[item]} was recovered from the <<coat_room>> among belongings tagged *{s['ids'][target]}*.")
    return dict(reply="*PLANT*\nYour item will be posted as an anonymous evidence addendum.", public=text,
                planted=dict(id=s["ids"][target], item=item, text=text),
                gm_note="FALSE evidence. Post the PUBLIC message before the Day 4 Evidence Challenge; it is added to that list automatically.")


H = {f.__name__: f for f in (cover, misdirect, eavesdrop_door, lucky_find, keyholder, paper_trail, sensor_ping, forensics,
                             signal_trace, router_logs, hallway_watch, overhear, rumour, plant)}

ABILITIES = {
    "killer": [
        dict(key="cover", name="Cover Tracks", limit="day", arg=None, fn="cover", blurb="Learn which of the three public tells (Wi-Fi gap, coaster, glove finger) point at you."),
        dict(key="misdirect", name="Misdirect", limit="game", arg="id", fn="misdirect", blurb="Name an ID. The Archivist sends an anonymous UNVERIFIED tip placing it near Door 2 at 23:10 to two other players. It may be a lie, and the Archivist never confirms it."),
    ],
    "kitty_thief": [
        dict(key="eavesdrop", name="Eavesdrop", limit="day", arg=None, fn="eavesdrop_door", blurb="Learn one ID (not you) who was below Door 1 at 23:10, if anyone."),
        dict(key="lucky", name="Lucky Find", limit="game", arg=None, fn="lucky_find", blurb="Learn who the silicone coaster belongs to."),
    ],
    "keyholder": [
        dict(key="keyholder", name="Keyholder", limit="day", arg="id", fn="keyholder", blurb="Learn whether a named ID holds any PIN."),
        dict(key="papertrail", name="Paper Trail", limit="game", arg=None, fn="paper_trail", blurb="Learn the other <<pin_host>> holder, if there is one."),
    ],
    "lock_specialist": [
        dict(key="ping", name="Sensor Ping", limit="day", arg="time", fn="sensor_ping", blurb="Learn how many people were below Door 1 at a minute between 23:00 and 23:20."),
        dict(key="forensics", name="Door Forensics", limit="game", arg=None, fn="forensics", blurb="Learn whether the untapped Door 1 entry used a tool or bare hands."),
    ],
    "router": [
        dict(key="trace", name="Signal Trace", limit="day", arg="id", fn="signal_trace", blurb="Learn whether a named ID's phone is the one that left the upstairs Wi-Fi."),
        dict(key="logs", name="Router Logs", limit="game", arg=None, fn="router_logs", blurb="Anonymously publish the exact time that phone dropped off and rejoined the Wi-Fi."),
    ],
    "lookout": [
        dict(key="watch", name="Hallway Watch", limit="day", arg="time", fn="hallway_watch", blurb="Learn how many times Door 1 opened, and how many beeps and people, in a 5-minute window (start 22:30-23:40)."),
    ],
    "witness": [
        dict(key="overhear", name="Overhear", limit="day", arg="id", fn="overhear", blurb="Learn one true lead about a named ID (not repeated)."),
    ],
    "rumourmonger": [
        dict(key="rumour", name="Rumour", limit="game", arg="text", fn="rumour", blurb="Introduce one piece of public hearsay (up to 280 characters) on a day you choose. Tell the Archivist the day."),
    ],
    "frame_artist": [
        dict(key="plant", name="Plant", limit="game", arg="idpair", fn="plant", blurb="Plant one false physical item among a named ID's belongings: glove, coaster, bottle or keycard. It is posted as an anonymous evidence addendum."),
    ],
}


def ability_lines(role):
    out = []
    for a in ABILITIES.get(role, []):
        when = "once per day" if a["limit"] == "day" else "once per game"
        tail = {"id": " <ID>", "time": " <HH:MM>", "text": " <your rumour>", "idpair": " <ID> <item>"}.get(a["arg"], "")
        out.append(f"• *{a['name']}* ({when}): {a['blurb']} Use it in the player app under More, then Role powers.")
    return out


def _load():
    if not LOG_PATH.exists():
        return {
            "uses": [],
            "used_leads": {},
            "planted": []
        }

    try:
        data = json.loads(LOG_PATH.read_text(encoding="utf-8"))

        if not isinstance(data, dict):
            raise ValueError("Ability history is not a valid object.")

        data.setdefault("uses", [])
        data.setdefault("used_leads", {})
        data.setdefault("planted", [])

        if not isinstance(data["uses"], list):
            raise ValueError("Ability history has an invalid uses list.")

        return data

    except Exception as e:
        raise RuntimeError(
            "Ability history could not be read. "
            "No new ability can safely be recorded until the game master checks the ability log."
        ) from e


def _save(st):
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

    temp_path = LOG_PATH.with_name(LOG_PATH.name + ".tmp")

    try:
        temp_path.write_text(
            json.dumps(st, indent=2),
            encoding="utf-8"
        )

        os.replace(temp_path, LOG_PATH)

    except Exception as e:
        try:
            if temp_path.exists():
                temp_path.unlink()
        except OSError:
            pass

        raise RuntimeError(
            "Your ability could not be saved. "
            "It has not been confirmed as used. Please contact the Archivist."
        ) from e


def planted_items():
    return _load().get("planted", [])


def status_for(s, player_name, day=None):
    day = day or str(date.today())
    role = next((r for r, p in s["players"].items() if p["name"].lower() == player_name.lower()), None)
    if role is None or role == s["archivist"]["role"]:
        raise ValueError(f"{player_name!r} is not an investigator.")
    if role not in ABILITIES:
        raise ValueError(f"{s['players'][role]['name']} has no abilities (their role works through private knowledge).")
    st = _load()
    rows = []
    for a in ABILITIES[role]:
        n = [u for u in st["uses"] if u["player"] == s["players"][role]["name"] and u["key"] == a["key"]]
        used = bool(n) if a["limit"] == "game" else any(u["date"] == day and not u.get("refunded") for u in n)
        rows.append((a, used))
    return role, rows


_USE_LOCK = threading.Lock()


def use_ability(*args, **kwargs):
    with _USE_LOCK:  # a double tap must not spend or publish twice
        return _use_ability(*args, **kwargs)


def feed(player_name, case_code):
    """This game's ability results, split by who may see them. Read-only, so refreshing never duplicates."""
    public, private, planted = [], [], []
    me = (player_name or "").casefold()
    for i, u in enumerate(_load().get("uses", [])):
        code, _, day = str(u.get("date", "")).partition(":day")
        if code != case_code or not day.isdigit():
            continue
        item = {"id": f"ability_{case_code}_{i}", "day": int(day)}
        if u.get("planted"):
            planted.append({**item, "title": "Evidence addendum", "text": u["planted"]["text"]})
        elif u.get("public"):
            public.append({**item, "title": "Case update", "text": u["public"]})
        if u.get("player", "").casefold() == me and u.get("reply"):
            private.append({**item, "title": u.get("name") or "Your power", "text": u["reply"]})
        for n, t in enumerate(u.get("tips") or []):
            if (t.get("name") or "").casefold() == me:
                private.append({**item, "id": f"{item['id']}_{n}", "title": "Anonymous tip", "text": t.get("message", "")})
    return public, private, planted


def _use_ability(s, player_name, key, arg=None, day=None, preview=False, rng=None):
    rng = rng or random.SystemRandom()
    day = day or str(date.today())
    role, rows = status_for(s, player_name, day)
    match = [(a, used) for a, used in rows if a["key"] == key]
    if not match:
        raise ValueError(f"{s['players'][role]['name']} has no ability '{key}'. Theirs: {', '.join(a['key'] for a, _ in rows)}")
    a, used = match[0]
    if used:
        raise ValueError(f"'{a['name']}' is already used ({'today' if a['limit'] == 'day' else 'this game'}).")
    st = _load()
    res = H[a["fn"]](s, role, arg, rng, st)
    for k in ("reply", "public"):
        if res.get(k):
            res[k] = sk(res[k], s)
    if res.get("planted"):
        res["planted"]["text"] = sk(res["planted"]["text"], s)
    res["tips"] = [(n, p, sk(m, s)) for n, p, m in res.get("tips", [])]
    res["player"], res["phone"] = s["players"][role]["name"], s["players"][role]["phone"]
    
    if not preview and res.get("spent", True):
        st["uses"].append({
            "date": day,
            "player": res["player"],
            "key": key,
            "arg": arg or "",
            "name": a["name"],
            "reply": res.get("reply"),
            "public": res.get("public"),
            "planted": res.get("planted"),
            "gm_note": res.get("gm_note"),
            "tips": [
                {"name": n, "message": m}
                for n, _p, m in res.get("tips", [])
            ],
        })

        if res.get("planted"):
            st.setdefault("planted", []).append(res["planted"])

        _save(st)

    return res

def status_for_game(s, player_name, account_id, game_id, day=None):
    """Return ability status using only this account's history in this game."""
    from account_store import list_game_ability_events

    day = day or str(date.today())
    role = next(
        (
            r for r, p in s["players"].items()
            if p["name"].lower() == player_name.lower()
        ),
        None,
    )

    if role is None or role == s["archivist"]["role"]:
        raise ValueError(f"{player_name!r} is not an investigator.")

    if role not in ABILITIES:
        raise ValueError(
            f"{s['players'][role]['name']} has no abilities."
        )

    history = list_game_ability_events(game_id, account_id)
    rows = []

    for ability in ABILITIES[role]:
        uses = [
            item["event"]
            for item in history
            if item.get("event", {}).get("player", "").casefold()
            == player_name.casefold()
            and item.get("event", {}).get("key") == ability["key"]
        ]

        # A challenge reward can refresh a daily power: it is saved as a refund_key on that day.
        refunds = sum(
            1 for item in history
            if item.get("event", {}).get("refund_key") == ability["key"]
            and item.get("event", {}).get("date") == day
        )
        used = (
            bool(uses)
            if ability["limit"] == "game"
            else sum(1 for item in uses if item.get("date") == day) > refunds
        )
        rows.append((ability, used))

    return role, rows


def use_game_ability(
    s,
    player_name,
    account_id,
    game_id,
    key,
    arg=None,
    day=None,
    preview=False,
    rng=None,
):
    """Use an ability with history isolated to one game and account."""
    from account_store import (
        list_game_ability_events,
        save_game_ability_event,
    )

    with _USE_LOCK:
        rng = rng or random.SystemRandom()
        day = day or str(date.today())

        role, rows = status_for_game(
            s, player_name, account_id, game_id, day
        )

        match = [
            (ability, used)
            for ability, used in rows
            if ability["key"] == key
        ]

        if not match:
            raise ValueError(
                f"{s['players'][role]['name']} has no ability '{key}'."
            )

        ability, used = match[0]

        if used:
            raise ValueError(
                f"'{ability['name']}' is already used "
                f"({'today' if ability['limit'] == 'day' else 'this game'})."
            )

        history = list_game_ability_events(game_id, account_id)
        state = {"used_leads": {}}

        for item in history:
            previous = item.get("event", {})
            saved_leads = previous.get("used_leads")
            if isinstance(saved_leads, dict):
                state["used_leads"] = saved_leads

        result = H[ability["fn"]](
            s, role, arg, rng, state
        )

        for field in ("reply", "public"):
            if result.get(field):
                result[field] = sk(result[field], s)

        if result.get("planted"):
            result["planted"]["text"] = sk(
                result["planted"]["text"], s
            )

        result["tips"] = [
            (name, phone, sk(message, s))
            for name, phone, message in result.get("tips", [])
        ]

        result["player"] = s["players"][role]["name"]
        result["phone"] = s["players"][role]["phone"]

        if not preview and result.get("spent", True):
            event = {
                "date": day,
                "player": result["player"],
                "key": key,
                "arg": arg or "",
                "name": ability["name"],
                "reply": result.get("reply"),
                "public": result.get("public"),
                "planted": result.get("planted"),
                "gm_note": result.get("gm_note"),
                "tips": [
                    {"name": name, "message": message}
                    for name, _phone, message in result.get("tips", [])
                ],
                "used_leads": state.get("used_leads", {}),
            }

            save_game_ability_event(
                game_id,
                account_id,
                result["player"],
                event,
            )

        return result


def feed_game(game_id, account_id, player_name):
    """Return public and account-private ability results for one game."""
    from account_store import list_game_ability_events
    from game_store import read_game_json

    assignments = read_game_json(
        game_id,
        "player_assignments.json",
        [],
    )

    if not isinstance(assignments, list):
        raise ValueError("Game assignments are unavailable.")

    account_by_name = {
        str(item.get("player_name") or "").casefold(): str(
            item.get("account_id") or ""
        )
        for item in assignments
        if isinstance(item, dict)
    }

    public = []
    private = []
    events = list_game_ability_events(game_id)

    for row in events:
        event = row.get("event") or {}
        date_key = str(event.get("date") or "")
        _, separator, day_text = date_key.partition(":day")

        if not separator or not day_text.isdigit():
            continue

        item = {
            "id": f"game_ability_{row['id']}",
            "day": int(day_text),
        }

        planted = event.get("planted")
        if planted and planted.get("text"):
            public.append({
                **item,
                "title": "Evidence addendum",
                "text": planted["text"],
            })
        elif event.get("public"):
            public.append({
                **item,
                "title": "Case update",
                "text": event["public"],
            })

        if (
            row.get("account_id") == account_id
            and (event.get("reply") or "").strip()
        ):
            private.append({
                **item,
                "title": event.get("name") or "Your power",
                "text": event["reply"],
            })

        for index, tip in enumerate(event.get("tips") or []):
            recipient = account_by_name.get(
                str(tip.get("name") or "").casefold()
            )

            if recipient == account_id and tip.get("message"):
                private.append({
                    **item,
                    "id": f"{item['id']}_tip_{index}",
                    "title": "Anonymous tip",
                    "text": tip["message"],
                })

    public.reverse()
    private.reverse()

    return public, private


