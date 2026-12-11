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


class PlayerAbilityRequest(BaseModel):
    key: str
    arg: Optional[str] = None
    preview: bool = True

class PlayerEvidenceNoteRequest(BaseModel):
    evidence_key: str
    status: str = "unmarked"
    note: str = ""

class PlayerInvestigationRequest(BaseModel):
    links: list[dict] = []
    contradictions: list[dict] = []
    suspects: dict = {}
    theories: list[dict] = []
    
class FinalVoteRequest(BaseModel):
    vote: str = ""
    exposed: list[str] = []
    mentions_bonus: bool = False
    rumour_influenced: bool = False
    treated_plant_as_real: bool = False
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

    @app.post("/api/auth/magic")
    def auth_magic(token: str = Query(...)):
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

    @app.get("/api/gm/player-invites")
    def player_invites(request: Request):
        from player_access import invite_links
        base = str(request.base_url).rstrip("/")
        data = invite_links(base)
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
        try:
            raw_secret = secret_text(role_key, s)
        except Exception:
            raw_secret = ""
        try:
            ab_lines = ability_lines(role_key) or []
        except Exception:
            ab_lines = []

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
        

        # Only return ability history belonging to the authenticated player.
        try:
            import json
            from pathlib import Path

            log_path = Path("ability_log.json")
            log = (
                json.loads(log_path.read_text(encoding="utf-8"))
                if log_path.exists()
                else {"uses": []}
            )

            ability_history = [
                {
                    "date": item.get("date", ""),
                    "name": item.get("name", "Ability"),
                    "reply": item.get("reply", ""),
                    "public": item.get("public", ""),
                    "planted": item.get("planted"),
                }
                for item in log.get("uses", [])
                if item.get("player", "").strip().lower()
                == p["name"].strip().lower()
            ]
        except Exception:
            ability_history = []


        structured = {
            "role_key": role_key,
            "role_name": "The Killer" if is_killer else role_meta.get("name", role_key),
            "category": "killer" if is_killer else CATEGORY.get(role_key, ""),
            "is_killer": is_killer,
            "lock_id": sk(str((s.get("ids") or {}).get(role_key, "")), s),
            "lock_note": "Keep private unless you choose to reveal it",
            "oneline": sk(role_meta.get("oneline", "") or "", s),
            "objective": sk(role_meta.get("objective", "") or "", s),
            "knows": clean_bullets(clue_bullets) or ["Nothing beyond what you saw."],
            "did": clean_bullets(tl),
            "secret": [sk(raw_secret, s)] if raw_secret else clean_bullets(secret_bullets),
            "abilities": [sk(str(x).lstrip("•").strip(), s) for x in ab_lines],
            "archivist_note": arch_note,
            "scoring": scoring,
            "ability_history": ability_history,
        }

        return {
            "name": p["name"],
            "role_key": role_key,
            "role_name": structured["role_name"],
            "category": structured.get("category"),
            "lock_id": structured.get("lock_id"),
            "text": render_dossier(role_key, s),
            "oneline": structured.get("oneline"),
            "objective": structured.get("objective"),
            "knows": structured.get("knows"),
            "did": structured.get("did"),
            "secret": structured.get("secret"),
            "abilities": structured.get("abilities"),
            "scoring": structured.get("scoring"),
            "archivist_note": structured.get("archivist_note"),
            "dossier": structured,
            "ability_history": structured.get("ability_history", []),
        }

    
    @app.get("/api/public/evidence")
    def public_evidence(authorization: Optional[str] = Header(default=None)):
        require_player(authorization)
        s = require_scenario()
        sched = load_json("master_schedule.json") or []

        from game_day import day_info
        from skin import sk

        info = day_info(sched)
        day = info["current_day"]
        current_date = info.get("date")

        safe_rel = {"reliable": "solid", "ambiguous": "unclear"}
        out = []

        for e in s.get("evidence", []):
            eday = int(e.get("day") or 99)
            if eday > day:
                continue

            rel = (e.get("reliability") or "").lower().strip()
            out.append({
                "no": e.get("no"),
                "day": eday,
                "title": sk(e.get("title") or "", s),
                "reliability": safe_rel.get(rel),
                "text": sk(e.get("text", ""), s),
            })

        # Add Frame Artist plants to the shared evidence board.
        try:
            from abilities import planted_items

            dates = info.get("dates") or []
            existing_numbers = [
                int(item.get("no") or 0)
                for item in out
                if str(item.get("no") or "").isdigit()
            ]
            next_no = max(existing_numbers or [0]) + 1

            for plant in planted_items():
                plant_date = str(plant.get("date") or "")

                if current_date and plant_date and plant_date > current_date:
                    continue

                plant_day = (
                    dates.index(plant_date) + 1
                    if plant_date in dates
                    else day
                )

                out.append({
                    "no": next_no,
                    "day": plant_day,
                    "title": "Evidence addendum",
                    "reliability": "unclear",
                    "text": sk(plant.get("text") or "", s),
                })
                next_no += 1

        except Exception:
            pass

        out.sort(key=lambda x: (x.get("day") or 0, x.get("no") or 0))
        return out
    
    @app.get("/api/me/evidence-notes")
    def me_evidence_notes(authorization: Optional[str] = Header(default=None)):
        p = require_player(authorization)

        if p.get("is_archivist"):
            raise HTTPException(400, "This board is for investigators.")

        import json
        from pathlib import Path

        path = Path("player_evidence_notes.json")

        try:
            data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        except (OSError, json.JSONDecodeError):
            raise HTTPException(500, "Could not read your private notes.")

        case_key = str(p.get("case_code") or "").strip().lower()
        player_key = str(p.get("name") or "").strip().lower()

        return {
            "notes": data.get(case_key, {}).get(player_key, {})
        }

        @app.get("/api/me/investigation")
    def get_me_investigation(
        authorization: Optional[str] = Header(default=None)
    ):
        p = require_player(authorization)

        if p.get("is_archivist"):
            raise HTTPException(400, "Investigation is for investigators.")

        import json
        from pathlib import Path

        path = Path("player_investigations.json")

        try:
            stored = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        except (OSError, json.JSONDecodeError):
            raise HTTPException(500, "Could not read your private investigation.")

        case_key = str(p.get("case_code") or "").strip().lower()
        player_key = str(p.get("name") or "").strip().lower()

        investigation = (
            stored.get(case_key, {}).get(player_key, {})
        )

        return {
            "investigation": {
                "links": investigation.get("links", []),
                "contradictions": investigation.get("contradictions", []),
                "suspects": investigation.get("suspects", {}),
                "theories": investigation.get("theories", [])
            }
        }

    @app.post("/api/me/investigation")
    def save_me_investigation(
        body: PlayerInvestigationRequest,
        authorization: Optional[str] = Header(default=None)
    ):
        p = require_player(authorization)

        if p.get("is_archivist"):
            raise HTTPException(400, "Investigation is for investigators.")

        if len(body.links) > 100 or len(body.contradictions) > 100:
            raise HTTPException(400, "Too many investigation entries.")

        if len(body.theories) > 100 or len(body.suspects) > 100:
            raise HTTPException(400, "Too many investigation entries.")

        for item in body.links + body.contradictions:
            if (
                not isinstance(item.get("a"), str)
                or not isinstance(item.get("b"), str)
                or not isinstance(item.get("reason"), str)
                or len(item.get("a", "")) > 240
                or len(item.get("b", "")) > 240
                or len(item.get("reason", "")) > 1000
            ):
                raise HTTPException(400, "Invalid evidence connection.")

        for name, item in body.suspects.items():
            if (
                not isinstance(name, str)
                or len(name) > 100
                or not isinstance(item, dict)
                or item.get("level") not in {
                    "watch", "possible", "strong", "unlikely"
                }
                or not isinstance(item.get("note", ""), str)
                or len(item.get("note", "")) > 1200
            ):
                raise HTTPException(400, "Invalid suspect profile.")

        for item in body.theories:
            if (
                not isinstance(item.get("title"), str)
                or not isinstance(item.get("body"), str)
                or len(item.get("title", "")) > 100
                or len(item.get("body", "")) > 2000
            ):
                raise HTTPException(400, "Invalid investigation theory.")

        import json
        import os
        from pathlib import Path

        path = Path("player_investigations.json")

        try:
            stored = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        except (OSError, json.JSONDecodeError):
            raise HTTPException(500, "Could not read your private investigation.")

        case_key = str(p.get("case_code") or "").strip().lower()
        player_key = str(p.get("name") or "").strip().lower()

        case_data = stored.setdefault(case_key, {})
        case_data[player_key] = {
            "links": body.links,
            "contradictions": body.contradictions,
            "suspects": body.suspects,
            "theories": body.theories
        }

        temp_path = path.with_suffix(".tmp")

        try:
            temp_path.write_text(
                json.dumps(stored, ensure_ascii=False, indent=2),
                encoding="utf-8"
            )
            os.replace(temp_path, path)
        except OSError:
            raise HTTPException(500, "Could not save your private investigation.")

        return {"ok": True, "saved": True}
        
    @app.post("/api/me/evidence-notes")
    def save_me_evidence_note(
        body: PlayerEvidenceNoteRequest,
        authorization: Optional[str] = Header(default=None)
    ):
        p = require_player(authorization)

        if p.get("is_archivist"):
            raise HTTPException(400, "This board is for investigators.")

        if not body.evidence_key or len(body.evidence_key) > 240:
            raise HTTPException(400, "Invalid evidence item.")

        if body.status not in {
            "unmarked", "trusted", "uncertain", "disputed"
        }:
            raise HTTPException(400, "Invalid evidence assessment.")

        if len(body.note or "") > 1200:
            raise HTTPException(400, "Notes must be 1,200 characters or fewer.")

        import json
        from pathlib import Path
        import os

        path = Path("player_evidence_notes.json")

        try:
            data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        except (OSError, json.JSONDecodeError):
            raise HTTPException(500, "Could not read your private notes.")

        case_key = str(p.get("case_code") or "").strip().lower()
        player_key = str(p.get("name") or "").strip().lower()

        case_data = data.setdefault(case_key, {})
        player_data = case_data.setdefault(player_key, {})

        if body.status == "unmarked" and not (body.note or "").strip():
            player_data.pop(body.evidence_key, None)
        else:
            player_data[body.evidence_key] = {
                "status": body.status,
                "note": (body.note or "").strip()
            }

        temp_path = path.with_suffix(".tmp")

        try:
            temp_path.write_text(
                json.dumps(data, ensure_ascii=False, indent=2),
                encoding="utf-8"
            )
            os.replace(temp_path, path)
        except OSError:
            raise HTTPException(500, "Could not save your private notes.")

        return {"ok": True, "saved": True}


    @app.get("/api/public/today")
    def public_today(authorization: Optional[str] = Header(default=None)):
        p = require_player(authorization)
        s = load_json("scenario.json") or {}
        sched = load_json("master_schedule.json") or []
        from game_day import day_info
        info = day_info(sched)
        day, date = info["current_day"], info["date"]
        try:
            from message_releases import list_released
            released = set(list_released())
        except Exception:
            released = set()
        public = []
        for e in sched:
            if e.get("target_type") != "group":
                continue
            eid = e.get("id") or ""
            send_at = e.get("send_at") or ""
            if eid not in released:
                if date and not send_at.startswith(date):
                    continue
            msg = e.get("message") or ""
            title = msg.strip().split("\n")[0].replace("*", "").replace("_", "").strip()[:70]
            public.append({
                "id": eid,
                "time": send_at[11:16] if len(send_at) >= 16 else "",
                "title": title or eid,
                "preview": msg.replace("*", "").replace("_", "").strip()[:180],
                "released": eid in released,
            })
        from office_hours import remaining
        from game_config import OFFICE_HOURS_QUESTIONS as OHQ
        try:
            left = remaining(p["name"])
        except Exception:
            left = OHQ
        private = []
        if not p.get("is_archivist"):
            from private_feed import player_private_items
            private = player_private_items(sched, p["name"], date)
        return {
            "case_name": (s.get("case") or {}).get("name"),
            "current_day": day,
            "date": date,
            "total_days": info["total_days"],
            "public_items": public[:12],
            "private_items": private[:20],
            "private_count": len(private),
            "office_hours_left": 0 if p["is_archivist"] else left,
            "office_hours_max": OHQ,
            "moments_hint": "Day 3: top two suspects · Day 4: evidence challenge · Day 5: final vote" if day >= 3 else None,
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

    @app.get("/api/me/private-feed")
    def me_private_feed(authorization: Optional[str] = Header(default=None)):
        """Private DM drops for this player only (intel + dossier pointer)."""
        p = require_player(authorization)
        if p.get("is_archivist"):
            return {"items": [], "count": 0, "note": "Archivist uses the GM Companion schedule."}
        sched = load_json("master_schedule.json") or []
        from game_day import day_info
        from private_feed import player_private_items
        info = day_info(sched)
        items = player_private_items(sched, p["name"], info.get("date"))
        return {"items": items, "count": len(items), "current_day": info.get("current_day"), "date": info.get("date")}

    @app.post("/api/gm/messages/{msg_id}/release")
    def gm_release_message(msg_id: str):
        """Post a scheduled message into the player app (group or private)."""
        from message_releases import release
        sched = load_json("master_schedule.json") or []
        if not any((e.get("id") == msg_id) for e in sched):
            raise HTTPException(404, "Message not in schedule")
        return release(msg_id)

    @app.get("/api/gm/messages/released")
    def gm_released_list():
        from message_releases import list_released
        return {"ids": list_released()}

    from lock_routes import register_player_lock_routes
    register_player_lock_routes(app, require_scenario, require_player)

    @app.get("/api/me/final-vote")
    def me_final_vote_status(authorization: Optional[str] = Header(default=None)):
        p = require_player(authorization)
        if p["is_archivist"]:
            raise HTTPException(400, "The Archivist does not submit a Day 5 vote.")
        from score import player_final_status
        try:
            return player_final_status(require_scenario(), p["name"])
        except ValueError as e:
            raise HTTPException(400, str(e))

    @app.post("/api/me/final-vote")
    def me_final_vote(body: FinalVoteRequest, authorization: Optional[str] = Header(default=None)):
        p = require_player(authorization)
        if p["is_archivist"]:
            raise HTTPException(400, "The Archivist does not submit a Day 5 vote.")
        from score import submit_player_final
        try:
            return submit_player_final(
                require_scenario(),
                p["name"],
                vote=body.vote,
                exposed=body.exposed or [],
                mentions_bonus=body.mentions_bonus,
                rumour_influenced=body.rumour_influenced,
                treated_plant_as_real=body.treated_plant_as_real,
                lookout_path=body.lookout_path,
            )
        except ValueError as e:
            raise HTTPException(400, str(e))
