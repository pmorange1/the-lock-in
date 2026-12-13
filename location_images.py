
"""Serve /player/locations/{name}.jpg for the Today case-file hero."""

from pathlib import Path

from fastapi import HTTPException
from fastapi.responses import Response

ROOT = Path(__file__).resolve().parent
LOC = ROOT / "web" / "player" / "locations"
HERO_FALLBACK = (
    ROOT / "web" / "player" / "images" / "evidence" / "Manor.house.jpg"
)
MIN_BYTES = 15_000

TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".PNG": "image/png",
    ".webp": "image/webp",
}

# The player app removes spaces and punctuation from venue names.
# These keys therefore match the names it sends to this route.
ALIASES = {
    # Cotswolds
    "manor": "cotswolds",
    "farmhouse": "cotswolds",
    "meadowbrook": "cotswolds",
    "meadowbrookfarmhouse": "cotswolds",

    # Fernhill
    "fernhill": "offsite",

    # Wedding
    "thornbury": "wedding",
    "thornburymanor": "wedding",

    # Chalet Étoile
    "chalettoile": "chalet",
}


def _load(key: str):
    """Load an existing image file. No base64 or shard reconstruction."""
    for ext, mime in TYPES.items():
        image_path = LOC / f"{key}{ext}"

        if image_path.is_file() and image_path.stat().st_size >= MIN_BYTES:
            return image_path.read_bytes(), mime

    return None


def register_location_routes(app):
    @app.get("/player/locations/{name}.jpg")
    def location_jpg(name: str):
        key = (name or "").lower().strip()

        if not key.replace("-", "").isalnum():
            raise HTTPException(404, "Unknown location")

        key = key.replace("-", "")
        image_key = ALIASES.get(key, key)

        found = _load(image_key)

        if not found and HERO_FALLBACK.is_file():
            found = (HERO_FALLBACK.read_bytes(), "image/jpeg")

        if not found:
            raise HTTPException(404, "Location image not found")

        data, mime = found

        return Response(
            content=data,
            media_type=mime,
            headers={"Cache-Control": "public, max-age=3600"},
        )
