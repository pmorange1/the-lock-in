"""Player-facing routes (login, dossier, public board, moments, office hours, abilities)."""
from __future__ import annotations

from typing import Optional

from fastapi import Header, HTTPException, Query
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


class PlayerAbilityRequest(BaseModel):
    key: str
    arg: Optional[str] = None
    preview: bool = True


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

    def _handle_magic(token: str):
        try:
            from player_access import parse_token, issue_token
            p = parse_token(token)
            fresh = issue_token(p["name"], p["role_key"], p["case_code"])
            return {
                "token": fresh,
                "player": {
                    "name": p["name"],
                    "role_key": p["role_key"],
                    "is_archivist": p["is_archivist"],
                },
                "case_name": p.get("case_name"),
                "case_code": p.get("case_code"),
            }
        except ValueError as e:
            raise HTTPException(400, str(e))

    @app.get("/api/auth/magic")
    def auth_magic_get(token: str = Query(...)):
        return _handle_magic(token)

    @app.post("/api/auth/magic")
    def auth_magic_post(token: str = Query(...)):
        return _handle_magic(token)

    @app.get("/api/gm/player-invites")
    def player_invites():
        from player_access import invite_links
        data = invite_links("")
        if not data:
            raise HTTPException(404, "No player access yet — start a game first")
        return data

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
        }

    @app.get("/api/me/dossier")
    def me_dossier(authorization: Optional[str] = Header(default=None)):
        p = require_player(authorization)
        if p["is_archivist"]:
            raise HTTPException(400, "Archivists use the GM Companion master file, not a player dossier.")
        s = require_scenario()
        role_key = p["role_key"]
        from abilities import ability_lines
        from dossiers import SCORE_KILLER, SCORE_LINE, render_dossier, role_parts, secret_text
        from roles import CATEGORY, ROLE
        from skin import sk

        role_meta = ROLE.get(role_key, {})
        tl, secret_bullets, clue_bullets = role_parts(role_key, s)
        raw_secret = secret_text(role_key, s)
        ab_lines = ability_lines(role_key)

        def clean_bullets(items):
            return [sk(x.lstrip("•").strip(), s) for x in (items or []) if x and x.strip()]

        score_raw = (SCORE_KILLER if role_key == "killer" else SCORE_LINE).replace("*HOW YOU SCORE:*", "").strip()
        scoring = []
        for chunk in score_raw.split("|"):
            item = chunk.strip().rstrip(".")
            if not item:
                continue
            parts = item.split(" ", 1)
            if len(parts) == 2 and parts[0].startswith(("+", "-")):
                scoring.append({"pts": parts[0], "label": parts[1].strip()})
            else:
                scoring.append({"pts": "PTS", "label": item})

        arch_name = (s.get("archivist") or {}).get("name") or "The Archivist"
        arch_note = sk(
            f"{arch_name} (the Archivist) holds the full file but may be loyal, corrupt, chaotic, "
            "self-interested or vengeful. Treat their word as testimony, not evidence.",
            s,
        )

        is_killer = role_key == "killer"
        structured = {
            "role_key": role_key,
            "role_name": "The Killer" if is_killer else role_meta.get("name", role_key),
            "category": "killer" if is_killer else CATEGORY.get(role_key, ""),
            "is_killer": is_killer,
            "lock_id": sk((s.get("ids") or {}).get(role_key, ""), s),
            "lock_note": "Keep private unless you choose to reveal it",
            "oneline": sk(role_meta.get("oneline", ""), s),
            "objective": sk(role_meta.get("objective", ""), s),
            "knows": clean_bullets(clue_bullets) or ["Nothing beyond what you saw."],
            "did": clean_bullets(tl),
            "secret": [sk(raw_secret, s)] if raw_secret else clean_bullets(secret_bullets),
            "abilities": [sk(x.lstrip("•").strip(), s) for x in ab_lines],
            "archivist_note": arch_note,
            "scoring": scoring,
        }

        return {
            "name": p["name"],
            "role_key": role_key,
            "role_name": role_meta.get("name", role_key),
            "text": render_dossier(role_key, s),
            "dossier": structured,
        }

    @app.get("/api/public/evidence")
    def public_evidence(authorization: Optional[str] = Header(default=None)):
        """Public evidence only — no truth, no GM reliability tags, day-gated."""
        require_player(authorization)
        s = require_scenario()
        sched = load_json("master_schedule.json") or []
        from game_day import day_info
        day = day_info(sched)["current_day"]
        # Map internal reliability to player-safe labels (never planted / red herring).
        safe_rel = {
            "reliable": "solid",
            "ambiguous": "unclear",
        }
        from skin import sk   # fills case words and puts times on this game's clock
        out = []
        for e in s.get("evidence", []):
            eday = int(e.get("day") or 99)
            if eday > day:
                continue  # not released yet
            rel = (e.get("reliability") or "").lower().strip()
            out.append({
                "no": e.get("no"),
                "day": eday,
                "title": sk(e.get("title") or "", s),
                "reliability": safe_rel.get(rel),  # None if GM-only class
                "text": sk(e.get("text", ""), s),
                # truth intentionally omitted
            })
        out.sort(key=lambda x: (x.get("day") or 0, x.get("no") or 0))
        return out

    @app.get("/api/public/today")
    def public_today(authorization: Optional[str] = Header(default=None)):
        p = require_player(authorization)
        s = load_json("scenario.json") or {}
        sched = load_json("master_schedule.json") or []
        from game_day import day_info
        info = day_info(sched)
        day, date = info["current_day"], info["date"]
        public = []
        for e in sched:
            if e.get("target_type") != "group":
                continue
            if date and not (e.get("send_at") or "").startswith(date):
                continue
            msg = e.get("message") or ""
            title = msg.strip().split("\n")[0].replace("*", "").replace("_", "").strip()[:70]
            public.append({
                "id": e.get("id"),
                "time": (e.get("send_at") or "")[11:16],
                "title": title or e.get("id"),
                "preview": msg.replace("*", "").replace("_", "").strip()[:180],
            })
        from office_hours import remaining
        from game_config import OFFICE_HOURS_QUESTIONS as OHQ
        try:
            left = remaining(p["name"])
        except Exception:
            left = OHQ
        return {
            "case_name": (s.get("case") or {}).get("name"),
            "current_day": day,
            "date": date,
            "total_days": info["total_days"],
            "public_items": public[:12],
            "office_hours_left": 0 if p["is_archivist"] else left,
            "office_hours_max": OHQ,
            "moments_hint": "Day 3: top two suspects · Day 4: evidence challenge" if day in (3, 4) else None,
        }

    @app.post("/api/me/suspects")
    def me_suspects(body: PlayerSuspectsRequest, authorization: Optional[str] = Header(default=None)):
        p = require_player(authorization)
        if p["is_archivist"]:
            raise HTTPException(400, "Archivist does not submit suspects")
        from soft_pressure import record_suspects
        try:
            msg = record_suspects(require_scenario(), p["name"], body.suspect_a, body.suspect_b)
            return {"ok": True, "message": msg}
        except ValueError as e:
            raise HTTPException(400, str(e))

    @app.post("/api/me/challenge")
    def me_challenge(body: PlayerChallengeRequest, authorization: Optional[str] = Header(default=None)):
        p = require_player(authorization)
        if p["is_archivist"]:
            raise HTTPException(400, "Archivist does not submit the evidence challenge")
        from soft_pressure import record_challenge
        try:
            msg = record_challenge(require_scenario(), p["name"], body.evidence_no)
            return {"ok": True, "message": msg}
        except ValueError as e:
            raise HTTPException(400, str(e))

    @app.get("/api/me/players")
    def me_players(authorization: Optional[str] = Header(default=None)):
        require_player(authorization)
        s = require_scenario()
        arch = s.get("archivist", {}).get("role")
        names = [p["name"] for role, p in s.get("players", {}).items() if role != arch]
        return {"players": sorted(names)}

    @app.post("/api/me/office-hours")
    def me_office_hours(body: OfficeHoursRequest, authorization: Optional[str] = Header(default=None)):
        p = require_player(authorization)
        if p["is_archivist"]:
            raise HTTPException(400, "Archivist does not submit office-hours questions here")
        from office_hours import ask_question
        try:
            return ask_question(p["name"], body.question, require_scenario())
        except ValueError as e:
            raise HTTPException(400, str(e))

    @app.get("/api/me/office-hours")
    def me_office_hours_status(authorization: Optional[str] = Header(default=None)):
        p = require_player(authorization)
        from office_hours import remaining, player_history
        from game_config import OFFICE_HOURS_QUESTIONS as OHQ
        return {
            "remaining": 0 if p["is_archivist"] else remaining(p["name"]),
            "max": OHQ,
            "history": [] if p["is_archivist"] else player_history(p["name"]),
        }

    @app.get("/api/me/abilities")
    def me_abilities(authorization: Optional[str] = Header(default=None)):
        p = require_player(authorization)
        if p["is_archivist"]:
            raise HTTPException(400, "Archivist has no investigator abilities")
        from abilities import status_for
        try:
            from skin import sk
            s = require_scenario()
            role, rows = status_for(s, p["name"])
            return {
                "player": p["name"],
                "role": role,
                "abilities": [
                    {"key": ab["key"], "name": ab["name"], "limit": ab["limit"], "used": used, "blurb": sk(ab["blurb"], s)}
                    for ab, used in rows
                ],
            }
        except ValueError as e:
            raise HTTPException(400, str(e))

    @app.post("/api/me/abilities/use")
    def me_ability_use(body: PlayerAbilityRequest, authorization: Optional[str] = Header(default=None)):
        p = require_player(authorization)
        if p["is_archivist"]:
            raise HTTPException(400, "Archivist has no investigator abilities")
        from abilities import use_ability
        try:
            result = use_ability(require_scenario(), p["name"], body.key, body.arg, preview=body.preview)
            return {
                "ok": True,
                "preview": body.preview,
                "reply": result.get("reply"),
                "public": result.get("public"),
                "tips": [{"name": n, "message": m} for n, _ph, m in result.get("tips", [])],
            }
        except ValueError as e:
            raise HTTPException(400, str(e))
