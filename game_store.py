
"""Isolated, persistent storage for each individual Lock-In game."""

from __future__ import annotations

import json
import re
from pathlib import Path

from paths import DATA, ensure_data_dir


_GAME_ID_PATTERN = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
    re.IGNORECASE,
)


def game_dir(game_id: str) -> Path:
    """Return the isolated directory for a valid game UUID."""
    value = str(game_id or "").strip()

    if not _GAME_ID_PATTERN.fullmatch(value):
        raise ValueError("Invalid game ID.")

    ensure_data_dir()

    path = DATA / "games" / value
    path.mkdir(parents=True, exist_ok=True)

    return path


def game_file(game_id: str, filename: str) -> Path:
    """Return a file path inside one game's directory."""
    name = str(filename or "").strip()

    if (
        not name
        or name in (".", "..")
        or "/" in name
        or "\\" in name
    ):
        raise ValueError("Invalid game filename.")

    return game_dir(game_id) / name


def read_game_json(
    game_id: str,
    filename: str,
    default=None,
):
    """Read JSON belonging to one game."""
    path = game_file(game_id, filename)

    if not path.is_file():
        return default

    return json.loads(path.read_text(encoding="utf-8"))

def load_account_game_scenario(game_id: str, account_id: str):
    """Load a game's private scenario for an enrolled investigator only."""

    account_id = str(account_id or "").strip()

    if not account_id:
        raise ValueError("A valid player account is required.")

    manifest = read_game_json(game_id, "game_manifest.json")

    if not isinstance(manifest, dict) or manifest.get("game_id") != str(game_id):
        raise ValueError("The game manifest is invalid.")

    assignments = read_game_json(game_id, "player_assignments.json")

    if not isinstance(assignments, list):
        raise ValueError("The game assignments are unavailable.")

    matching = [
        assignment for assignment in assignments
        if isinstance(assignment, dict)
        and str(assignment.get("account_id") or "").strip() == account_id
        and not assignment.get("is_archivist")
    ]

    if len(matching) != 1:
        raise ValueError("This account has no investigator assignment in this game.")

    scenario = read_game_json(game_id, "scenario.json")

    if not isinstance(scenario, dict):
        raise ValueError("The game scenario is unavailable.")

    return scenario


def write_game_json(
    game_id: str,
    filename: str,
    data,
) -> Path:
    """Safely write JSON belonging to one game."""
    path = game_file(game_id, filename)
    temporary = path.with_name(path.name + ".tmp")

    temporary.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    temporary.replace(path)

    return path



