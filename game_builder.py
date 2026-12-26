
"""Build and store a new Lock-In game in its own isolated directory.

This builder creates games independently of the legacy shared game files
and reset_game_run().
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
from lockin.personal_objectives import (
    catalogue,
    validate_assignment,
)


MAX_GENERATION_ATTEMPTS = 10


def _write_json(folder: Path, filename: str, data):
    path = folder / filename
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return path


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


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
    archivist_account_id = str(
        archivist_account_id or ""
    ).strip()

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

    if len(enrolments) < 5:
        raise ValueError(
            "A game requires at least 5 enrolled players, "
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

    if len(set(account_ids)) != len(account_ids):
        raise ValueError("An account appears more than once in the roster.")

    if not archivist_account_id:
        raise ValueError("The Archivist must have an account ID.")

    if archivist_account_id in account_ids:
        raise ValueError(
            "The Archivist's account cannot also be assigned "
            "to an investigator."
        )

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

    # Build in a temporary sibling directory. Nothing is published
    # until a complete attempt passes validation.
    staging = Path(
        tempfile.mkdtemp(
            prefix=f".{game_id}.building-",
            dir=str(games_root),
        )
    )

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

    attempt_failures = []
    successful_seed = None
    successful_attempt = None

    try:
        for attempt in range(1, MAX_GENERATION_ATTEMPTS + 1):
            attempt_dir = staging / f"attempt-{attempt}"
            attempt_dir.mkdir()

            seed = secrets.randbits(64)

            try:
                rng = random.Random(seed)

                scenario = build_scenario(
                    players=players,
                    archivist_name=archivist_name,
                    rng=rng,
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
                            if item["player_name"].strip()
                            == player["name"]
                        )
                        ambition_options = []

                        for ambition_id, ambition in catalogue().items():
                            for variation_id, variation in ambition["variations"].items():
                                try:
                                    separation_rule = validate_assignment(
                                        role,
                                        ambition_id,
                                        variation_id,
                                    )
                                except ValueError:
                                    continue

                                ambition_options.append({
                                    "ambition_id": ambition_id,
                                    "variation_id": variation_id,
                                    "ambition_name": ambition["name"],
                                    "title": variation["title"],
                                    "wording": variation["wording"],
                                    "criteria": variation["criteria"],
                                    "separation_rule": separation_rule,
                                })

                        if not ambition_options:
                            raise ValueError(
                                f"No valid personal ambition exists for role: {role}"
                            )

                        personal_objective = rng.choice(ambition_options)

                        assignments.append({
                            "account_id": str(enrolment["account_id"]),
                            "player_name": player["name"],
                            "role_key": role,
                            "is_archivist": False,
                            "personal_objective": personal_objective,
                        })

         
                # The Archivist is assigned separately from investigators.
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

                scenario_path = _write_json(
                    attempt_dir,
                    "scenario.json",
                    scenario,
                )

                packets_path = _write_json(
                    attempt_dir,
                    "game_packets.json",
                    packets,
                )

                _write_json(
                    attempt_dir,
                    "day5_solution_key.json",
                    solution_key,
                )

                assignments_path = _write_json(
                    attempt_dir,
                    "player_assignments.json",
                    assignments,
                )

                master_file = render_archivist_file(_read_json(scenario_path))

                master_file_path = attempt_dir / "archivist_master_file.txt"
                master_file_path.write_text(
                    master_file,
                    encoding="utf-8",
                )

                intel_path = attempt_dir / "private_intel_drops.json"

                build_blind_intel_drops(
                    scenario_path=str(scenario_path),
                    out_path=str(intel_path),
                    seed=seed,
                )

                schedule_path = attempt_dir / "master_schedule.json"

                merge_schedule(
                    start_date_str=start_date,
                    scenario_path=str(scenario_path),
                    packets_path=str(packets_path),
                    intel_path=str(intel_path),
                    out_path=str(schedule_path),
                    assignments_path=str(assignments_path),
                )

                # Validate the actual saved outputs, not just the
                # in-memory objects used to create them.
                saved_scenario = _read_json(scenario_path)
                saved_packets = _read_json(packets_path)
                saved_assignments = _read_json(assignments_path)
                saved_intel = _read_json(intel_path)
                saved_schedule = _read_json(schedule_path)
                saved_master_file = master_file_path.read_text(
                    encoding="utf-8"
                )

                validation_errors = validate_scenario(
                    scenario=saved_scenario,
                    packets=saved_packets,
                    master_file=saved_master_file,
                    intel_drops=saved_intel,
                    schedule=saved_schedule,
                    assignments=saved_assignments,
                )

                if validation_errors:
                    attempt_failures.append({
                        "attempt": attempt,
                        "seed": seed,
                        "errors": [
                            str(error) for error in validation_errors
                        ],
                    })
                    continue

                # This attempt passed every available validation check.
                successful_seed = seed
                successful_attempt = attempt

                # Move only the successful attempt's files into staging.
                for path in attempt_dir.iterdir():
                    path.replace(staging / path.name)

                break

            except Exception as exc:
                attempt_failures.append({
                    "attempt": attempt,
                    "seed": seed,
                    "errors": [
                        f"Generation or validation raised "
                        f"{type(exc).__name__}: {exc}"
                    ],
                })

            finally:
                if attempt_dir.exists():
                    shutil.rmtree(attempt_dir, ignore_errors=True)

        if successful_seed is None:
            report = []

            for failure in attempt_failures:
                report.append(
                    f"Attempt {failure['attempt']} "
                    f"(seed {failure['seed']}):"
                )

                for error in failure["errors"]:
                    report.append(f"  - {error}")

            details = "\n".join(report) or "No diagnostic details available."

            raise RuntimeError(
                f"Scenario generation failed after "
                f"{MAX_GENERATION_ATTEMPTS} attempts. "
                "No game was published.\n\n"
                f"{details}"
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
            "generation_seed": successful_seed,
            "generation_attempts": successful_attempt,
            "validation_passed": True,
        })

        # Refuse publication if anything has appeared in the destination
        # while generation was running.
        if any(target.iterdir()):
            raise ValueError(
                "The destination game directory changed during generation. "
                "The generated game has not been published."
            )

        # Publish only after all generated files have passed validation.
        target.rmdir()
        staging.replace(target)

        return {
            "ok": True,
            "game_id": game_id,
            "title": title,
            "player_count": len(enrolments),
            "total_count": len(enrolments) + 1,
            "status": "prepared",
            "generation_attempts": successful_attempt,
            "validation_passed": True,
        }

    except Exception:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
        raise
