"""Durable game data directory.

Set DATA_DIR on Railway to a mounted volume path (e.g. /data) so roster,
releases, ability log, and the live case survive redeploys.
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
_raw = (os.environ.get("DATA_DIR") or "").strip()
DATA = Path(_raw).resolve() if _raw else ROOT


def ensure_data_dir() -> Path:
    DATA.mkdir(parents=True, exist_ok=True)
    return DATA


def data_file(name: str) -> Path:
    """Path to a mutable game artifact (scenario, logs, access, …)."""
    ensure_data_dir()
    return DATA / name
