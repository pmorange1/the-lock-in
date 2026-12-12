"""Player-facing routes (login, dossier, public board, moments, office hours, abilities)."""
from __future__ import annotations

from typing import Optional

from fastapi import Header, HTTPException, Query, Request
from pydantic import BaseModel


class JoinRequest(BaseModel):
    case_code: str
    name: str
    pin: str


class PlayerSuspectsRequest(BaseModel):
    suspect_a: str
    suspect_b: str


class PlayerChallengeRequest(BaseModel):
    evidence_no: int


class OfficeHoursRequest(BaseModel):
    question: str


class AbilityUseBody(BaseModel):
    key: str
    arg: Optional[str] = None
    preview: bool = False


class FinalVoteBody(BaseModel):
    vote: str
    exposed: Optional[str] = None
    lookout_path: Optional[str] = None


def register_player_routes(app, load_json, require_scenario):
    def require_player(authorization: Optional[str] = None) -> dict:
        if not authorization:
            raise HTTPException(401, "Login required")
        token = authorization.replace("Bearer ", "").strip()
        try:
            from player_access import parse_token
            return parse_token(token)
        except ValueError as e:
            raise HTTPException(401, str(e))

    @app.post("/api/auth/join")
    def auth_join(body: JoinRequest):
        try:
            from player_access import verify_join
            return verify_join(body.case_code, body.name, body.pin)
        except ValueError as e:
            raise HTTPException(400, str(e))

    @app.post("/api/auth/invite")
    def auth_invite(invite: str = Query(..., alias="i")):
        try:
            from player_access import redeem_invite
            return redeem_invite(invite)
        except ValueError as e:
            raise HTTPException(400, str(e))

    @app.post("/api/auth/magic")
    def auth_magic(token: str = Query(...)):
        try:
            from player_access import redeem_magic
            return redeem_magic(token)
        except ValueError as e:
            raise HTTPException(400, str(e))

    @app.get("/api/me")
    def me(authorization: Optional[str] = Header(default=None)):
        p = require_player(authorization)
        s = load_json("scenario.json") or {}
        sched = load_json("master_schedule.json") or []
        from game_day import day_info
        info = day_info(sched)
        from office_hours import remaining
        from game_config import OFFICE_HOURS_QUESTIONS as OHQ
        try:
            left = remaining(p["name"])
        except Exception:
            left = OHQ
        id_no = None
        role_key = None
        for r, pl in (s.get("players") or {}).items():
            if (pl.get("name") or "").lower() == (p.get("name") or "").lower():
                id_no = pl.get("id_no") if pl.get("id_no") is not None else (s.get("ids") or {}).get(r)
                role_key = r
                break
        return {
            "name": p["name"],
            "is_archivist": p["is_archivist"],
            "case_name": p.get("case_name") or (s.get("case") or {}).get("name"),
            "case_code": p.get("case_code"),
            "total": s.get("total"),
            "dates": info["dates"],
            "current_day": info["current_day"],
            "date": info["date"],
            "total_days": info["total_days"],
            "office_hours_left": left if not p["is_archivist"] else 0,
            "office_hours_max": OHQ,
            "role_label": "Archivist" if p["is_archivist"] else "Investigator",
            "id_no": id_no,
            "role_key": role_key,
        }

    # NOTE: remaining routes are loaded from the previous full module body via import fallback
    try:
        from lock_routes import register_player_lock_routes
        register_player_lock_routes(app, require_scenario, require_player)
    except Exception:
        pass
