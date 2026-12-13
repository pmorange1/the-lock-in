"""Serve /player/locations/{name}.jpg (Today case-file hero) for each venue.

Looks for web/player/locations/<key>.jpg|.jpeg|.png|.webp first, then
chunked <key>.N.b64 shards. Anything missing or too small to be a real
photo falls back to the manor photograph so the hero never breaks.
Evidence and brand images are plain static files under /player/images/.
"""
from __future__ import annotations

import base64
from pathlib import Path

from fastapi import HTTPException
from fastapi.responses import Response

ROOT = Path(__file__).resolve().parent
LOC = ROOT / "web" / "player" / "locations"
HERO_FALLBACK = ROOT / "web" / "player" / "images" / "evidence" / "Manor.house.jpg"
MIN_BYTES = 15_000
TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
ALIASES = {
    "manor": "cotswolds",
    "farmhouse": "cotswolds",
    "meadowbrook": "cotswolds",
    "fernhill": "offsite",
    "thornbury": "wedding",
}


def _load(key: str) -> tuple[bytes, str] | None:
    for ext, mime in TYPES.items():
        f = LOC / f"{key}{ext}"
        if f.exists() and f.stat().st_size >= MIN_BYTES:
            return f.read_bytes(), mime
    parts, i = [], 0
    while (LOC / f"{key}.{i}.b64").exists():
        parts.append((LOC / f"{key}.{i}.b64").read_text(encoding="utf-8").strip())
        i += 1
    if not parts and (LOC / f"{key}.b64").exists():
        parts = [(LOC / f"{key}.b64").read_text(encoding="utf-8").strip()]
    if parts:
        try:
            data = base64.b64decode("".join(parts))
        except Exception:
            data = b""
        if len(data) >= MIN_BYTES:
            return data, "image/jpeg"
    return None


def register_location_routes(app):
    @app.get("/player/locations/{name}.jpg")
    def location_jpg(name: str):
        key = (name or "").lower().strip().replace(" ", "-")
        if not key.replace("-", "").isalnum():
            raise HTTPException(404, "Unknown location")
        found = _load(ALIASES.get(key, key))
        if not found and HERO_FALLBACK.exists():
            found = (HERO_FALLBACK.read_bytes(), "image/jpeg")
        if not found:
            raise HTTPException(404, "Location image not found")
        data, mime = found
        return Response(content=data, media_type=mime,
                        headers={"Cache-Control": "public, max-age=3600"})
