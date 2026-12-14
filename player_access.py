"""Player logins for the player-facing app (case code + name + PIN)."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import time
from pathlib import Path

from paths import data_file, ROOT
ACCESS_PATH = data_file("player_access.json")
SECRET_PATH = data_file(".player_token_secret")


def _secret() -> bytes:
    """Stable signing secret.

    Prefer env (survives Railway restarts). File is only a local dev fallback.
    Without a stable secret, magic links die on every deploy.
    """
    for key in ("PLAYER_TOKEN_SECRET", "SECRET_KEY", "JWT_SECRET"):
        env = os.environ.get(key, "").strip()
        if env:
            return env.encode("utf-8")
    if SECRET_PATH.exists():
        val = SECRET_PATH.read_text(encoding="utf-8").strip()
        if val:
            return val.encode("utf-8")
    val = secrets.token_hex(32)
    try:
        SECRET_PATH.write_text(val, encoding="utf-8")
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


def load_access() -> dict | None:
    if not ACCESS_PATH.exists():
        return None
    try:
        return json.loads(ACCESS_PATH.read_text(encoding="utf-8"))
    except Exception:
        return None


def save_access(data: dict) -> None:
    ACCESS_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")


def build_player_access(scenario: dict) -> dict:
    players = []
    arch = (scenario.get("archivist") or {}).get("role")
    case = scenario.get("case") or {}
    case_name = case.get("name") or "The Lock-In"
    code = _case_code()
    for role_key, p in (scenario.get("players") or {}).items():
        pin = f"{secrets.randbelow(10000):04d}"
        salt = secrets.token_hex(8)
        players.append({
            "name": p["name"],
            "role_key": role_key,
            "is_archivist": role_key == arch,
            "pin": pin,
            "pin_salt": salt,
            "pin_hash": _hash_pin(pin, salt),
            "phone": p.get("phone") or "",
        })
    data = {
        "case_code": code,
        "case_name": case_name,
        "players": players,
        "created_at": int(time.time()),
        "invites": {},
    }
    save_access(data)
    return data


def verify_join(case_code: str, name: str, pin: str) -> dict:
    data = load_access()
    if not data:
        raise ValueError("No active case — ask the GM to start one")
    if (case_code or "").strip().upper() != (data.get("case_code") or "").upper():
        raise ValueError("Wrong case code")
    name = (name or "").strip()
    pin = (pin or "").strip()
    match = next((p for p in data["players"] if p["name"].lower() == name.lower()), None)
    if not match:
        raise ValueError("Name not on the roster — use the exact spelling")
    if _hash_pin(pin, match["pin_salt"]) != match["pin_hash"] and pin != match.get("pin"):
        raise ValueError("Wrong PIN")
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


def issue_magic(name: str, role_key: str, case_code: str, ttl_s: int = 60 * 60 * 24 * 21) -> str:
    return issue_token(name, role_key, case_code, ttl_s=ttl_s)


def _short_id() -> str:
    alphabet = "abcdefghijkmnopqrstuvwxyz23456789"
    return "".join(secrets.choice(alphabet) for _ in range(8))


def redeem_invite(invite_id: str) -> dict:
    """Exchange a short invite id for a session token."""
    data = load_access()
    if not data:
        raise ValueError("No active case — ask the GM to start one")
    invites = data.get("invites") or {}
    key = (invite_id or "").strip().lower()
    row = invites.get(key)
    if not row:
        # tolerate legacy mixed-case keys from older saves
        for k, v in invites.items():
            if str(k).strip().lower() == key:
                row = v
                break
    if not row:
        raise ValueError("Invite link is invalid or expired — ask the GM for a fresh link")
    if int(row.get("exp") or 0) < int(time.time()):
        raise ValueError("Invite link expired — ask the GM for a fresh link")
    match = next(
        (p for p in data["players"] if p["name"] == row["name"] and p["role_key"] == row["role_key"]),
        None,
    )
    if not match:
        raise ValueError("Player no longer in this case")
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


def invite_links(base_url: str = "") -> dict | None:
    """Build short, chat-safe magic links (/player?i=xxxxxxxx)."""
    from urllib.parse import urlencode
    data = load_access()
    if not data:
        return None
    base = (base_url or "").rstrip("/")
    invites = dict(data.get("invites") or {})
    now = int(time.time())
    invites = {k: v for k, v in invites.items() if int(v.get("exp") or 0) > now}
    players = []
    exp = now + 60 * 60 * 24 * 21
    for p in data["players"]:
        sid = next((k for k, v in invites.items() if v.get("name") == p["name"] and v.get("role_key") == p["role_key"]), None)
        if not sid:
            sid = _short_id().lower()
            while sid in invites:
                sid = _short_id().lower()
        else:
            sid = str(sid).lower()
        invites[sid] = {
            "name": p["name"],
            "role_key": p["role_key"],
            "exp": exp,
        }
        path = "/player?" + urlencode({
            "i": sid,
            "code": data["case_code"],
            "name": p["name"],
            "pin": p["pin"],
        })
        tok = issue_magic(p["name"], p["role_key"], data["case_code"])
        long_q = urlencode({
            "token": tok,
            "code": data["case_code"],
            "name": p["name"],
            "pin": p["pin"],
        })
        players.append({
            "name": p["name"],
            "pin": p["pin"],
            "is_archivist": p["is_archivist"],
            "invite_id": sid,
            "magic_path": path,
            "magic_url": f"{base}{path}" if base else path,
            "backup_path": f"/player?{long_q}",
            "backup_url": f"{base}/player?{long_q}" if base else f"/player?{long_q}",
        })
    data["invites"] = invites
    save_access(data)
    return {
        "case_code": data["case_code"],
        "case_name": data.get("case_name"),
        "players": players,
    }
