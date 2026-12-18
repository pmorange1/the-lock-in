"""GM and player lock/commitment routes registered from api.main / player_routes."""
from __future__ import annotations
from typing import Optional
from fastapi import Header, HTTPException
from pydantic import BaseModel

class MomentRecord(BaseModel):
    kind: str
    player: str
    first: Optional[str] = None
    second: Optional[str] = None
    evidence_no: Optional[int] = None


class ScoreFlags(BaseModel):
    flags: dict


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

    @app.get("/api/gm/moments")
    def gm_moments():
        """Day 3 suspects + Day 4 challenge: locks, who has declared and the recap texts."""
        from soft_pressure import _load, humans, evidence_list, suspects_recap, challenge_result, sk
        s = require_scenario()
        st = _load()
        return {
            "locks": st.get("locks") or {"suspects": False, "challenge": False},
            "investigators": list(humans(s)),
            "cast": [p["name"] for p in s["players"].values()],
            "evidence": [{"no": n, "title": sk(t, s)} for n, t in evidence_list(s)],
            "suspects": st.get("suspects") or {},
            "challenge": st.get("challenge") or {},
            "suspects_recap": sk(suspects_recap(s), s),
            "challenge_result": sk(challenge_result(s), s),
        }

    @app.post("/api/gm/moments/record")
    def gm_record_moment(body: MomentRecord):
        """Record a declaration a player sent by WhatsApp (soft_pressure.py suspects/challenge)."""
        from soft_pressure import record_suspects, record_challenge
        s = require_scenario()
        try:
            if body.kind == "suspects":
                msg = record_suspects(s, body.player, body.first or "", body.second or "")
            elif body.kind == "challenge":
                msg = record_challenge(s, body.player, body.evidence_no or 0)
            else:
                raise ValueError("kind must be suspects or challenge")
        except ValueError as e:
            raise HTTPException(400, str(e))
        return {"ok": True, "message": msg}

    @app.get("/api/gm/score")
    def gm_score():
        from score import gm_score_sheet
        return gm_score_sheet(require_scenario())

    @app.put("/api/gm/score/flags")
    def gm_score_flags(body: ScoreFlags):
        from score import set_group_flags
        return set_group_flags(require_scenario(), body.flags)

    @app.post("/api/gm/score/calc")
    def gm_score_calc():
        from score import calc_final_scores
        try:
            return calc_final_scores(require_scenario())
        except (KeyError, ValueError) as e:
            raise HTTPException(400, f"Could not score this game: {e}")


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
