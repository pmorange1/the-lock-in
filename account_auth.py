"""Shared signing secret for account authentication."""

import os
import secrets

from paths import data_file

SECRET_PATH = data_file(".player_token_secret")


def _secret() -> bytes:
    """Stable signing secret."""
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
