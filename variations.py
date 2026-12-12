"""Replayability layer: four things that change from game to game on top of the role draw.

1. Night clock     - the whole night happens at a different time (shifted -45 to +15 minutes).
2. Murder method   - how the poison reached the victim (four methods, each with its own clue trail).
3. Release plan    - which day and hour each piece of public evidence drops (four plans).
4. Red herring     - one innocent player gets a suspicious-looking footprint and its own evidence item.

Everything inside the engine stays on the canonical clock (23:14 is always "the moment"), so the
door logic, abilities and tests are unchanged. The night clock is applied when text is rendered
(skin.py), and player-typed times are converted back with to_canonical().
"""
import re

# ---------------------------------------------------------------- 1. night clock
# Minutes; 13 possible starts, 0 = the classic night. Capped at +15 so the body is still found before midnight
# (every cold open says "by midnight").
CLOCK_OFFSETS = list(range(-45, 20, 5))
NIGHT_FROM, NIGHT_TO = 21 * 60 + 30, 26 * 60     # canonical night: 21:30 to 01:59 (02:00 = 26*60 on a 24h+ scale)
TIME = re.compile(r"(?<!\d)(?<!\d:)([01]\d|2[0-3]):([0-5]\d)(?!\d)(?!:\d)")   # HH:MM, not part of HH:MM:SS


def _ext(m):
    """Minutes after midnight on a night scale, so 00:30 sorts after 23:59."""
    return m + 1440 if m < 6 * 60 else m


def _fmt(m):
    m %= 1440
    return f"{m // 60:02d}:{m % 60:02d}"


def _mins(hhmm):
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def in_night(hhmm):
    return NIGHT_FROM <= _ext(_mins(hhmm)) < NIGHT_TO


def to_display(hhmm, offset):
    """Canonical night time -> the time players see this game. Daytime schedule times are untouched."""
    if not offset or not in_night(hhmm):
        return hhmm
    return _fmt(_ext(_mins(hhmm)) + offset)


def to_canonical(hhmm, offset):
    """A time a player typed (display clock) -> the engine's canonical clock."""
    if not offset:
        return hhmm
    m = _ext(_mins(hhmm)) - offset
    return _fmt(m) if NIGHT_FROM <= m < NIGHT_TO else hhmm


def shift_text(text, offset):
    if not offset:
        return text
    return TIME.sub(lambda mt: to_display(mt.group(0), offset), text)


# ---------------------------------------------------------------- 2. murder methods
# Each method changes the toxicology item, the sound on the victim's phone mic, one private clue,
# the Killer's own account, the Archivist file and the Day 5 reveal.
METHODS = {
    "dosed_glass": dict(
        name="Dosed glass", weight=3,
        tox="• *Toxin:* Concentrated *<<poison>>* dropped directly into <<victim>>'s <<drink_plain>> glass at `23:14` "
            "(upstairs batch <<vessel>> from `22:58` was clean).",
        tox_summary="The poison went into the glass at 23:14.",
        mic="a glass clink",
        killer="• You dosed <<victim>>'s <<drink>> glass with concentrated <<poison>> (the clean 22:58 <<vessel>> was never touched).",
        clue="• <<victim>>'s 22:58 <<drink_plain>> batch <<vessel>> upstairs was clean; the poison went into the glass after 23:10.",
        gm="dropped into the glass at 23:14.",
        reveal="entered at `23:14` and dropped concentrated *<<poison>>* directly into <<victim>>'s glass."),
    "glass_switch": dict(
        name="Switched glass", weight=2,
        tox="• *Toxin:* Concentrated *<<poison>>* was found in the glass beside <<victim>>.\n"
            "• *Vessel:* That glass does not match the glass <<victim>> was seen pouring at `22:58` (the upstairs batch <<vessel>> was clean).",
        tox_summary="The poison was in the glass beside <<victim>>, and it was not the glass <<victim>> poured.",
        mic="two glasses set down, one after the other",
        killer="• You swapped <<victim>>'s <<drink>> for an identical glass you had already dosed with concentrated <<poison>>, and took the original away.",
        clue="• The glass <<victim>> carried down at 22:58 had a chipped base. You have heard the glass found beside <<victim>> did not.",
        gm="the Killer swapped the victim's glass for a pre-dosed one.",
        reveal="entered at `23:14` and swapped <<victim>>'s glass for an identical one already dosed with *<<poison>>*, taking the original away."),
    "rim": dict(
        name="Poisoned rim", weight=2,
        tox="• *Toxin:* Concentrated *<<poison>>* was found as a film around the *rim* of <<victim>>'s glass. "
            "The <<drink_plain>> itself tested almost clean, and the upstairs batch <<vessel>> from `22:58` was clean.",
        tox_summary="The poison was smeared on the rim of the glass, not mixed into the drink.",
        mic="a faint squeak, like a fingertip run around a glass",
        killer="• You wiped a film of concentrated <<poison>> around the rim of <<victim>>'s <<drink>> glass with a gloved fingertip. You never touched the drink itself.",
        clue="• <<victim>>'s 22:58 batch <<vessel>> upstairs was clean, and <<victim>> was still sipping happily at 23:12. Whatever happened, happened to the glass after that.",
        gm="the Killer smeared concentrated poison around the glass rim at 23:14.",
        reveal="entered at `23:14` and wiped concentrated *<<poison>>* around the rim of <<victim>>'s glass with a gloved fingertip."),
    "ice": dict(
        name="Poisoned ice", weight=2,
        tox="• *Toxin:* Concentrated *<<poison>>* had settled at the bottom of <<victim>>'s glass, strongest in the meltwater. "
            "The upstairs batch <<vessel>> from `22:58` was clean, and the freezer's ice tray tested clean.",
        tox_summary="The poison was strongest in the meltwater at the bottom of the glass.",
        mic="the plink of a single ice cube dropping into a glass",
        killer="• You dropped a single ice cube, frozen around concentrated <<poison>>, into <<victim>>'s <<drink>>. It released the poison as it melted.",
        clue="• At 22:40 you noticed one ice cube in the freezer door that was cloudy and darker than the rest. By midnight it was gone.",
        gm="the Killer dropped an ice cube frozen around the poison into the glass at 23:14.",
        reveal="entered at `23:14` and dropped an ice cube frozen around concentrated *<<poison>>* into <<victim>>'s glass; it released the poison as it melted."),
}


