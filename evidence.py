"""Door logs and public evidence, generated only from roles that are in play."""
import re

from roles import ROLE

WIFI_WINDOWS = {"killer": ("23:01", "23:21"), "lock_specialist": ("23:07", "23:14"), "skimmer": ("23:06", "23:15"),
                "kitty_thief": ("23:05", "23:21"), "router": ("23:03", "23:19")}


def _m(t):
    h, mi = t.split(":")
    return int(h) * 60 + int(mi)


def intervals(s, role):
    v = s["variants"]
    return {
        "kitty_thief": [("22:50", "23:20")],
        "killer": [("23:01", "23:04"), (v["entry_time"], "23:20")],
        "keyholder": [("23:02", "23:04")] if v["door2_method"] == "pin" else [],
        "lock_specialist": [("23:06" if v["decoy"] == "lock_specialist" else "23:07", "23:12")],
        "skimmer": [("23:06", v["skimmer_out"])],
    }.get(role, [])


def below_at(s, hhmm):
    t = _m(hhmm)
    return [r for r in s["ids"] if any(_m(a) <= t < _m(b) for a, b in intervals(s, r))]


def pin_holders(s):
    v, pr = s["variants"], s["ids"]
    second = ("kitty_thief" if v["opener2"] == "kitty_thief" else "skimmer" if "skimmer" in pr
              else "lock_specialist" if "lock_specialist" in pr else None)
    return {"host": [r for r in ("keyholder", "lock_specialist") if r in pr], "inner": ["killer"] + ([second] if second else [])}


def nest_counts(s):
    people = {r for t in range(_m("23:10"), _m("23:15")) for r in below_at(s, f"{t // 60:02d}:{t % 60:02d}")}
    untapped = {"killer"} | ({"lock_specialist"} if s["variants"]["decoy"] == "lock_specialist" else set())
    return len(people), len(people - untapped)


def build_door1(ids, v, present):
    ev, passes = [], []
    has = present.__contains__

    def tap(t, role, people=1):
        ev.append((t, "tap", ids[role]))
        passes.append(dict(time=t, people=people, beeps=1))

    pin = v["door2_method"] == "pin"
    scout = v["opener2"] == "killer"
    if has("kitty_thief"):
        tap("22:50", "kitty_thief")
    tap("23:01", "killer")
    if has("keyholder") and pin:
        tap("23:02", "keyholder")
        if v["decoy"] != "keyholder":
            tap("23:04", "keyholder")
    tap("23:04", "killer", 2 if v["decoy"] == "keyholder" else 1)
    ev.append(("23:05", "sys", "_[ROUTER REBOOT — INDOOR <<camera_caps>> OFFLINE]_" if has("router")
               else "_[POWER FLICKER — INDOOR <<camera_caps>> OFFLINE]_"))
    if has("skimmer"):
        tap("23:06", "skimmer", 2 if v["decoy"] == "lock_specialist" else 1)
    if has("lock_specialist"):
        if v["decoy"] != "lock_specialist":
            tap("23:07", "lock_specialist", 2 if scout else 1)
        tap("23:12", "lock_specialist", 1 if scout else 2)
    if has("skimmer"):
        tap(v["skimmer_out"], "skimmer", 2 if (v["cue_role"] == "skimmer" or v["exit_mode"] == "tailgate_skimmer") else 1)
    ev.append(("23:17", "sys", "_[<<camera_caps>> BACK ONLINE]_"))
    if has("kitty_thief"):
        tap("23:20", "kitty_thief", 2 if v["exit_mode"] == "tailgate_kitty" else 1)
    if v["exit_mode"] == "wedge":
        passes.append(dict(time="23:20", people=1, beeps=0))
    if v["self_wedge"]:
        passes.append(dict(time="23:12", people=1, beeps=0))
    order = sorted(range(len(ev)), key=lambda i: (_m(ev[i][0]), i))
    log = [{"time": ev[i][0], "kind": ev[i][1], "value": ev[i][2]} for i in order]
    passes.sort(key=lambda p: _m(p["time"]))
    return log, passes


