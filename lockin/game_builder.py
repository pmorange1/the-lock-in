
"""Authoritative v2 game generation and publication."""

from __future__ import annotations

import json
import random
import secrets
import shutil
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

from zoneinfo import ZoneInfo

from paths import DATA, ensure_data_dir
from game_store import game_dir
from lockin.allocation import allocate_roles
from lockin.mystery_generation import (
    generate_mystery,
    validate_mystery,
)
from lockin.scenarios import FOUNDATIONS
from lockin.archivist_stakes import create_for_agenda


MAX_GENERATION_ATTEMPTS = 10
LONDON = ZoneInfo("Europe/London")

ARCHIVIST_AGENDAS = {
    "loyal": "Guide the guests towards the correct solution.",
    # Role & Ability Specification 20.2.
    "corrupt": (
        "Use legitimate institutional authority for personal advantage, "
        "without fabricating facts or creating unauthorised obligations."
    ),
    "chaotic": "Keep the guests divided and prevent a settled conclusion.",
    "self_interested": "Protect the Archivist's own private interest.",
    "vengeful": "Drive the guests towards identifying the Killer and motive.",
}


def _write_json(folder: Path, filename: str, value):
    path = folder / filename
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return path


def _agenda_setup_lines(setup):
    lines = []
    stake = setup.get("stake")
    if stake:
        lines += [
            "",
            "YOUR STAKE",
            stake["summary"],
            "At the final vote each guest may guess what you were protecting.",
            "It counts as disclosed if most guests who answer guess correctly",
            "(two at least).",
        ]
    grievance = setup.get("grievance")
    if grievance:
        lines += [
            "",
            "YOUR GRIEVANCE",
            grievance["summary"],
            "A formal hearing for this guest, whatever its result,",
            "completes your redress.",
        ]
    if setup.get("procedural_issues"):
        lines += [
            "",
            "PROCEDURE",
            "A procedural problem is written into this case. When it happens it",
            "appears under Issues on your screen. Restoring the affected guest's",
            "access, then posting a correction notice, upholds the procedure.",
        ]
    return lines


def _render_archivist_file(mystery, assignments, agenda, agenda_setup=None):
    truth = mystery["truth"]
    foundation = mystery["foundation"]

    lines = [
        "THE LOCK-IN — ARCHIVIST MASTER FILE",
        "",
        "CONFIDENTIAL. NOT FOR GUEST DISTRIBUTION.",
        "",
        f"Foundation: {foundation['name']}",
        f"Setting: {foundation['setting']}",
        f"Mystery: {foundation['title']}",
        "",
        "YOUR HIDDEN AGENDA",
        agenda["key"].replace("_", " ").upper(),
        agenda["objective"],
        *_agenda_setup_lines(agenda_setup or {}),
        "",
        "SEALED TRUTH",
        f"Victim: {truth['victim']}",
        f"Killer guest ID: {truth['killer_id']}",
        f"True motive: {truth['motive']}",
        f"Incident: {truth['incident']}",
        "",
        "GUEST ROSTER",
    ]

    for item in assignments:
        if item.get("is_archivist"):
            continue

        lines.append(
            f"- {item['player_name']} | {item['role_key']} "
            f"| {item['guest_id']}"
        )

    lines.extend([
        "",
        "ESTABLISHED FACTS",
    ])

    for key, fact in truth.get("established_facts", {}).items():
        lines.append(f"- {key}: {fact.get('fact', '')}")

    lines.extend([
        "",
        "EVIDENCE CATALOGUE",
    ])

    for item in mystery.get("evidence", []):
        lines.append(
            f"- {item['title']}: {item['content']} "
            f"[{item['truth_status']}]"
        )

    lines.extend([
        "",
        "RULE",
        "The Archivist may manage releases and use authorised actions,",
        "but must not falsify evidence, alter established truth,",
        "rewrite events or manipulate scoring.",
    ])

    return "\n".join(lines) + "\n"


def _build_schedule(start_date):
    """Create the five-day House timetable in Europe/London time."""

    schedule = []

    for day_number in range(1, 6):
        game_date = start_date + timedelta(days=day_number - 1)

        schedule.append({
            "id": f"house_day_{day_number}_open",
            "day": day_number,
            "send_at": f"{game_date.isoformat()} 09:00",
            "timezone": "Europe/London",
            "target_type": "group",
            "event_type": "house_open",
            "title": f"Day {day_number} — House Opens",
            "message": (
                f"The House is open. Today's theme is "
                f"{_day_theme(day_number)}."
            ),
        })

        schedule.append({
            "id": f"archivist_window_{day_number}",
            "day": day_number,
            "send_at": f"{game_date.isoformat()} 12:00",
            "timezone": "Europe/London",
            "target_type": "group",
            "event_type": "archivist_window",
            "title": "The Archivist's Window",
            "message": (
                "The main Archivist activity window is now open."
            ),
        })

        schedule.append({
            "id": f"house_day_{day_number}_close",
            "day": day_number,
            "send_at": f"{game_date.isoformat()} 21:00",
            "timezone": "Europe/London",
            "target_type": "group",
            "event_type": "house_close",
            "title": f"Day {day_number} — House Closes",
            "message": (
                "Official House events are closed for today. "
                "Private conversations remain available."
            ),
        })

    return schedule


