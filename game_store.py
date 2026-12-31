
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
    """Confirm that a complete, correctly identified game was generated."""

    required_files = (
        "scenario.json",
        "game_packets.json",
        "day5_solution_key.json",
        "player_assignments.json",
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
                f"Game generation is incomplete: {filename} is missing."
            )

    manifest = read_game_json(game_id, "game_manifest.json")

    if not isinstance(manifest, dict):
        raise ValueError("The game manifest is invalid.")

    if manifest.get("game_id") != str(game_id):
        raise ValueError("The game manifest ID does not match.")

    if manifest.get("status") != "prepared":
        raise ValueError("The game has not been prepared successfully.")

    scenario = read_game_json(game_id, "scenario.json")
    packets = read_game_json(game_id, "game_packets.json")
    assignments = read_game_json(game_id, "player_assignments.json")
    solution = read_game_json(game_id, "day5_solution_key.json")
    intel = read_game_json(game_id, "private_intel_drops.json")
    schedule = read_game_json(game_id, "master_schedule.json")

    if not isinstance(scenario, dict):
        raise ValueError("The generated scenario is invalid.")

    # Verify the saved Archivist file still matches this scenario.
    from archivist import render_archivist_file

    master_path = game_file(
        game_id,
        "archivist_master_file.txt",
    )
    saved_master_file = master_path.read_text(encoding="utf-8")
    expected_master_file = render_archivist_file(scenario)

    if saved_master_file != expected_master_file:
        raise ValueError(
            "The Archivist master file does not match the generated scenario."
        )

    if not isinstance(packets, list) or not packets:
        raise ValueError("The generated character packets are invalid.")

    if not isinstance(assignments, list) or not assignments:
        raise ValueError("The generated player assignments are invalid.")

    if not isinstance(solution, dict):
        raise ValueError("The generated solution key is invalid.")

    if not isinstance(intel, (dict, list)):
        raise ValueError("The generated private intel is invalid.")

    if not isinstance(schedule, (dict, list)):
        raise ValueError("The generated schedule is invalid.")

    expected_count = manifest.get("total_count")

    if not isinstance(expected_count, int):
        raise ValueError("The manifest player count is invalid.")

    if len(packets) != expected_count:
        raise ValueError("The character packet count does not match.")

    if len(assignments) != expected_count:
        raise ValueError("The player assignment count does not match.")

    # Verify that the generated scenario and manifest agree.
    scenario_ids = scenario.get("ids")
    scenario_players = scenario.get("players")
    archivist = scenario.get("archivist")

    if not isinstance(scenario_ids, dict) or not isinstance(scenario_players, dict):
        raise ValueError("The scenario roster is invalid.")

    if not isinstance(archivist, dict):
        raise ValueError("The Archivist assignment is missing.")

    if scenario.get("total") != expected_count:
        raise ValueError("The scenario player count does not match.")

    if len(packets) != expected_count:
        raise ValueError("The character packet count does not match.")

    packet_roles = set()
    packet_names = set()
    archivist_packets = 0

    for packet in packets:
        if not isinstance(packet, dict):
            raise ValueError("A character packet is invalid.")

        role = packet.get("role_key")
        name = packet.get("player_name")

        if not role or not name or role in packet_roles:
            raise ValueError("Character roles or names are invalid.")

        if role not in scenario_ids or role not in scenario_players:
            raise ValueError("A character does not match the scenario.")

        if name != scenario_players[role].get("name"):
            raise ValueError("A character name does not match the scenario.")

        if packet.get("smart_lock_id") != scenario_ids[role]:
            raise ValueError("A character's Smart-Lock ID does not match.")

        packet_roles.add(role)
        packet_names.add(name)

        if packet.get("is_archivist"):
            archivist_packets += 1
            if role != archivist.get("role") or packet.get("dossier") is not None:
                raise ValueError("The Archivist packet is invalid.")
        elif not packet.get("dossier"):
            raise ValueError("An investigator dossier is missing.")

    if len(packet_names) != expected_count or archivist_packets != 1:
        raise ValueError("The character roster is incomplete.")

    assignment_roles = set()
    investigator_accounts = set()
    archivist_assignments = 0

    for assignment in assignments:
        if not isinstance(assignment, dict):
            raise ValueError("A player assignment is invalid.")

        role = assignment.get("role_key")
        name = assignment.get("player_name")

        if not role or role in assignment_roles:
            raise ValueError("Player assignments contain duplicate roles.")

        if role not in packet_roles:
            raise ValueError("A player assignment has no character packet.")

        matching = [
            packet for packet in packets
            if packet.get("role_key") == role
            and packet.get("player_name") == name
        ]

        if len(matching) != 1:
            raise ValueError("A player assignment does not match its packet.")

        assignment_roles.add(role)

        if assignment.get("is_archivist"):
            archivist_assignments += 1
            if role != archivist.get("role"):
                raise ValueError("The Archivist assignment is invalid.")
        else:
            account_id = str(assignment.get("account_id") or "").strip()

            if not account_id or account_id in investigator_accounts:
                raise ValueError("Investigator account assignments are invalid.")

            investigator_accounts.add(account_id)

    if assignment_roles != packet_roles or archivist_assignments != 1:
        raise ValueError("The assignment roster is incomplete.")

    if len(investigator_accounts) != expected_count - 1:
        raise ValueError("The investigator account count is incorrect.")

    # Verify generated investigator assignments against live enrolments.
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
        for item in assignments
        if not item.get("is_archivist")
    }

    if (
        len(live_enrolments) != expected_count - 1
        or generated_roster != expected_roster
    ):
        raise ValueError(
            "The generated player assignments do not match "
            "the game's live enrolment roster."
        )

    if solution.get("killer_id") != scenario_ids.get("killer"):
        raise ValueError("The solution key does not match the scenario.")

    if solution.get("killer_name") != scenario_players.get("killer", {}).get("name"):
        raise ValueError("The Killer's name does not match the solution key.")

    expected_solution = {
        "killer_id": scenario_ids["killer"],
        "killer_name": scenario_players["killer"]["name"],
        "archivist_variant": archivist["variant"],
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

    if solution != expected_solution:
        raise ValueError(
            "The Day 5 solution key does not exactly match the generated game."
        )

    return {
        "ok": True,
        "game_id": str(game_id),
        "title": manifest.get("title"),
        "player_count": manifest.get("player_count"),
        "total_count": expected_count,
        "status": "prepared",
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