def log_lines(s):
    return [f"`{e['time']}` — " + (f"*{e['value']}*" if e["kind"] == "tap" else e["value"]) for e in s["door1_log"]]


def zero_tap_roles(s):
    tapped = {e["value"] for e in s["door1_log"] if e["kind"] == "tap"}
    return [r for r, i in s["ids"].items() if i not in tapped]


def twist_text(s):
    v = s["variants"]
    if s["twist"] == "wifi_minutes":
        a, b = WIFI_WINDOWS[v["wifi_owner"]]
        return f"*TWIST — SIGNAL LOSS*\n\nA closer read of the router log: the Wi-Fi gap lasted exactly *{_m(b) - _m(a)} minutes*."
    if s["twist"] == "coaster_time":
        t = {"killer": v["entry_time"], "kitty_thief": "23:20", "lock_specialist": "23:08", "skimmer": "23:06"}[v["coaster_owner"]]
        rel = "before" if _m(t) < _m("23:10") else "after"
        return f"*TWIST — THE COASTER'S CLOCK*\n\nCompression analysis: the silicone coaster was placed *{rel}* `23:10`."
    rel = "before `22:00`" if v["glove_by"] == "router" else "after `22:30`"
    return f"*TWIST — FIBRE ANALYSIS*\n\nThe torn glove finger was dropped *{rel}*."


