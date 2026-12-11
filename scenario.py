"""Builds one run of The Lock-In: role draw, plan, timeline facts and public evidence."""
from __future__ import annotations

import random
from copy import deepcopy

from evidence import build_door1, build_evidence
from motives import MOTIVES, pick_motive
from roles import ROLES, ROLE_ORDER
from skin import load_case, sk  # noqa: F401  (sk re-exported for callers)
from variations import pick_variants

ARCHIVIST_VARIANTS = ("honest", "compromised", "corrupt")


def _name(players, role):
    return players[role]["name"]


def build_scenario(players, archivist_name, rng=None, archivist_variant=None, forced=None, case_id="cotswolds"):
    rng = rng or random.Random()
    forced = forced or {}
    roles = list(ROLE_ORDER)
    order = list(roles)
    rng.shuffle(order)
    case = load_case(case_id)
    case = {**case, "id": case_id}
    bonus = dict(case["bonus"])
    nums = list(range(1, len(roles) + 1))
    rng.shuffle(nums)
    ids = {r: n for r, n in zip(order, nums)}
    ids = {r: ids[r] for r in roles}
    players_by_role = {r: dict(players[r]) for r in roles}
    for r in roles:
        players_by_role[r]["id_no"] = ids[r]
    v = pick_variants(rng, forced)
    host_pin = rng.randint(1000, 9999)
    inner_pin = rng.randint(1000, 9999)
    while inner_pin == host_pin:
        inner_pin = rng.randint(1000, 9999)
    case = {**case, "tokens": {**case["tokens"], "pin_host_code": str(host_pin), "pin_inner_code": str(inner_pin)}}
    motive = pick_motive(rng, forced.get("motive"))
    if archivist_variant is None:
        archivist_variant = rng.choice(ARCHIVIST_VARIANTS)
    extras = {}
    def name(r):
        return players_by_role[r]["name"]
    if "record_keeper" in roles:
        extras["record_keeper"] = {"pairs": [(ids[r], name(r)) for r in rng.sample([r for r in roles if r != "record_keeper"], 2)]}
    log, passes = build_door1(ids, v, players_by_role)
    s = {
        "ids": ids,
        "players": players_by_role,
        "variants": v,
        "extras": extras,
        "case": case,
        "bonus": bonus,
        "motive": motive,
        "archivist": {"name": archivist_name, "variant": archivist_variant, "role": None},
        "door1": {"log": log, "passes": passes},
        "total": len(roles),
    }
    s["case"] = {**s["case"], "clock_offset": rng.randint(-4, 4)}
    s["evidence"] = build_evidence(s)
    return s
