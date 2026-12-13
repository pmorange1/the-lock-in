"""Serve location heroes and evidence photos from .jpg or .b64 under web/player/."""
from __future__ import annotations

import base64
from pathlib import Path

from fastapi import HTTPException
from fastapi.responses import Response

ROOT = Path(__file__).resolve().parent
LOC = ROOT / "web" / "player" / "locations"
EVIDENCE = ROOT / "web" / "player" / "images" / "evidence"

ALLOWED_LOCATIONS = {"chalet", "cotswolds", "offsite", "wedding", "manor"}
ALIASES = {
    "manor": "cotswolds",
    "fernhill": "offsite",
    "farmhouse": "cotswolds",
    "meadowbrook": "cotswolds",
    "thornbury": "wedding",
}
MIN_BYTES = 20_000


def _load_from_dir(folder: Path, key: str) -> bytes:
    """Load JPEG bytes from folder/key.jpg or folder/key.b64 / key.N.b64 shards."""
    jpg = folder / f"{key}.jpg"
    if jpg.exists() and jpg.stat().st_size >= MIN_BYTES:
        return jpg.read_bytes()
    parts: list[str] = []
    i = 0
    while True:
        p = folder / f"{key}.{i}.b64"
        if not p.exists():
            break
        parts.append(p.read_text(encoding="utf-8").strip())
        i += 1
    if not parts:
        one = folder / f"{key}.b64"
        if one.exists():
            parts = [one.read_text(encoding="utf-8").strip()]
    if not parts:
        raise FileNotFoundError(key)
    data = base64.b64decode("".join(parts))
    if not data:
        raise FileNotFoundError(key)
    return data


def register_location_routes(app):
    @app.get("/player/locations/{name}.jpg")
    def location_jpg(name: str):
        key = (name or "").lower().strip().replace(" ", "-")
        key = ALIASES.get(key, key)
        try:
            data = _load_from_dir(LOC, key)
        except Exception:
            data = None
            for fallback in (ALIASES.get(key), "cotswolds", "chalet"):
                if not fallback:
                    continue
                try:
                    data = _load_from_dir(LOC, fallback)
                    break
                except Exception:
                    pass
            if not data:
                raise HTTPException(404, "Location image not found")
        return Response(
            content=data,
            media_type="image/jpeg",
            headers={"Cache-Control": "public, max-age=86400"},
        )

    @app.get("/player/images/evidence/{name}")
    def evidence_image(name: str):
        raw = (name or "").strip()
        key = raw[:-4] if raw.lower().endswith(".jpg") else raw
        key = key.replace(" ", "-")
        for candidate in (key, key.lower(), key.replace("_", "-")):
            try:
                data = _load_from_dir(EVIDENCE, candidate)
                return Response(
                    content=data,
                    media_type="image/jpeg",
                    headers={"Cache-Control": "public, max-age=86400"},
                )
            except Exception:
                continue
        if "secret" in key.lower() or "private" in key.lower():
            try:
                data = _load_from_dir(EVIDENCE, "top-secret")
                return Response(
                    content=data,
                    media_type="image/jpeg",
                    headers={"Cache-Control": "public, max-age=86400"},
                )
            except Exception:
                pass
        raise HTTPException(404, f"Evidence image not found: {name}")
