"""Editable player roster for the next game (and display helpers)."""
from __future__ import annotations

import json
from pathlib import Path

from game_config import ARCHIVIST_NAME, PLAYERS

ROSTER_PATH = Path("roster.json")


def default_roster() -> dict:
    return {
        "archivist_name": ARCHIVIST_NAME,
        "players": [{"name": p["name"], "phone": p.get("phone") or ""} for p in PLAYERS],
    }


def load_roster() -> dict:
    if not ROSTER_PATH.exists():
        data = default_roster()
        save_roster(data)
        return data
    data = json.loads(ROSTER_PATH.read_text(encoding="utf-8"))
    players = []
    for p in data.get("players") or []:
        if isinstance(p, str):
            players.append({"name": p.strip(), "phone": ""})
        else:
            name = (p.get("name") or "").strip()
            if name:
                players.append({"name": name, "phone": (p.get("phone") or "").strip()})
    arch = (data.get("archivist_name") or ARCHIVIST_NAME).strip()
    return {"archivist_name": arch, "players": players}


def save_roster(data: dict) -> dict:
    cleaned = {
        "archivist_name": (data.get("archivist_name") or ARCHIVIST_NAME).strip(),
        "players": [],
    }
    seen = set()
    for p in data.get("players") or []:
        name = (p.get("name") if isinstance(p, dict) else str(p)).strip()
        if not name:
            continue
        key = name.lower()
        if key in seen:
            continue
        seen.add(key)
        phone = ""
        if isinstance(p, dict):
            phone = (p.get("phone") or "").strip()
        cleaned["players"].append({"name": name, "phone": phone})
    ROSTER_PATH.write_text(json.dumps(cleaned, indent=2), encoding="utf-8")
    return cleaned


def get_players_for_engine() -> list[dict]:
    r = load_roster()
    return [{"name": p["name"], "phone": p.get("phone") or ""} for p in r["players"]]


def get_archivist_name() -> str:
    return load_roster()["archivist_name"]


def set_archivist(name: str) -> dict:
    r = load_roster()
    name = (name or "").strip()
    if not name:
        raise ValueError("Archivist name required")
    if not any(p["name"].lower() == name.lower() for p in r["players"]):
        raise ValueError("Archivist must be someone on the roster")
    match = next(p["name"] for p in r["players"] if p["name"].lower() == name.lower())
    r["archivist_name"] = match
    return save_roster(r)


def add_player(name: str, phone: str = "") -> dict:
    name = (name or "").strip()
    if not name:
        raise ValueError("Name required")
    if len(name) > 40:
        raise ValueError("Keep names under 40 characters")
    r = load_roster()
    if any(p["name"].lower() == name.lower() for p in r["players"]):
        raise ValueError(f"{name} is already on the roster")
    if len(r["players"]) >= 8:
        raise ValueError("Maximum 8 players (including Archivist)")
    r["players"].append({"name": name, "phone": (phone or "").strip()})
    return save_roster(r)


def remove_player(name: str) -> dict:
    name = (name or "").strip()
    r = load_roster()
    before = len(r["players"])
    r["players"] = [p for p in r["players"] if p["name"].lower() != name.lower()]
    if len(r["players"]) == before:
        raise ValueError(f"{name} not found on the roster")
    if len(r["players"]) < 5:
        raise ValueError("Need at least 5 players (including Archivist)")
    if r["archivist_name"].lower() == name.lower():
        r["archivist_name"] = r["players"][0]["name"]
    return save_roster(r)


def validate_for_start():
    r = load_roster()
    players = get_players_for_engine()
    n = len(players)
    if n < 5 or n > 8:
        raise ValueError(f"Roster must have 5–8 players (currently {n})")
    arch = r["archivist_name"]
    if not any(p["name"] == arch for p in players):
        raise ValueError(f"Archivist {arch!r} must be on the roster")
    return players, arch