def method_of(s):
    """Saved games from before this change have no murder_method: the case flag decides."""
    m = s["variants"].get("murder_method")
    return m or ("glass_switch" if s["case"].get("vessel_switch") else "dosed_glass")


# ---------------------------------------------------------------- 3. release plans
# (day, hour) per evidence key. Door 1 always opens Day 2 and the unsent draft always lands on Day 4.
# The twist is moved later if it would arrive before the item it is about.
RELEASE_PLANS = {
    "classic": dict(name="Classic", door1=(2, "09:30"), door2=(2, "14:00"), tox=(2, "19:30"),
                    coaster=(3, "09:30"), glove=(3, "09:31"), envelope=(3, "09:32"), pins=(3, "13:00"),
                    herring=(3, "16:00"), twist=(3, "20:00"), wifi=(4, "09:30"), draft=(4, "14:00")),
    "physical_first": dict(name="Physical first", door1=(2, "09:30"), coaster=(2, "14:00"), glove=(2, "14:01"), envelope=(2, "14:02"),
                    herring=(2, "19:30"), door2=(3, "09:30"), tox=(3, "14:00"), pins=(3, "16:00"),
                    twist=(3, "20:00"), wifi=(4, "09:30"), draft=(4, "14:00")),
    "digital_first": dict(name="Digital first", door1=(2, "09:30"), door2=(2, "14:00"), wifi=(2, "19:30"),
                    tox=(3, "09:30"), pins=(3, "14:00"), herring=(3, "16:00"), twist=(3, "20:00"),
                    coaster=(4, "09:30"), glove=(4, "09:31"), envelope=(4, "09:32"), draft=(4, "14:00")),
    "slow_burn": dict(name="Slow burn", door1=(2, "09:30"), tox=(2, "14:00"), herring=(2, "19:30"),
                    door2=(3, "09:30"), pins=(3, "14:00"), wifi=(3, "16:00"), twist=(3, "20:00"),
                    coaster=(4, "09:30"), glove=(4, "09:31"), envelope=(4, "09:32"), draft=(4, "14:00")),
}
TWIST_SUBJECT = {"wifi_minutes": "wifi", "coaster_time": "coaster", "glove_age": "glove"}


def apply_release_plan(items, plan_key, twist_kind):
    plan = RELEASE_PLANS[plan_key]
    for it in items:
        it["day"], it["hour"] = plan[it["key"]]
    by = {it["key"]: it for it in items}
    tw, subj = by.get("twist"), by.get(TWIST_SUBJECT.get(twist_kind, ""))
    if tw and subj and (subj["day"], subj["hour"]) > (tw["day"], tw["hour"]):
        tw["day"], tw["hour"] = subj["day"], "20:00"
    items.sort(key=lambda it: (it["day"], it["hour"]))
    for k, it in enumerate(items, 1):
        it["no"] = k
    return items


