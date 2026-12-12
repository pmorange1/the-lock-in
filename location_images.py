"""Serve /player/locations/{name}.jpg from chunked .b64 parts under web/player/locations/."""
from __future__ import annotations

import base64
from pathlib import Path

from fastapi import HTTPException
from fastapi.responses import Response

ROOT = Path(__file__).resolve().parent
LOC = ROOT / "web" / "player" / "locations"
EVIDENCE = ROOT / "web" / "player" / "images" / "evidence"
# Real image keys that have .b64 shards
ALLOWED = {"chalet", "cotswolds", "offsite", "wedding"}
# Aliases so hero/venue keys resolve to an existing photo
ALIASES = {
    "manor": "cotswolds",
    "fernhill": "cotswolds",
    "farmhouse": "cotswolds",
    "meadowbrook": "cotswolds",
}
# Prefer a real high-res photo when the tiny b64 shards are unusable
HERO_FALLBACK = EVIDENCE / "Manor.house.jpg"
MIN_BYTES = 40_000


def _load_jpeg(key: str) -> bytes:
    jpg = LOC / f"{key}.jpg"
    if jpg.exists() and jpg.stat().st_size >= MIN_BYTES:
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
    data = b""
    if parts:
        try:
            data = base64.b64decode("".join(parts))
        except Exception:
            data = b""
    if len(data) >= MIN_BYTES:
        return data
    # Fall back to full manor photograph for any venue hero
    if HERO_FALLBACK.exists():
        return HERO_FALLBACK.read_bytes()
    if data:
        return data
    raise FileNotFoundError(key)


def register_location_routes(app):
    @app.get("/player/locations/{name}.jpg")
    def location_jpg(name: str):
        key = (name or "").lower().strip()
        key = ALIASES.get(key, key)
        if key not in ALLOWED:
            # Still try hero fallback for unknown venue keys
            if HERO_FALLBACK.exists():
                return Response(
                    content=HERO_FALLBACK.read_bytes(),
                    media_type="image/jpeg",
                    headers={"Cache-Control": "public, max-age=86400"},
                )
            raise HTTPException(404, "Unknown location")
        try:
            data = _load_jpeg(key)
        except Exception:
            if HERO_FALLBACK.exists():
                data = HERO_FALLBACK.read_bytes()
            else:
                raise HTTPException(404, "Location image not found")
        return Response(
            content=data,
            media_type="image/jpeg",
            headers={"Cache-Control": "public, max-age=86400"},
        )