def _day_theme(day):
    themes = {
        1: "Gathering and Public Face",
        2: "Behind Closed Doors",
        3: "Fractures and Secrets",
        4: "Reckoning",
        5: "Truth",
    }
    return themes[day]


def build_game(
    game_id: str,
    title: str,
    case_id: str,
    start_date: str,
    enrolments: list,
    archivist_name: str,
    archivist_account_id: str | None = None,
):
    """Generate and atomically publish one complete v2 game.

    case_id is now required to be a v2 foundation key.
    No legacy case-pack conversion is performed.
    """

    title = str(title or "").strip()
    foundation_key = str(case_id or "").strip()
    start_date = str(start_date or "").strip()
    archivist_name = str(archivist_name or "").strip()
    archivist_account_id = str(archivist_account_id or "").strip()

    if not title:
        raise ValueError("Game title is required.")

    if foundation_key not in FOUNDATIONS:
        raise ValueError(
            "Choose one of the five current v2 game foundations."
        )

    try:
        parsed_start_date = date.fromisoformat(start_date)
    except ValueError:
        raise ValueError("Start date must use YYYY-MM-DD format.")

    if not archivist_name or not archivist_account_id:
        raise ValueError("The Archivist's name and account are required.")

    if not isinstance(enrolments, list) or len(enrolments) < 5:
        raise ValueError("A game requires at least five enrolled guests.")

    names = [
        str(item.get("player_name") or "").strip()
        for item in enrolments
    ]
    account_ids = [
        str(item.get("account_id") or "").strip()
        for item in enrolments
    ]

    if any(not value for value in names + account_ids):
        raise ValueError("Every guest needs a name and account.")

    if len({name.casefold() for name in names}) != len(names):
        raise ValueError("Guest names must be unique.")

    if len(set(account_ids)) != len(account_ids):
        raise ValueError("An account cannot enrol twice.")

    if archivist_name.casefold() in {
        name.casefold() for name in names
    }:
        raise ValueError("The Archivist cannot also be a guest.")

    if archivist_account_id in account_ids:
        raise ValueError(
            "The Archivist's account cannot also be a guest account."
        )

    target = game_dir(game_id)

    if any(target.iterdir()):
        raise ValueError(
            "This game already contains files and cannot be generated again."
        )

    ensure_data_dir()
    games_root = DATA / "games"
    games_root.mkdir(parents=True, exist_ok=True)

    staging = Path(tempfile.mkdtemp(
        prefix=f".{game_id}.building-",
        dir=str(games_root),
    ))

    failures = []
    successful_attempt = None
    successful_seed = None

    try:
        for attempt in range(1, MAX_GENERATION_ATTEMPTS + 1):
            attempt_dir = staging / f"attempt-{attempt}"
            attempt_dir.mkdir()
            seed = secrets.randbits(64)

            try:
                rng = random.Random(seed)

                # Opaque IDs keep account identifiers out of mystery text.
                guest_ids = [
                    f"guest_{index + 1:03d}_{secrets.token_hex(4)}"
                    for index in range(len(enrolments))
                ]

                allocation = allocate_roles(guest_ids, rng)

                mystery = generate_mystery(
                    guest_ids=guest_ids,
                    allocation=allocation,
                    rng=rng,
                    foundation_key=foundation_key,
                )

                errors = validate_mystery(mystery)
                if errors:
                    raise ValueError("; ".join(errors))

                profiles = mystery["role_profiles"]
                knowledge = mystery["role_knowledge"]

                assignments = []
                packets = []

                for guest_id, enrolment in zip(guest_ids, enrolments):
                    profile = profiles[guest_id]
                    role_key = allocation[guest_id]

                    assignment = {
                        "account_id": str(enrolment["account_id"]),
                        "guest_id": guest_id,
                        "player_name": str(
                            enrolment["player_name"]
                        ).strip(),
                        "role_key": role_key,
                        "is_archivist": False,
                        "personal_objective": profile[
                            "personal_objective"
                        ],
                        "ability_opportunity": profile[
                            "ability_opportunity"
                        ],
                    }
                    assignments.append(assignment)

                    packets.append({
                        **assignment,
                        "is_killer": role_key == "killer",
                        "knowledge": knowledge[guest_id],
                    })

                agenda_key = rng.choice(
                    list(ARCHIVIST_AGENDAS)
                )
                agenda = {
                    "key": agenda_key,
                    "objective": ARCHIVIST_AGENDAS[agenda_key],
                }
                # Self-interested needs a stake and Vengeful a grievance,
                # both fixed here, before the game begins (spec 20.4/20.5).
                agenda_setup = create_for_agenda(
                    agenda_key,
                    foundation_key,
                    guest_ids,
                    mystery["truth"]["killer_id"],
                    {
                        item["guest_id"]: item["account_id"]
                        for item in assignments
                    },
                    rng,
                    evidence=mystery.get("evidence"),
                )

                assignments.append({
                    "account_id": archivist_account_id,
                    "player_name": archivist_name,
                    "role_key": "archivist",
                    "is_archivist": True,
                })

                solution_key = {
                    "killer_guest_id": mystery["truth"]["killer_id"],
                    "motive": mystery["truth"]["motive"],
                    "victim": mystery["truth"]["victim"],
                    "foundation_key": foundation_key,
                    "guest_roles": allocation,
                }

                schedule = _build_schedule(parsed_start_date)

                _write_json(attempt_dir, "mystery.json", mystery)
                _write_json(
                    attempt_dir,
                    "player_assignments.json",
                    assignments,
                )
                _write_json(
                    attempt_dir,
                    "game_packets.json",
                    packets,
                )
                _write_json(
                    attempt_dir,
                    "day5_solution_key.json",
                    solution_key,
                )
                _write_json(
                    attempt_dir,
                    "archivist_private.json",
                    {
                        "account_id": archivist_account_id,
                        "player_name": archivist_name,
                        "agenda": agenda,
                        **agenda_setup,
                    },
                )
                _write_json(
                    attempt_dir,
                    "master_schedule.json",
                    schedule,
                )
                _write_json(
                    attempt_dir,
                    "private_intel_drops.json",
                    [],
                )

                master_file = _render_archivist_file(
                    mystery,
                    assignments,
                    agenda,
                    agenda_setup,
                )
                (attempt_dir / "archivist_master_file.txt").write_text(
                    master_file,
                    encoding="utf-8",
                )

                # Re-read the generated mystery before publication.
                saved_mystery = json.loads(
                    (attempt_dir / "mystery.json").read_text(
                        encoding="utf-8"
                    )
                )
                saved_errors = validate_mystery(saved_mystery)

                if saved_errors:
                    raise ValueError(
                        "Saved mystery failed validation: "
                        + "; ".join(saved_errors)
                    )

                if len(assignments) != len(enrolments) + 1:
                    raise ValueError("The assignment roster is incomplete.")

                if len({
                    item["account_id"] for item in assignments
                }) != len(assignments):
                    raise ValueError("Account assignments are not unique.")

                successful_attempt = attempt
                successful_seed = seed

                for path in attempt_dir.iterdir():
                    path.replace(staging / path.name)

                break

            except Exception as exc:
                failures.append(
                    f"Attempt {attempt}: {type(exc).__name__}: {exc}"
                )

            finally:
                if attempt_dir.exists():
                    shutil.rmtree(attempt_dir, ignore_errors=True)

        if successful_attempt is None:
            raise RuntimeError(
                "V2 game generation failed. Nothing was published.\n"
                + "\n".join(failures)
            )

        _write_json(staging, "game_manifest.json", {
            "game_id": game_id,
            "title": title,
            "foundation_key": foundation_key,
            "start_date": start_date,
            "timezone": "Europe/London",
            "status": "prepared",
            "engine_version": 2,
            "created_at": datetime.now(LONDON).isoformat(),
            "player_count": len(enrolments),
            "total_count": len(enrolments) + 1,
            "archivist_name": archivist_name,
            "generation_seed": successful_seed,
            "generation_attempts": successful_attempt,
            "validation_passed": True,
        })

        if any(target.iterdir()):
            raise ValueError(
                "The destination changed during generation. "
                "The game was not published."
            )

        target.rmdir()
        staging.replace(target)

        return {
            "ok": True,
            "game_id": game_id,
            "title": title,
            "foundation_key": foundation_key,
            "player_count": len(enrolments),
            "total_count": len(enrolments) + 1,
            "status": "prepared",
            "engine_version": 2,
            "generation_attempts": successful_attempt,
            "validation_passed": True,
        }

    except Exception:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
        raise
