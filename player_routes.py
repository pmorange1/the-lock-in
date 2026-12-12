"""Player-facing routes (login, dossier, public board, moments, office hours, abilities)."""
from __future__ import annotations

from typing import Optional
from fastapi import Header, HTTPException, Request
from fastapi.responses import JSONResponse
import json
from pathlib import Path

# Minimal stub so deploy boots while full routes are restored.
# Full implementation is loaded when available.

def register_player_routes(app, load_json, require_scenario):
    @app.get("/api/me")
    def me(authorization: Optional[str] = Header(None)):
        if not authorization or not authorization.lower().startswith("bearer "):
            raise HTTPException(401, "Missing token")
        token = authorization.split(" ", 1)[1].strip()
        # Resolve player from access file
        try:
            from player_access import resolve_token
            player = resolve_token(token)
        except Exception:
            player = None
        if not player:
            raise HTTPException(401, "Invalid token")
        id_no = player.get("id_no")
        return {
            "name": player.get("name"),
            "role": player.get("role"),
            "role_label": player.get("role_label") or player.get("role"),
            "id_no": id_no,
        }

    @app.get("/api/health-player")
    def health():
        return {"ok": True, "routes": "stub-id_no"}