def verify_prepared_game(game_id: str):
    """Verify a complete v2 game before it can be started."""

    required_files = (
        "mystery.json",
        "game_packets.json",
        "day5_solution_key.json",
        "player_assignments.json",
        "archivist_private.json",
        "archivist_master_file.txt",
        "private_intel_drops.json",
        "master_schedule.json",
        "game_manifest.json",
    )

    folder = game_dir(game_id)

    for filename in required_files:
        path = folder / filename
        if not path.is_file() or path.stat().st_size == 0:
            raise ValueError(
                f"V2 game generation is incomplete: {filename} is missing."
            )

    manifest = read_game_json(game_id, "game_manifest.json")
    mystery = read_game_json(game_id, "mystery.json")
    packets = read_game_json(game_id, "game_packets.json")
    assignments = read_game_json(game_id, "player_assignments.json")
    solution = read_game_json(game_id, "day5_solution_key.json")
    archivist_private = read_game_json(game_id, "archivist_private.json")
    intel = read_game_json(game_id, "private_intel_drops.json")
    schedule = read_game_json(game_id, "master_schedule.json")

    if not isinstance(manifest, dict):
        raise ValueError("The game manifest is invalid.")

    if manifest.get("game_id") != str(game_id):
        raise ValueError("The game manifest ID does not match.")

    if manifest.get("status") != "prepared":
        raise ValueError("The game has not been prepared.")

    if manifest.get("engine_version") != 2:
        raise ValueError("This is not a v2 game.")

    from lockin.mystery_generation import validate_mystery

    errors = validate_mystery(mystery)
    if errors:
        raise ValueError(
            "The generated mystery is invalid: " + "; ".join(errors)
        )

    if not isinstance(assignments, list) or not assignments:
        raise ValueError("The player assignments are invalid.")

    if not isinstance(packets, list) or not packets:
        raise ValueError("The guest packets are invalid.")

    if not isinstance(solution, dict):
        raise ValueError("The solution key is invalid.")

    if not isinstance(archivist_private, dict):
        raise ValueError("The Archivist's private record is invalid.")

    if not isinstance(intel, list):
        raise ValueError("The private intel file is invalid.")

    if not isinstance(schedule, list) or not schedule:
        raise ValueError("The House schedule is invalid.")

    expected_count = manifest.get("total_count")
    guest_count = manifest.get("player_count")

    if (
        type(expected_count) is not int
        or type(guest_count) is not int
        or guest_count < 5
        or expected_count != guest_count + 1
    ):
        raise ValueError("The manifest player counts are invalid.")

    if len(assignments) != expected_count:
        raise ValueError("The assignment count does not match the manifest.")

    if len(packets) != guest_count:
        raise ValueError("The guest packet count does not match the manifest.")

    guest_roles = mystery["guest_roles"]
    profiles = mystery["role_profiles"]
    knowledge = mystery["role_knowledge"]

    guest_assignments = [
        item for item in assignments
        if isinstance(item, dict) and item.get("is_archivist") is False
    ]
    archivist_assignments = [
        item for item in assignments
        if isinstance(item, dict) and item.get("is_archivist") is True
    ]

    if len(guest_assignments) != guest_count:
        raise ValueError("The guest assignment roster is incomplete.")

    if len(archivist_assignments) != 1:
        raise ValueError("There must be exactly one Archivist assignment.")

    if set(guest_roles) != set(profiles) or set(guest_roles) != set(knowledge):
        raise ValueError("Mystery guest records do not agree.")

    assignment_accounts = set()
    assignment_guest_ids = set()

    for item in guest_assignments:
        account_id = str(item.get("account_id") or "").strip()
        guest_id = item.get("guest_id")
        role_key = item.get("role_key")
        player_name = str(item.get("player_name") or "").strip()

        if not account_id or account_id in assignment_accounts:
            raise ValueError("Guest account assignments are invalid.")

        if not guest_id or guest_id in assignment_guest_ids:
            raise ValueError("Guest IDs are invalid or duplicated.")

        if not player_name:
            raise ValueError("A guest name is missing.")

        if guest_roles.get(guest_id) != role_key:
            raise ValueError("A guest role does not match the mystery.")

        profile = profiles.get(guest_id)
        if not isinstance(profile, dict):
            raise ValueError("A guest role profile is missing.")

        if profile.get("role_key") != role_key:
            raise ValueError("A guest profile has the wrong role.")

        if item.get("personal_objective") != profile.get("personal_objective"):
            raise ValueError("A guest objective does not match its profile.")

        if item.get("ability_opportunity") != profile.get("ability_opportunity"):
            raise ValueError("A guest ability does not match its profile.")

        assignment_accounts.add(account_id)
        assignment_guest_ids.add(guest_id)

    if assignment_guest_ids != set(guest_roles):
        raise ValueError("The assigned guests do not match the mystery.")

    archivist = archivist_assignments[0]
    if (
        not str(archivist.get("account_id") or "").strip()
        or archivist.get("role_key") != "archivist"
        or archivist.get("account_id") in assignment_accounts
    ):
        raise ValueError("The Archivist assignment is invalid.")

    if archivist_private.get("account_id") != archivist.get("account_id"):
        raise ValueError("The private Archivist account does not match.")

    if archivist_private.get("player_name") != archivist.get("player_name"):
        raise ValueError("The private Archivist name does not match.")

    agenda = archivist_private.get("agenda")
    if (
        not isinstance(agenda, dict)
        or not agenda.get("key")
        or not agenda.get("objective")
    ):
        raise ValueError("The Archivist agenda is missing.")

    packet_ids = set()

    for packet in packets:
        if not isinstance(packet, dict):
            raise ValueError("A guest packet is invalid.")

        guest_id = packet.get("guest_id")

        if guest_id in packet_ids or guest_id not in guest_roles:
            raise ValueError("A guest packet has an invalid guest ID.")

        assignment = next(
            item for item in guest_assignments
            if item.get("guest_id") == guest_id
        )

        if (
            packet.get("account_id") != assignment.get("account_id")
            or packet.get("player_name") != assignment.get("player_name")
            or packet.get("role_key") != assignment.get("role_key")
            or packet.get("knowledge") != knowledge.get(guest_id)
        ):
            raise ValueError("A guest packet does not match its assignment.")

        packet_ids.add(guest_id)

    if packet_ids != set(guest_roles):
        raise ValueError("The guest packet roster is incomplete.")

    truth = mystery["truth"]

    expected_solution = {
        "killer_guest_id": truth["killer_id"],
        "motive": truth["motive"],
        "victim": truth["victim"],
        "foundation_key": mystery["foundation"]["key"],
        "guest_roles": guest_roles,
    }

    if solution != expected_solution:
        raise ValueError("The sealed solution does not match the mystery.")

    from account_store import list_upcoming_game_enrolments

    live_enrolments = list_upcoming_game_enrolments(game_id)

    expected_roster = {
        (
            str(item.get("account_id") or "").strip(),
            str(item.get("player_name") or "").strip(),
        )
        for item in live_enrolments
    }

    generated_roster = {
        (
            str(item.get("account_id") or "").strip(),
            str(item.get("player_name") or "").strip(),
        )
        for item in guest_assignments
    }

    if (
        len(live_enrolments) != guest_count
        or expected_roster != generated_roster
    ):
        raise ValueError(
            "The generated guest assignments do not match live enrolments."
        )

    if manifest.get("foundation_key") != mystery["foundation"]["key"]:
        raise ValueError("The manifest foundation does not match the mystery.")

    master_file = game_file(
        game_id,
        "archivist_master_file.txt",
    ).read_text(encoding="utf-8")

    if not master_file.strip():
        raise ValueError("The Archivist master file is empty.")

    return {
        "ok": True,
        "game_id": str(game_id),
        "title": manifest.get("title"),
        "player_count": guest_count,
        "total_count": expected_count,
        "status": "prepared",
        "engine_version": 2,
    }



