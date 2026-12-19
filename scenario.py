"""Builds one run of The Lock-In: role draw, plan, timeline facts and public evidence."""
import random

from draw import TABLE, draw_roles
from evidence import build_door1, build_evidence
from motives import MOTIVES
from roles import ELIGIBLE_ARCHIVIST
from skin import load_case, sk  # noqa: F401  (sk re-exported for callers)
import variations

ARCHIVIST_VARIANTS = ["loyal", "corrupt", "chaotic", "self_interested", "vengeful"]
FALLBACK_BONUS = {"key": "door2_method", "requires": [],
                  "text": "+1 if the group correctly explains how the Killer got through Door 2."}
# Opt-in extras chosen when a case is started. Off by default, so existing and new games behave as before.
FEATURES = ("challenges", "clue_pool")
VARIATION_KEYS = {"murder_method", "clock_offset", "release_plan", "red_herring"}
KNOWS = ["skimmer", "kitty_thief", "blackmailer", "fraud_partner", "keyholder", "router", "lock_specialist"]


def _plan(rng, pr, forced):
    has = pr.__contains__
    lock_ok, pin_ok, skim, kitty = has("lock_specialist"), has("keyholder"), has("skimmer"), has("kitty_thief")
    cue_role = "lock_specialist" if lock_ok else ("skimmer" if skim else None)
    exit_comp = "kitty_thief" if kitty else ("skimmer" if skim and cue_role != "skimmer" else None)
    hand_ok = cue_role is not None and exit_comp is not None
    for _ in range(500):
        method = forced.get("door2_method") or ("pin" if not lock_ok else "lock" if not pin_ok else rng.choices(["pin", "lock"], [3, 2])[0])
        opener2 = None
        if lock_ok:
            opts = ["killer"] + (["skimmer"] if skim else []) + (["kitty_thief"] if kitty else [])
            w = [2] + ([3] if skim else []) + ([2] if kitty else [])
            opener2 = forced.get("opener2") or rng.choices(opts, w)[0]
        wo = ["killer"] + [r for r in ("lock_specialist", "router", "kitty_thief", "skimmer") if has(r)]
        wifi = forced.get("wifi_owner") or rng.choices(wo, [4] + [2] * (len(wo) - 1))[0]
        co = ["killer"] + [r for r in ("lock_specialist", "kitty_thief", "skimmer") if has(r)]
        coaster = forced.get("coaster_owner") or rng.choices(co, [4] + [2] * (len(co) - 1))[0]
        if not hand_ok:
            coaster = "killer"   # nobody to follow through the door, so the Killer must wedge it
        glove = None
        if kitty:
            g = ["kitty_thief", "killer"] + (["router"] if has("router") else [])
            glove = forced.get("glove_by") or rng.choices(g, [4, 3] + [2] * (len(g) - 2))[0]
        d = [("none", 3)] + ([("keyholder", 2)] if pin_ok and method == "pin" else []) \
            + ([("lock_specialist", 2)] if lock_ok and skim and opener2 != "killer" else [])
        decoy = forced.get("decoy") or rng.choices([x for x, _ in d], [y for _, y in d])[0]
        if sum([wifi == "killer", coaster == "killer", glove == "killer"]) <= 2 or forced:
            break
    entry_method = "coaster" if coaster == "killer" else "hand_catch"
    scout = opener2 == "killer"
    exit_mode = "tailgate_kitty" if kitty else "wedge" if entry_method == "coaster" else "tailgate_skimmer"
    entry_time = "23:07" if scout else "23:12" if cue_role in (None, "lock_specialist") else "23:13"
    return {"door2_method": method, "opener2": opener2, "wifi_owner": wifi, "coaster_owner": coaster, "glove_by": glove,
            "decoy": decoy, "entry_method": entry_method, "entry_time": entry_time, "exit_mode": exit_mode,
            "cue_role": "lock_specialist" if scout else cue_role, "self_wedge": cue_role is None and not scout,
            "skimmer_out": "23:20" if exit_mode == "tailgate_skimmer" else "23:13"}


