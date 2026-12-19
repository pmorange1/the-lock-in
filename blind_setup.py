"""Builds a fresh run. (Filename kept for compatibility; the game master is no longer blind.)"""
import json
import random
from pathlib import Path

from roster import validate_for_start
from scenario import build_scenario
from dossiers import render_dossier, role_parts
from archivist import render_archivist_file
from skin import sk
from player_access import build_player_access


def build_blind_game(seed=None, archivist_variant=None, forced=None, case_id="cotswolds", features=None):
    rng = random.Random(seed) if seed is not None else random.SystemRandom()
    players, arch_name = validate_for_start()
    if features:
        forced = {**(forced or {}), "features": features}
    s = build_scenario(players, arch_name, rng, archivist_variant, forced, case_id)
    packets = []
    for role in s["ids"]:
        p = s["players"][role]
        is_arch = role == s["archivist"]["role"]
        packets.append({
            "player_name": p["name"], "phone": p["phone"], "smart_lock_id": s["ids"][role],
            "role_key": role, "is_killer": role == "killer", "is_archivist": is_arch,
            "secret_summary": sk(role_parts(role, s)[1][0][2:], s),
            "dossier": None if is_arch else render_dossier(role, s),
        })
    Path("scenario.json").write_text(json.dumps(s, indent=2), encoding="utf-8")
    Path("game_packets.json").write_text(json.dumps(packets, indent=2), encoding="utf-8")
    Path("day5_solution_key.json").write_text(json.dumps({
        "killer_id": s["ids"]["killer"], "killer_name": s["players"]["killer"]["name"],
        "archivist_variant": s["archivist"]["variant"], "variants": s["variants"],
        "players": [{k: p[k] for k in ("player_name", "smart_lock_id", "role_key", "is_killer", "secret_summary")} for p in packets],
    }, indent=2), encoding="utf-8")
    Path("archivist_master_file.txt").write_text(render_archivist_file(s), encoding="utf-8")
    access = build_player_access(s)
    print(f"Player app case code: {access['case_code']}")
    print(f"Case: {s['case']['name']}. Game created: {s['voters']} players + Archivist ({s['archivist']['variant']}). Read archivist_master_file.txt.")
    return s


if __name__ == "__main__":
    build_blind_game()