def inspect_game_generation(game_id: str):
    """Classify a game's files without modifying or deleting them."""

    folder = game_dir(game_id)

    try:
        verification = verify_prepared_game(game_id)
        return {
            "state": "prepared",
            "verification": verification,
        }
    except Exception as error:
        if not any(folder.iterdir()):
            return {
                "state": "empty",
                "reason": str(error),
            }

        return {
            "state": "incomplete",
            "reason": str(error),
        }


def load_archivist_game_record(game_id: str):
    """Load the GM/Archivist view of one prepared game."""

    verification = verify_prepared_game(game_id)

    manifest = read_game_json(game_id, "game_manifest.json")
    assignments = read_game_json(
        game_id,
        "player_assignments.json",
        [],
    )
    schedule = read_game_json(
        game_id,
        "master_schedule.json",
        [],
    )

    master_path = game_file(
        game_id,
        "archivist_master_file.txt",
    )

    master_file = master_path.read_text(encoding="utf-8")

    packets = read_game_json(
        game_id,
        "game_packets.json",
        [],
    )

    packet_lookup = {
        (
            item.get("role_key"),
            item.get("player_name"),
        ): item
        for item in packets
        if isinstance(item, dict)
    }

    roster = [
        {
            "player_name": item.get("player_name"),
            "role_key": item.get("role_key"),
            "is_archivist": bool(item.get("is_archivist")),
            "dossier": (
                packet_lookup.get(
                    (
                        item.get("role_key"),
                        item.get("player_name"),
                    ),
                    {},
                ).get("dossier", "")
            ),
        }
        for item in assignments
        if isinstance(item, dict)
    ]

    return {
        "ok": True,
        "verification": verification,
        "game": manifest,
        "roster": roster,
        "schedule": schedule,
        "master_file": master_file,
    }



def load_account_player_record(game_id: str, account_id: str):
    """Load only the character record belonging to one account.

    This function deliberately does not return the complete scenario,
    solution key, other players' assignments, or the Archivist's file.
    """

    account_id = str(account_id or "").strip()

    if not account_id:
        raise ValueError("Account ID is required.")

    manifest = read_game_json(game_id, "game_manifest.json")

    if not isinstance(manifest, dict):
        raise ValueError("Game files are not ready.")

    if manifest.get("status") != "prepared":
        raise ValueError("Game files are not ready.")

    assignments = read_game_json(
        game_id,
        "player_assignments.json",
        [],
    )

    if not isinstance(assignments, list):
        raise ValueError("Game assignments are invalid.")

    matches = [
        item
        for item in assignments
        if isinstance(item, dict)
        and item.get("account_id") == account_id
    ]

    if len(matches) != 1:
        raise ValueError("This account has no character in this game.")

    assignment = matches[0]

    if assignment.get("is_archivist"):
        raise ValueError(
            "Archivist access is managed separately."
        )

    role_key = assignment.get("role_key")
    player_name = assignment.get("player_name")

    if not role_key or not player_name:
        raise ValueError("The character assignment is incomplete.")

    packets = read_game_json(game_id, "game_packets.json", [])

    if not isinstance(packets, list):
        raise ValueError("Game character files are invalid.")

    packet_matches = [
        packet
        for packet in packets
        if isinstance(packet, dict)
        and packet.get("role_key") == role_key
        and packet.get("player_name") == player_name
        and not packet.get("is_archivist")
    ]

    if len(packet_matches) != 1:
        raise ValueError("The assigned character file could not be found.")

    packet = packet_matches[0]

    if not packet.get("dossier"):
        raise ValueError("The character dossier is not ready.")

    return {
        "game_id": str(game_id),
        "game": {
            "title": manifest.get("title"),
            "case_id": manifest.get("case_id"),
            "start_date": manifest.get("start_date"),
            "status": manifest.get("status"),
        },
        "player": {
            "account_id": account_id,
            "player_name": player_name,
            "role_key": role_key,
            "smart_lock_id": packet.get("smart_lock_id"),
            "is_killer": bool(packet.get("is_killer")),
            "dossier": packet["dossier"],
            "personal_objective": assignment.get(
                "personal_objective"
            ),
            "ability_opportunity": assignment.get(
                "ability_opportunity"
            ),
        },
    }
