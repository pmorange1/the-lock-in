"""Register /player/locations/{name}.jpg routes from embedded modules."""
from __future__ import annotations
from fastapi.responses import Response

def register_location_routes(app):
    images = {}
    for mod_name in ("loc_img_chalet", "loc_img_cotswolds", "loc_img_offsite", "loc_img_wedding"):
        try:
            mod = __import__(mod_name)
            images[mod.NAME] = mod.DATA
        except Exception:
            pass

    @app.get("/player/locations/{name}.jpg")
    def location_jpg(name: str):
        key = (name or "").lower().strip()
        data = images.get(key)
        if not data:
            return Response(status_code=404)
        return Response(content=data, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=86400"})
