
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
