"""Serve /player/locations/{name}.jpg from base64 assets under web/player/locations/."""
from __future__ import annotations

import base64
from pathlib import Path

from fastapi import HTTPException
from fastapi.responses import Response

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
ALLOWED = {"chalet", "cotswolds", "offsite", "wedding"}


def register_location_routes(app):
    @app.get("/player/locations/{name}.jpg")
    def location_jpg(name: str):
        key = (name or "").lower().strip()
        if key not in ALLOWED:
            raise HTTPException(404, "Unknown location")
        # Prefer real JPEG if present, else decode .b64 asset
        jpg = WEB / "player" / "locations" / f"{key}.jpg"
        if jpg.exists():
            return Response(
                content=jpg.read_bytes(),
                media_type="image/jpeg",
                headers={"Cache-Control": "public, max-age=86400"},
            )
        b64_path = WEB / "player" / "locations" / f"{key}.b64"
        if not b64_path.exists():
            raise HTTPException(404, "Location image not found")
        try:
            raw = "".join(
                line.strip()
                for line in b64_path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            )
            data = base64.b64decode(raw)
        except Exception:
            raise HTTPException(500, "Corrupt location image")
        return Response(
            content=data,
            media_type="image/jpeg",
            headers={"Cache-Control": "public, max-age=86400"},
        )
