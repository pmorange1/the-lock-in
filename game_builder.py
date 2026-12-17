
"""Build and store a new Lock-In game in its own isolated directory.

This builder deliberately does not use the legacy shared game files,
player_access.json, or reset_game_run().
"""

from __future__ import annotations


import json
import random
import secrets
import shutil
import tempfile
from datetime import datetime
from pathlib import Path

from paths import DATA, ensure_data_dir
from game_store import game_dir
from scenario import build_scenario
from dossiers import render_dossier, role_parts
from archivist import render_archivist_file
from skin import sk
from generate_blind_intel import build_blind_intel_drops
from build_master_schedule import merge_schedule
from scenario_validation import validate_scenario


def _write_json(folder: Path, filename: str, data):
    path = folder / filename
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return path


def build_game(
    game_id: str,
    title: str,
    case_id: str,
    start_date: str,
    enrolments: list,
    archivist_name: str,
    archivist_account_id: str | None = None,
):
    """Build one complete game from its enrolled accounts."""

    title = str(title or "").strip()
    case_id = str(case_id or "").strip()
    start_date = str(start_date or "").strip()
    archivist_name = str(archivist_name or "").strip()

    if not title:
        raise ValueError("Game title is required.")

    if not case_id:
        raise ValueError("Case ID is required.")

    try:
        datetime.strptime(start_date, "%Y-%m-%d")
    except ValueError:
        raise ValueError("Start date must use YYYY-MM-DD format.")

    if not archivist_name:
        raise ValueError("The Archivist's name is required.")

    if not isinstance(enrolments, list):
        raise ValueError("A valid enrolment list is required.")

    if not 4 <= len(enrolments) <= 7:
        raise ValueError(
            "A game requires 4 to 7 enrolled players, "
            "plus the Archivist."
        )

    names = [
        str(item.get("player_name") or "").strip()
        for item in enrolments
    ]

    if any(not name for name in names):
        raise ValueError("Every enrolled player must have a name.")

    normalised_names = [name.casefold() for name in names]

    if len(set(normalised_names)) != len(normalised_names):
        raise ValueError("Player names must be unique within a game.")

    if archivist_name.casefold() in normalised_names:
        raise ValueError(
            "The Archivist cannot also be enrolled as an investigator."
        )

    account_ids = [
        str(item.get("account_id") or "").strip()
        for item in enrolments
    ]

    if any(not account_id for account_id in account_ids):
        raise ValueError("Every enrolment must have an account ID.")

        
    if not str(archivist_account_id or "").strip():
        raise ValueError("The Archivist must have an account ID.")

    if len(set(account_ids)) != len(account_ids):
        raise ValueError("An account appears more than once in the roster.")

    # Validate the game ID and establish its permanent destination.
    target = game_dir(game_id)

    if any(target.iterdir()):
        raise ValueError(
            "This game already contains files. "
            "A game must never be generated twice."
        )

    ensure_data_dir()
    games_root = DATA / "games"
    games_root.mkdir(parents=True, exist_ok=True)

    # Build in a temporary sibling directory. The final game folder
    # is only populated after every generation step succeeds.
    staging = Path(
        tempfile.mkdtemp(
            prefix=f".{game_id}.building-",
            dir=str(games_root),
        )
    )

    seed = secrets.randbits(64)

    try:
        players = [
            {
                "name": item["player_name"].strip(),
                "phone": "",
            }
            for item in enrolments
        ]

        players.append({
            "name": archivist_name,
            "phone": "",
        })

        scenario = build_scenario(
            players=players,
            archivist_name=archivist_name,
            rng=random.Random(seed),
            case_id=case_id,
        )

        archivist_role = scenario["archivist"]["role"]

        packets = []
        assignments = []

        for role in scenario["ids"]:
            player = scenario["players"][role]
            is_archivist = role == archivist_role

            secret_lines = role_parts(role, scenario)[1]

            packets.append({
                "player_name": player["name"],
                "phone": player.get("phone", ""),
                "smart_lock_id": scenario["ids"][role],
                "role_key": role,
                "is_killer": role == "killer",
                "is_archivist": is_archivist,
                "secret_summary": sk(
                    secret_lines[0][2:],
                    scenario,
                ),
                "dossier": (
                    None
                    if is_archivist
                    else render_dossier(role, scenario)
                ),
            })

            if not is_archivist:
                enrolment = next(
                    item
                    for item in enrolments
                    if item["player_name"].strip() == player["name"]
                )

                assignments.append({
                    "account_id": str(enrolment["account_id"]),
                    "player_name": player["name"],
                    "role_key": role,
                    "is_archivist": False,
                })

        # The Archivist is managed separately from investigator accounts.
        assignments.append({
            "account_id": archivist_account_id,
            "player_name": archivist_name,
            "role_key": archivist_role,
            "is_archivist": True,
        })

        solution_key = {
            "killer_id": scenario["ids"]["killer"],
            "killer_name": scenario["players"]["killer"]["name"],
            "archivist_variant": scenario["archivist"]["variant"],
            "variants": scenario["variants"],
            "players": [
                {
                    key: packet[key]
                    for key in (
                        "player_name",
                        "smart_lock_id",
                        "role_key",
                        "is_killer",
                        "secret_summary",
                    )
                }
                for packet in packets
            ],
        }

        _write_json(staging, "scenario.json", scenario)
        _write_json(staging, "game_packets.json", packets)
        _write_json(staging, "day5_solution_key.json", solution_key)
        _write_json(staging, "player_assignments.json", assignments)

        (staging / "archivist_master_file.txt").write_text(
            render_archivist_file(scenario),
            encoding="utf-8",
        )

        scenario_path = staging / "scenario.json"
        intel_path = staging / "private_intel_drops.json"

        build_blind_intel_drops(
            scenario_path=str(scenario_path),
            out_path=str(intel_path),
            seed=seed,
        )

        
        merge_schedule(
            start_date_str=start_date,
            scenario_path=str(scenario_path),
            packets_path=str(staging / "game_packets.json"),
            intel_path=str(intel_path),
            out_path=str(staging / "master_schedule.json"),
            assignments_path=str(staging / "player_assignments.json"),
        )


        _write_json(staging, "game_manifest.json", {
            "game_id": game_id,
            "title": title,
            "case_id": case_id,
            "start_date": start_date,
            "status": "prepared",
            "created_at": datetime.now().astimezone().isoformat(),
            "player_count": len(enrolments),
            "total_count": len(enrolments) + 1,
            "archivist_name": archivist_name,
            "generation_seed": seed,
        })

        # Publish only after all files have been generated successfully.
        target.rmdir()
        staging.replace(target)

        return {
            "ok": True,
            "game_id": game_id,
            "title": title,
            "player_count": len(enrolments),
            "total_count": len(enrolments) + 1,
            "status": "prepared",
        }

    except Exception:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
        raise
