"""GM and player lock/commitment routes registered from api.main / player_routes."""
from __future__ import annotations
from typing import Optional
from fastapi import Header, HTTPException
from pydantic import BaseModel

class CommitmentRequest(BaseModel):
    key: str
    value: str

def register_lock_routes(app, require_scenario, require_player=None):
    @app.get("/api/gm/final-votes")
    def gm_final_votes():
        from score import gm_final_overview
        return gm_final_overview(require_scenario())

    @app.post("/api/gm/final-votes/close")
    def gm_close_voting():
        from score import set_voting_locked
        return set_voting_locked(require_scenario(), True)

    @app.post("/api/gm/final-votes/open")
    def gm_open_voting():
        from score import set_voting_locked
        return set_voting_locked(require_scenario(), False)

    @app.post("/api/gm/moments/lock")
    def gm_lock_moment(kind: str = "suspects", locked: bool = True):
        from soft_pressure import set_moment_lock
        try:
            return set_moment_lock(kind, locked)
        except ValueError as e:
            raise HTTPException(400, str(e))

def register_player_lock_routes(app, require_scenario, require_player):
    @app.get("/api/me/moments")
    def me_moments(authorization: Optional[str] = Header(default=None)):
        p = require_player(authorization)
        from soft_pressure import moment_status
        return moment_status(require_scenario(), p["name"])

    @app.post("/api/me/commitment")
    def me_commitment(body: CommitmentRequest, authorization: Optional[str] = Header(default=None)):
        p = require_player(authorization)
        if p["is_archivist"]:
            raise HTTPException(400, "Archivist does not seal private investigator paths here.")
        from soft_pressure import set_commitment
        try:
            return set_commitment(require_scenario(), p["name"], body.key, body.value)
        except ValueError as e:
            raise HTTPException(400, str(e))