def build_scenario(players, archivist_name, rng=None, archivist_variant=None, forced=None, case_id="cotswolds"):
    rng = rng or random.SystemRandom()
    forced = dict(forced or {})
    features = {k: bool(v) for k, v in (forced.pop("features", None) or {}).items() if k in FEATURES}
    total = len(players)
    archivist = next((p for p in players if p["name"] == archivist_name), None)
    humans = [p for p in players if p["name"] != archivist_name]
    if archivist is None or total not in TABLE:
        raise ValueError("PLAYERS must include the Archivist and have 5 to 8 players in total.")
    case = load_case(case_id)
    case = {**case, "id": case_id}
    bonus = dict(case["bonus"])
    if forced.get("roles"):
        roles = list(forced["roles"])
    else:
        try:
            roles = draw_roles(total, rng, bonus.get("requires", []))
        except ValueError:
            bonus = dict(FALLBACK_BONUS, fallback=True)
            roles = draw_roles(total, rng)
    ar = forced.get("archivist_role") or rng.choice(sorted(r for r in roles if r in ELIGIBLE_ARCHIVIST))
    nums = [f"ID #{i}" for i in range(1, total + 1)]
    rng.shuffle(nums)
    order = sorted(roles, key=lambda _: rng.random())
    ids = {r: n for r, n in zip(order, nums)}
    ids = {r: ids[r] for r in roles}
    seats = [r for r in roles if r != ar]
    shuffled = humans[:]
    rng.shuffle(shuffled)
    pbr = {r: shuffled[k] for k, r in enumerate(seats)}
    pbr[ar] = archivist
    players_by_role = {r: {"name": pbr[r]["name"], "phone": pbr[r].get("phone", "")} for r in roles}
    pr = set(roles)
    plan_forced = {k: val for k, val in forced.items() if k not in VARIATION_KEYS}
    v = _plan(rng, pr, plan_forced)
    # Fresh 3-digit PINs every run, so regular groups cannot memorise them.
    host_pin, inner_pin = forced.get("pins") or rng.sample(range(100, 1000), 2)
    case = {**case, "tokens": {**case["tokens"], "pin_host_code": str(host_pin), "pin_inner_code": str(inner_pin)}}
    name = lambda r: players_by_role[r]["name"]
    nonk = [r for r in roles if r not in ("killer", ar)]
    extras = {}
    for r in ("blackmailer", "protector", "double_dealer"):
        if r in pr:
            extras[r] = {"target": name(rng.choice([x for x in nonk if x != r]))}
    pick = lambda me: rng.choice([x for x in nonk if x != me])
    if "witness" in pr:
        extras["witness"] = {"shortlist": sorted([name("killer"), name(pick("witness"))], key=lambda _: rng.random())}
    if "fraud_partner" in pr:
        extras["fraud_partner"] = {"shortlist": sorted([name("killer"), name(pick("fraud_partner"))], key=lambda _: rng.random())}
    if "misinformed" in pr:
        pool = [x for x in nonk if x != "misinformed"]
        extras["misinformed"] = {"shortlist": [name(x) for x in rng.sample(pool, 2)]}
    if "record_keeper" in pr:
        extras["record_keeper"] = {"pairs": [(ids[r], name(r)) for r in rng.sample([r for r in roles if r != "record_keeper"], 2)]}
    extras["killer"] = {"knows": rng.choice([r for r in KNOWS if r in pr] or [r for r in roles if r != "killer"])}
    twists = ["wifi_minutes", "coaster_time"] + (["glove_age"] if "kitty_thief" in pr else [])
    log, passes = build_door1(ids, v, pr)
    variant = archivist_variant or rng.choice(ARCHIVIST_VARIANTS)
    if variant not in ARCHIVIST_VARIANTS:
        raise ValueError(f"variant must be one of {ARCHIVIST_VARIANTS}")
    mk = forced.get("motive") or rng.choice(sorted(MOTIVES))
    s = {"ids": ids, "players": players_by_role, "variants": v, "extras": extras, "case": case, "bonus": bonus,
         "motive": dict(MOTIVES[mk], key=mk), "archivist": {"name": archivist_name, "variant": variant, "role": ar},
         "door1_log": log, "door_passes": passes, "voters": total - 1, "majority": (total - 1) // 2 + 1,
         "twist": rng.choice(twists), "total": total}
    method, offset, plan, rh = variations.choose(rng, s, forced)
    v["murder_method"] = method
    s["case"] = {**s["case"], "clock_offset": offset}
    s["release_plan"] = plan
    s["red_herring"] = rh
    s["features"] = features
    s["evidence"] = build_evidence(s)
    return s