# ---------------------------------------------------------------- 4. red herrings
# One innocent player (never the Killer or the Archivist) carries a suspicious-looking footprint.
# {id} is their smart-lock ID. Times are canonical and shift with the night clock.
HERRINGS = {
    "search": dict(
        title="Browser history",
        text="*EVIDENCE — BROWSER HISTORY*\n\nThe house smart TV was mirroring a phone at `21:52`. On screen, briefly: a search about *<<poison>>*. The phone belongs to *{id}*.",
        summary="{id}'s phone searched for the poison's name at 21:52.",
        alibi="• At 21:52 you looked up <<poison>> on your phone, mirrored to the TV by accident, to settle a dinner argument about which plants here are poisonous. You read one article and forgot about it.",
        why="searched the poison's name to settle a dinner argument"),
    "washed_glass": dict(
        title="The kitchen sink",
        text="*EVIDENCE — KITCHEN SINK*\n\n*{id}* was seen rinsing out a <<drink_plain>> glass at `23:24`, in the confusion after the cameras came back.",
        summary="{id} rinsed out a glass at 23:24.",
        alibi="• At 23:24 you rinsed your own <<drink_plain>> glass after knocking it over. You would rather nobody knew how tipsy you were.",
        why="was washing their own spilled glass"),
    "argument": dict(
        title="Raised voices",
        text="*EVIDENCE — OVERHEARD*\n\nAt `22:20`, raised voices in the <<coat_room>>: *{id}* and <<victim>> arguing about money. One line carried: _\"You can't just keep it.\"_",
        summary="{id} argued with <<victim>> about money at 22:20.",
        alibi="• At 22:20 you argued with <<victim>> in the <<coat_room>>: you wanted your share of the <<pot_label>> back early and <<victim>> refused. You have not mentioned it because it looks bad.",
        why="was arguing about getting their share of the <<pot_label>> back early"),
    "torch": dict(
        title="Stairwell sighting",
        text="*EVIDENCE — STAIRWELL SIGHTING*\n\nA phone torch was seen at the top of the stairs to <<lower>> at `23:15`, during the blackout. *{id}* was the only one not in the lounge when the lights steadied.",
        summary="{id} was at the top of the stairs with a torch at 23:15.",
        alibi="• At 23:15 you went looking for the fuse box with your phone torch when the <<camera>> went down. You never went past Door 1 and gave up at 23:17.",
        why="was hunting for the fuse box and never went below"),
}



def herring_item(s):
    rh = s.get("red_herring")
    if not rh:
        return None

    h = HERRINGS[rh["kind"]]
    who = str(s["ids"][rh["role"]])

    out = {
        k: h[k].replace("{id}", who)
        for k in ("title", "text", "summary", "why")
    }
    out["truth"] = f"{who} {h['why']}. Innocent."
    return out



CLUE_HOLDERS = ("keyholder", "record_keeper", "lookout", "witness", "fraud_partner", "blackmailer", "protector",
                "rumourmonger", "double_dealer", "router")


def method_clue_holder(s):
    """Who privately holds the murder-method clue: the Keyholder (as before) or the first upstairs role in play."""
    return next((r for r in CLUE_HOLDERS if r in s["ids"]), None)


def herring_alibi(role, s):
    rh = s.get("red_herring")
    return HERRINGS[rh["kind"]]["alibi"] if rh and rh["role"] == role else None


def herring_kinds(s, role):
    """Footprints that fit where this role really was (nobody below Door 1 at 23:15 gets the stairwell torch)."""
    from evidence import below_at
    return [k for k in sorted(HERRINGS) if not (k == "torch" and role in below_at(s, "23:15"))]


# ---------------------------------------------------------------- choosing
def choose(rng, s, forced):
    """Draw the four variations for a built scenario. Draws happen after every existing draw,
    so a given seed still produces the same roles, night and secrets as before."""
    case = s["case"]
    if forced.get("murder_method"):
        method = forced["murder_method"]
    elif case.get("vessel_switch"):
        method = "glass_switch"          # the case bonus is about the switch
    else:
        keys = sorted(METHODS)
        method = rng.choices(keys, [METHODS[k]["weight"] for k in keys])[0]
    offset = forced.get("clock_offset", rng.choice(CLOCK_OFFSETS))
    plan = forced.get("release_plan") or rng.choice(sorted(RELEASE_PLANS))
    if forced.get("red_herring"):
        rh = dict(forced["red_herring"])
    else:
        from archivist import suspicion_scores   # local import: archivist imports this module's users
        sc = suspicion_scores(s)
        pool = sorted(r for r in s["ids"] if r not in ("killer", s["archivist"]["role"]))
        # Favour players the evidence does not already point at, so suspicion spreads out.
        role = rng.choices(pool, [3 if sc[r] == 0 else 1 for r in pool])[0]
        rh = {"role": role, "kind": rng.choice(herring_kinds(s, role))}
    for k, val in (("murder_method", method), ("release_plan", plan)):
        if val not in (METHODS if k == "murder_method" else RELEASE_PLANS):
            raise ValueError(f"unknown {k} {val!r}")
    if offset not in CLOCK_OFFSETS:
        raise ValueError(f"clock_offset must be one of {CLOCK_OFFSETS}")
    if (rh["role"] in ("killer", s["archivist"]["role"]) or rh["role"] not in s["ids"]
            or rh["kind"] not in herring_kinds(s, rh["role"])):
        raise ValueError(f"bad red_herring {rh}")
    return method, offset, plan, rh