def build_evidence(s):
    """Public evidence items: key, day (2-4), title, text, summary, reliability, truth (for the reveal)."""
    I, v, pr, case = s["ids"], s["variants"], set(s["ids"]), s["case"]
    switch = bool(case.get("vessel_switch"))
    zn = len(zero_tap_roles(s))
    items = []

    def add(key, day, hour, title, text, summary, rel, truth):
        items.append(dict(key=key, day=day, hour=hour, title=title, text=text, summary=summary, reliability=rel, truth=truth))

    add("door1", 2, "09:30", "Door 1 smart-lock logs",
        "*EVIDENCE — DOOR 1 SMART-LOCK LOGS*\n\n" + "\n".join(log_lines(s)) +
        f"\n\n_Zero Door 1 taps logged for {'one ID' if zn == 1 else f'{zn} IDs'}._",
        f"Door 1 logged who went below and when; {'one ID' if zn == 1 else f'{zn} IDs'} never tapped at all.", "reliable",
        "The log is accurate. Untapped passes (a second person on one tap, or a held door) do not show in it.")
    d2 = []
    if "lock_specialist" in pr:
        d2.append("`23:10` unlock (6s)")
    d2.append("`23:14` unlock (9s)" if v["door2_method"] == "pin" else "`23:14` door-ajar warning, no keypad entry (cleared `23:16`)")
    blackout = ("• *Router:* Manual reset via physical pinhole at `23:05`." if "router" in pr
                else "• *Power:* A brief power flicker at `23:05` took the <<camera>> offline until `23:17`.")
    ph = pin_holders(s)
    nh, ni = len(ph["host"]), len(ph["inner"])
    add("door2", 2, "14:00", "Door 2 and blackout audit",
        "*EVIDENCE — DOOR 2 & BLACKOUT AUDIT*\n\n• *Door 2:* " + "; ".join(d2) + ".\n" + blackout +
        f"\n• *PINs:* <<pin_host>> issued to {nh} ID{'s' if nh != 1 else ''}; <<pin_inner>> issued to {ni} ID{'s' if ni != 1 else ''}.",
        "The inner door opened " + ("twice" if "lock_specialist" in pr and v["door2_method"] == "pin" else "once") +
        ", and the cameras were down from 23:05 to 23:17.", "reliable",
        "Door 2 method this run: " + ("both PINs at 23:14" if v["door2_method"] == "pin" else "the latch was left ajar from the 23:10 opening"))
    if switch:
        tox = ("• *Toxin:* Concentrated *<<poison>>* was found in the glass beside <<victim>>.\n"
               "• *Vessel:* That glass does not match the glass <<victim>> was seen pouring at `22:58` (the upstairs batch <<vessel>> was clean).")
    else:
        tox = ("• *Toxin:* Concentrated *<<poison>>* dropped directly into <<victim>>'s <<drink_plain>> glass at `23:14` "
               "(upstairs batch <<vessel>> from `22:58` was clean).")
    add("tox", 2, "19:30", "Toxicology and scene trace", "*EVIDENCE — TOXICOLOGY & SCENE TRACE*\n\n" + tox,
        "The poison was in the glass beside <<victim>>, and it was not the glass <<victim>> poured." if switch else "The poison went into the glass at 23:14.",
        "reliable", "The glass was switched for a pre-dosed one." if switch else "The poison went into the glass at 23:14.")
    cr = v["coaster_owner"]
    add("coaster", 3, "09:30", "Silicone coaster",
        "*EVIDENCE — DOOR 1 TRACE*\n\nA folded *black silicone coaster* with door-frame compression marks was found near Door 1.",
        "A folded silicone coaster was found by Door 1.", "reliable" if cr == "killer" else "red herring", f"The coaster belongs to {I[cr]} ({ROLE[cr]['name']}).")
    if "kitty_thief" in pr:
        g = v["glove_by"]
        add("glove", 3, "09:31", "Torn glove finger", "*EVIDENCE — SCENE ITEM*\n\nA *torn black nitrile glove finger* was recovered under the <<sofa>>.",
            "A torn glove finger was under the <<sofa>>.", "reliable" if g == "kitty_thief" else "planted", f"Gloves are {I['kitty_thief']}'s; left by {I[g]} ({ROLE[g]['name']}).")
        add("envelope", 3, "09:32", "Cash envelope", "*EVIDENCE — THE <<cash_label|upper>>*\n\nThe envelope was stuffed with strips of *<<newspaper_full>>*.",
            "The cash was swapped for newspaper.", "reliable", "The envelope was swapped at 22:55.")
    add("pins", 3, "13:00", "The 23:14 question",
        ("*EVIDENCE — THE 23:14 PIN PARADOX*\n\nDoor 2 unlocked at `23:14` (needing both PINs). Compare movements, PINs and timelines to see how both came together."
         if v["door2_method"] == "pin" else
         "*EVIDENCE — THE 23:14 DOOR-AJAR*\n\nDoor 2 logged no keypad entry at `23:14`, only a door-ajar warning. Compare movements and timelines to see who could have left it unlatched."),
        "Someone got through Door 2 at 23:14, and the question is how.", "reliable",
        "Both PINs came together at 23:14." if v["door2_method"] == "pin" else "The latch was left ajar by the 23:10 opening.")
    tw = twist_text(s)
    add("twist", 3, "20:00", "Twist clue", tw, re.sub(r"\*", "", tw.split("\n\n", 1)[1]), "reliable", "A true extra clue.")
    chime = "Door 2's chime" if v["door2_method"] == "pin" else "a soft latch click"
    add("wifi", 4, "09:30", "Phone mic and Wi-Fi logs",
        "*EVIDENCE — PHONE MIC & WI-FI LOGS*\n\n• *<<victim>>'s phone:* Call ended at `23:12`; ambient mic captured " + chime +
        " at `23:14`, one light set of footsteps, and a glass clink.\n• *Upstairs Wi-Fi:* One player's phone left the upstairs Wi-Fi between `23:01` and `23:21`.",
        "One phone left the upstairs Wi-Fi between 23:01 and 23:21; the call ended at 23:12.", "ambiguous", f"The Wi-Fi gap is {I[v['wifi_owner']]} ({v['wifi_owner']}).")
    m = s["motive"]
    add("draft", 4, "14:00", "Unsent draft",
        "*EVIDENCE — <<victim|upper>>'S UNSENT DRAFT*\n\nFound on <<victim>>'s phone, never sent, recipient blank:\n\n_\"" + m["draft"] + "\"_",
        "<<victim>> left an unsent message about someone's secret.", "reliable", f"The draft points at the Killer's motive ({m['short']}).")
    for k, it in enumerate([i for i in items if i["day"] <= 4], 1):
        it["no"] = k
    return items
