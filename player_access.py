"""Player logins for the player-facing app (case code + name + PIN)."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ACCESS_PATH = ROOT / "player_access.json"
SECRET_PATH = ROOT / ".player_token_secret"


def _secret() -> bytes:
    env = os.environ.get("PLAYER_TOKEN_SECRET", "").strip()
    if env:
        return env.encode("utf-8")
    if SECRET_PATH.exists():
        return SECRET_PATH.read_text(encoding="utf-8").strip().encode("utf-8")
    val = secrets.token_hex(32)
    SECRET_PATH.write_text(val, encoding="utf-8")
    try:
        SECRET_PATH.chmod(0o600)
    except OSError:
        pass
    return val.encode("utf-8")


def _hash_pin(pin: str, salt: str) -> str:
    return hashlib.sha256(f"{salt}:{pin}".encode("utf-8")).hexdigest()


def _case_code() -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "".join(secrets.choice(alphabet) for _ in range(4)) + "-" + "".join(
        secrets.choice(alphabet) for _ in range(3)
    )


def load_access():
    if not ACCESS_PATH.exists():
        return None
    return json.loads(ACCESS_PATH.read_text(encoding="utf-8"))


def save_access(data: dict) -> None:
    ACCESS_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")


def build_player_access(scenario: dict) -> dict:
    """Create case code + per-player PINs after a game is generated."""
    players = []
    for role, p in scenario.get("players", {}).items():
        pin = f"{secrets.randbelow(10000):04d}"
        salt = secrets.token_hex(8)
        players.append({
            "name": p["name"],
            "role_key": role,
            "is_archivist": role == scenario.get("archivist", {}).get("role"),
            "pin": pin,
            "pin_salt": salt,
            "pin_hash": _hash_pin(pin, salt),
        })
    data = {
        "case_code": _case_code(),
        "case_id": scenario.get("case", {}).get("id", ""),
        "case_name": scenario.get("case", {}).get("name", "The Lock-In"),
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "players": players,
    }
    save_access(data)
    return data


def verify_join(case_code: str, name: str, pin: str) -> dict:
    data = load_access()
    if not data:
        raise ValueError("No active case. Ask the GM to start a game.")
    if (case_code or "").strip().upper() != data.get("case_code", "").upper():
        raise ValueError("Case code not recognised.")
    name_l = (name or "").strip().lower()
    pin = (pin or "").strip()
    match = next((p for p in data["players"] if p["name"].lower() == name_l), None)
    if not match:
        raise ValueError("Name not found in this case. Use the exact name the GM gave you.")
    if _hash_pin(pin, match["pin_salt"]) != match["pin_hash"]:
        raise ValueError("PIN incorrect.")
    token = issue_token(match["name"], match["role_key"], data["case_code"])
    return {
        "token": token,
        "player": {
            "name": match["name"],
            "role_key": match["role_key"],
            "is_archivist": match["is_archivist"],
        },
        "case_name": data.get("case_name"),
        "case_code": data.get("case_code"),
    }


def issue_token(name: str, role_key: str, case_code: str, ttl_s: int = 60 * 60 * 24 * 14) -> str:
    exp = int(time.time()) + ttl_s
    payload = f"{case_code}|{name}|{role_key}|{exp}"
    sig = hmac.new(_secret(), payload.encode("utf-8"), hashlib.sha256).hexdigest()[:32]
    return f"{payload}|{sig}"


def parse_token(token: str) -> dict:
    if not token:
        raise ValueError("Missing token")
    parts = token.split("|")
    if len(parts) != 5:
        raise ValueError("Invalid token")
    case_code, name, role_key, exp_s, sig = parts
    payload = f"{case_code}|{name}|{role_key}|{exp_s}"
    expect = hmac.new(_secret(), payload.encode("utf-8"), hashlib.sha256).hexdigest()[:32]
    if not hmac.compare_digest(expect, sig):
        raise ValueError("Invalid token")
    if int(exp_s) < int(time.time()):
        raise ValueError("Session expired — join again")
    data = load_access()
    if not data or data.get("case_code", "").upper() != case_code.upper():
        raise ValueError("This login is for a previous case")
    match = next((p for p in data["players"] if p["name"] == name and p["role_key"] == role_key), None)
    if not match:
        raise ValueError("Player no longer in case")
    return {
        "name": name,
        "role_key": role_key,
        "is_archivist": match["is_archivist"],
        "case_code": data["case_code"],
        "case_name": data.get("case_name"),
    }


def gm_invite_list():
    data = load_access()
    if not data:
        return None
    return {
        "case_code": data["case_code"],
        "case_name": data.get("case_name"),
        "players": [
            {"name": p["name"], "pin": p["pin"], "is_archivist": p["is_archivist"]}
            for p in data["players"]
        ],
    }


def issue_magic(name: str, role_key: str, case_code: str, ttl_s: int = 60 * 60 * 24 * 21) -> str:
    """Longer-lived join token for invite links."""
    return issue_token(name, role_key, case_code, ttl_s=ttl_s)


def invite_links(base_url: str = "") -> dict | None:
    """Build per-player magic join paths for the GM.

    Links include a signed token (auto-login) plus case code, name and PIN
    so the join form can pre-fill if needed.
    """
    from urllib.parse import urlencode
    data = load_access()
    if not data:
        return None
    base = (base_url or "").rstrip("/")
    players = []
    for p in data["players"]:
        tok = issue_magic(p["name"], p["role_key"], data["case_code"])
        q = urlencode({
            "token": tok,
            "code": data["case_code"],
            "name": p["name"],
            "pin": p["pin"],
        })
        path = f"/player?{q}"
        players.append({
            "name": p["name"],
            "pin": p["pin"],
            "is_archivist": p["is_archivist"],
            "magic_path": path,
            "magic_url": f"{base}{path}" if base else path,
        })
    return {
        "case_code": data["case_code"],
        "case_name": data.get("case_name"),
        "players": players,
    }
