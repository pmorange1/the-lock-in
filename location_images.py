"""Register /player/locations/{name}.jpg from static files under web/player/locations/."""
from __future__ import annotations
from pathlib import Path
from fastapi import HTTPException
from fastapi.responses import FileResponse

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
ALLOWED = {"chalet", "cotswolds", "offsite", "wedding"}

def register_location_routes(app):
    @app.get("/player/locations/{name}.jpg")
    def location_jpg(name: str):
        key = (name or "").lower().strip()
        if key not in ALLOWED:
            raise HTTPException(404, "Unknown location")
        p = WEB / "player" / "locations" / f"{key}.jpg"
        if not p.exists():
            raise HTTPException(404, "Location image not found")
        return FileResponse(
            p,
            media_type="image/jpeg",
            headers={"Cache-Control": "public, max-age=86400"},
        )
