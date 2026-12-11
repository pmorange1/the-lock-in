"""Serve /player/locations/{name}.jpg from chunked .b64 parts under web/player/locations/."""
from __future__ import annotations

import base64
from pathlib import Path

from fastapi import HTTPException
from fastapi.responses import Response

ROOT = Path(__file__).resolve().parent
LOC = ROOT / "web" / "player" / "locations"
ALLOWED = {"chalet", "cotswolds", "offsite", "wedding"}


def _load_jpeg(key: str) -> bytes:
    jpg = LOC / f"{key}.jpg"
    if jpg.exists():
        return jpg.read_bytes()
    parts: list[str] = []
    i = 0
    while True:
        p = LOC / f"{key}.{i}.b64"
        if not p.exists():
            break
        parts.append(p.read_text(encoding="utf-8").strip())
        i += 1
    if not parts:
        one = LOC / f"{key}.b64"
        if one.exists():
            parts = [one.read_text(encoding="utf-8").strip()]
    if not parts:
        raise FileNotFoundError(key)
    return base64.b64decode("".join(parts))


def register_location_routes(app):
    @app.get("/player/locations/{name}.jpg")
    def location_jpg(name: str):
        key = (name or "").lower().strip()
        if key not in ALLOWED:
            raise HTTPException(404, "Unknown location")
        try:
            data = _load_jpeg(key)
        except Exception:
            raise HTTPException(404, "Location image not found")
        return Response(
            content=data,
            media_type="image/jpeg",
            headers={"Cache-Control": "public, max-age=86400"},
        )
