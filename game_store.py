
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
        },
    }
