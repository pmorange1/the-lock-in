"""Player-facing routes (login, dossier, public board, moments, office hours, abilities)."""
from __future__ import annotations

from typing import Optional

from fastapi import Header, HTTPException, Query, Request
from pydantic import BaseModel


from fastapi.responses import JSONResponse


class JoinRequest(BaseModel):
    case_code: str
    name: str
    pin: str


class AccountRegisterRequest(BaseModel):
    email: str
    password: str


class UpcomingGameRequest(BaseModel):
    title: str
    case_id: str
    start_date: str
    archivist_name: str
    archivist_account_id: str

class UpcomingGameEnrolmentRequest(BaseModel):
    upcoming_game_id: str
    player_name: str


class AccountLoginRequest(BaseModel):
    email: str
    password: str

class AccountPasswordChangeRequest(BaseModel):
    password_change_token: str
    new_password: str


class AccountJoinRequest(BaseModel):
    room_code: str
    name: str
    pin: str

class AccountResumeRequest(BaseModel):
    room_code: str


class AccountLinkRequest(BaseModel):
    game_token: str



class PlayerSuspectsRequest(BaseModel):
    suspect_a: str
    suspect_b: str


class PlayerChallengeRequest(BaseModel):
    evidence_no: int


class OfficeHoursRequest(BaseModel):
    question: str

class OfficeHoursAnswerRequest(BaseModel):
    answer: str

class HouseAnnouncementRequest(BaseModel):
    message: str

class PlayerNotebookRequest(BaseModel):
    notes: list[dict] = []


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


class AccountGameFinalVoteRequest(BaseModel):
    vote: str = ""
    exposed: list[str] = []
    mentions_bonus: bool = False
    rumour_influenced: bool = False
    treated_plant_as_real: bool = False
    lookout_path: Optional[str] = None
    choice: Optional[str] = None

class AccountGameFinalScoreStateRequest(BaseModel):
    group: Optional[dict] = None
    overrides: Optional[dict] = None

class AccountGameCommitmentRequest(BaseModel):
    key: str
    value: str

class HouseChatRequest(BaseModel):
    message: str



def _evidence_kind(title: str, text: str) -> str:
    blob = f"{title} {text}".lower()
    if any(k in blob for k in ("camera", "cctv", "photo", "image", "footage", "offline", "video")):
        return "photo"
    if any(k in blob for k in ("door", "tap", "beep", "access", "wifi", "log", "reboot", "pin", "keypad", "entry")):
        return "log"
    if any(k in blob for k in ("glove", "coaster", "bottle", "keycard", "found", "plant", "nitrile", "dropper")):
        return "object"
    if any(k in blob for k in ("said", "claim", "statement", "rumour", "testimony", "told")):
        return "note"
    return "print"


def message_catalog(load_json) -> list[dict]:
    """Merge master_schedule with web/data.json items so GM posts always resolve."""
    sched = list(load_json("master_schedule.json") or [])
    by_id = {e.get("id"): dict(e) for e in sched if e.get("id")}
    from pathlib import Path as _P
    import json as _json
    for candidate in (_P("web/data.json"), _P("/app/web/data.json")):
        if not candidate.exists():
            continue
        try:
            payload = _json.loads(candidate.read_text(encoding="utf-8"))
        except Exception:
            continue
        for it in payload.get("items") or []:
            eid = it.get("id")
            if not eid:
                continue
            if eid in by_id:
                row = by_id[eid]
                if not row.get("recipient_name") and it.get("recipient"):
                    row["recipient_name"] = it.get("recipient")
                if not row.get("message") and it.get("body"):
                    row["message"] = it.get("body")
                if not row.get("title") and it.get("title"):
                    row["title"] = it.get("title")
            else:
                by_id[eid] = {
                    "id": eid,
                    "send_at": it.get("send_at") or f"{it.get('date') or ''} {it.get('time') or ''}".strip(),
                    "target_type": it.get("target_type") or "group",
                    "recipient_name": it.get("recipient") if it.get("target_type") == "dm" else None,
                    "message": it.get("body") or it.get("message") or "",
                    "title": it.get("title") or "",
                }
        break
    return list(by_id.values())


def case_location_meta(s: dict) -> dict:
    """Map active case pack → venue label + hero key for player Today."""
    case = (s or {}).get("case") or {}
    case_id = (case.get("id") or "").strip().lower()
    name = (case.get("name") or "").lower()
    venue = (case.get("tokens") or {}).get("venue") or case.get("name") or "The house"
    if not case_id:
        if "chalet" in name:
            case_id = "chalet"
        elif "meadowbrook" in name or "farmhouse" in name or "cotswold" in name:
            case_id = "cotswolds"
        elif "fernhill" in name or "offsite" in name:
            case_id = "offsite"
        elif "thornbury" in name or "manor" in name or "wedding" in name:
            case_id = "wedding"
        else:
            case_id = "cotswolds"
    if case_id not in ("chalet", "cotswolds", "offsite", "wedding"):
        case_id = "cotswolds"
    return {"case_id": case_id, "venue": venue, "location_key": case_id}


def register_player_routes(app, load_json, require_scenario):

    @app.middleware("http")
    async def require_linked_account(request: Request, call_next):
        # Game data needs a game token AND the account that owns that character.
        path = request.url.path
        if path == "/api/me" or path.startswith(("/api/me/", "/api/public/")):
            from account_store import account_owns_player, parse_account_token
            from player_access import parse_token
            try:
                game = request.headers.get("authorization", "").replace("Bearer ", "").strip()
                acct = request.headers.get("x-account-token", "").strip()
                account = parse_account_token(acct)
                if not account_owns_player(account["id"], parse_token(game)):
                    raise ValueError("Character not linked")
            except ValueError:
                return JSONResponse(
                    {"detail": "Sign in to the account linked to this character."},
                    status_code=401,
                )
        return await call_next(request)

    def require_account(authorization: Optional[str] = None):
        if not authorization:
            raise HTTPException(401, "Account login required.")

        token = authorization.replace("Bearer ", "").strip()

        try:
            from account_store import parse_account_token
            return parse_account_token(token)
        except ValueError as e:
            raise HTTPException(401, str(e))

    
    def require_started_game_player(
        game_id: str,
        authorization: Optional[str] = None,
    ):
        """Authenticate an account and verify its access to one started game."""

        account = require_account(authorization)

        from account_store import (
            list_upcoming_games,
            list_account_upcoming_game_enrolments,
        )
        from game_store import load_account_player_record

        game = next(
            (
                item for item in list_upcoming_games()
                if item["id"] == game_id
            ),
            None,
        )

        if not game or game["status"] != "started":
            raise HTTPException(404, "Started game not found.")

        enrolments = list_account_upcoming_game_enrolments(
            account["id"]
        )

        if not any(
            item["upcoming_game_id"] == game_id
            for item in enrolments
        ):
            raise HTTPException(
                403,
                "You are not enrolled in this game.",
            )

        
        try:
            record = load_account_player_record(
                game_id,
                account["id"],
            )
        except ValueError as error:
            raise HTTPException(409, str(error))

        game_details = dict(record["game"])
        game_details.update({
            "id": game_id,
            "title": game["title"],
            "start_date": game["start_date"],
            "status": game["status"],
        })

        return {
            "account": account,
            "game_id": game_id,
            "game": game_details,
            "player": record["player"],
        }



    @app.get("/api/account/roster")
    def account_roster(
        room_code: str = Query(...),
        authorization: Optional[str] = Header(default=None),
    ):
        require_account(authorization)

        from player_access import load_access
        from account_store import list_claimed_player_names

        requested_code = (room_code or "").strip().upper()

        if not requested_code:
            raise HTTPException(400, "Enter your room code.")

        active = load_access()

        if not active:
            raise HTTPException(404, "There is no active game.")

        active_code = (active.get("case_code") or "").strip().upper()

        if requested_code != active_code:
            raise HTTPException(
                404,
                "That room code is not the active game."
            )

        claimed = list_claimed_player_names(active_code)

        available = [
            (player.get("name") or "").strip()
            for player in (active.get("players") or [])
            if (player.get("name") or "").strip()
            and player["name"].strip().casefold() not in claimed
        ]

        return {
            "ok": True,
            "room_code": active_code,
            "players": available,
            "available": len(available),
        }
    @app.get("/api/gm/player-accounts")
    def gm_player_accounts():
        from account_store import list_all_accounts

        accounts = list_all_accounts()

        return {
            "accounts": accounts,
            "total": len(accounts),
            "active": sum(1 for a in accounts if a["is_active"])
        }

    @app.post("/api/gm/player-accounts/{account_id}/reset-password")
    def gm_reset_player_password(account_id: str):
        from account_store import reset_account_password

        try:
            temporary_password = reset_account_password(account_id)
        except ValueError as e:
            raise HTTPException(404, str(e))

        return {
            "ok": True,
            "temporary_password": temporary_password
        }

    @app.delete("/api/gm/player-accounts/{account_id}")
    def gm_delete_player_account(account_id: str):
        from account_store import delete_account

        try:
            delete_account(account_id)
        except ValueError as e:
            raise HTTPException(404, str(e))

        return {"ok": True}


    @app.post("/api/account/register")
    def account_register(body: AccountRegisterRequest):
        try:
            from account_store import (
                create_account,
                issue_account_token,
            )

            account = create_account(body.email, body.password)
            token = issue_account_token(account["id"])

            return {
                "ok": True,
                "token": token,
                "account": account,
                "memberships": [],
            }

        except ValueError as e:
            raise HTTPException(400, str(e))

    
    
    @app.post("/api/account/login")
    def account_login(body: AccountLoginRequest):
        from account_store import (
            authenticate_account,
            issue_account_token,
            issue_password_change_token,
            list_memberships,
        )

        account = authenticate_account(body.email, body.password)
        if not account:
            raise HTTPException(401, "Email address or password is incorrect.")

        if account.get("must_change_password"):
            token = issue_password_change_token(account["id"])
            return {
                "ok": True,
                "must_change_password": True,
                "password_change_token": token,
                "account": account,
            }

        token = issue_account_token(account["id"])
        return {
            "ok": True,
            "must_change_password": False,
            "token": token,
            "account": account,
            "memberships": list_memberships(account["id"]),
        }

    @app.post("/api/account/change-password")
    def account_change_password(body: AccountPasswordChangeRequest):
        from account_store import (
            parse_password_change_token,
            change_account_password,
            get_account,
            issue_account_token,
            list_memberships,
        )

        try:
            account_id = parse_password_change_token(body.password_change_token)
            change_account_password(account_id, body.new_password)
            account = get_account(account_id)
            token = issue_account_token(account_id)
        except ValueError as e:
            raise HTTPException(400, str(e))

        return {
            "ok": True,
            "must_change_password": False,
            "token": token,
            "account": account,
            "memberships": list_memberships(account_id),
        }

    @app.post("/api/upcoming-games/enrol")
    def enrol_in_upcoming_game(
        body: UpcomingGameEnrolmentRequest,
        authorization: Optional[str] = Header(default=None),
    ):
        account = require_account(authorization)

        from account_store import enrol_account_in_upcoming_game

        try:
            enrolment = enrol_account_in_upcoming_game(
                body.upcoming_game_id,
                account["id"],
                body.player_name,
            )
        except ValueError as e:
            raise HTTPException(400, str(e))

        return {
            "ok": True,
            "enrolment": enrolment,
        }

    @app.get("/api/upcoming-games")
    def get_upcoming_games():
        from account_store import list_upcoming_games

        return {
            "games": list_upcoming_games()
        }

    @app.get("/api/upcoming-games/my-enrolments")
    def get_my_upcoming_game_enrolments(
        authorization: Optional[str] = Header(default=None),
    ):
        account = require_account(authorization)

        from account_store import list_account_upcoming_game_enrolments

        return {
            "enrolments": list_account_upcoming_game_enrolments(
                account["id"]
            )
        }

    @app.get("/api/gm/upcoming-games/{upcoming_game_id}/enrolments")
    def gm_get_upcoming_game_enrolments(upcoming_game_id: str):
        from account_store import (
            list_upcoming_games,
            list_upcoming_game_enrolments,
        )

        games = list_upcoming_games()
        game = next(
            (item for item in games if item["id"] == upcoming_game_id),
            None,
        )

        if not game:
            raise HTTPException(404, "Upcoming game could not be found.")

        return {
            "game": game,
            "enrolments": list_upcoming_game_enrolments(upcoming_game_id),
        }

    @app.post("/api/gm/upcoming-games/{upcoming_game_id}/close")
    def gm_close_upcoming_game_enrolment(upcoming_game_id: str):
        from account_store import close_upcoming_game_enrolment

        try:
            result = close_upcoming_game_enrolment(upcoming_game_id)
        except ValueError as e:
            raise HTTPException(400, str(e))

        return result

    @app.post("/api/gm/upcoming-games/{upcoming_game_id}/cancel")
    def gm_cancel_started_upcoming_game(upcoming_game_id: str):
        from account_store import cancel_started_upcoming_game

        try:
            return cancel_started_upcoming_game(upcoming_game_id)
        except ValueError as e:
            raise HTTPException(400, str(e))

    
    @app.post("/api/gm/upcoming-games/{upcoming_game_id}/start")
    
    def gm_start_upcoming_game(upcoming_game_id: str):
        from account_store import (
            list_upcoming_games,
            list_upcoming_game_enrolments,
            reserve_upcoming_game_start,
            get_starting_upcoming_game,
            acquire_game_generation_lock,
            release_game_generation_lock,
            complete_upcoming_game_start,
            release_failed_upcoming_game_start,
        )
        from game_store import (
            inspect_game_generation,
            read_game_json,
        )

        game = next(
            (
                item for item in list_upcoming_games()
                if item["id"] == upcoming_game_id
            ),
            None,
        )

        if not game:
            raise HTTPException(
                404,
                "Upcoming game could not be found."
            )

        if game["status"] == "started":
            inspection = inspect_game_generation(upcoming_game_id)

            if inspection["state"] != "prepared":
                raise HTTPException(
                    409,
                    "The started game's files failed verification."
                )

            return {
                "ok": True,
                "game_id": upcoming_game_id,
                "status": "started",
                "already_started": True,
            }

        try:
            if game["status"] == "closed":
                start_data = reserve_upcoming_game_start(
                    upcoming_game_id
                )
            elif game["status"] == "starting":
                start_data = get_starting_upcoming_game(
                    upcoming_game_id
                )
            else:
                raise ValueError(
                    "Close enrolment before starting this game."
                )

        except ValueError as e:
            raise HTTPException(409, str(e))

        try:
            lock_token = acquire_game_generation_lock(
                upcoming_game_id
            )
        except ValueError as e:
            raise HTTPException(409, str(e))

        try:
            inspection = inspect_game_generation(upcoming_game_id)

            if inspection["state"] == "incomplete":
                raise HTTPException(
                    409,
                    "Incomplete game files were found. "
                    "They have been preserved for recovery."
                )

            if inspection["state"] == "empty":
                try:
                    from game_builder import build_game

                    build_game(
                        game_id=start_data["game_id"],
                        title=start_data["title"],
                        case_id=start_data["case_id"],
                        start_date=start_data["start_date"],
                        enrolments=start_data["enrolments"],
                        archivist_name=start_data["archivist_name"],
                        archivist_account_id=start_data["archivist_account_id"],
                    )

                except Exception:
                    inspection = inspect_game_generation(
                        upcoming_game_id
                    )

                    if inspection["state"] == "empty":
                        release_failed_upcoming_game_start(
                            upcoming_game_id
                        )

                        raise HTTPException(
                            500,
                            "Game generation failed. "
                            "The reservation has been released."
                        )

                    elif inspection["state"] == "incomplete":
                        raise HTTPException(
                            500,
                            "Game generation failed and incomplete files "
                            "were preserved for recovery."
                        )

                    elif inspection["state"] != "prepared":
                        raise HTTPException(
                            500,
                            "Game generation failed. "
                            "The game remains reserved for recovery."
                        )

            inspection = inspect_game_generation(upcoming_game_id)

            if inspection["state"] != "prepared":
                raise HTTPException(
                    500,
                    "The generated game did not pass verification. "
                    "Its files have been preserved."
                )

            assignments = read_game_json(
                upcoming_game_id,
                "player_assignments.json",
                [],
            )

            expected_roster = {
                (
                    str(item["account_id"]),
                    item["player_name"].strip(),
                )
                for item in start_data["enrolments"]
            }

            assigned_roster = {
                (
                    str(item.get("account_id") or ""),
                    str(item.get("player_name") or "").strip(),
                )
                for item in assignments
                if not item.get("is_archivist")
            }

            current_roster = {
                (
                    str(item["account_id"]),
                    item["player_name"].strip(),
                )
                for item in list_upcoming_game_enrolments(
                    upcoming_game_id
                )
            }

            if (
                expected_roster != assigned_roster
                or expected_roster != current_roster
            ):
                raise HTTPException(
                    409,
                    "The generated characters do not match the "
                    "registered players. The game has not been started."
                )

            try:
                result = complete_upcoming_game_start(
                    upcoming_game_id,
                    lock_token,
                )
            except ValueError as e:
                raise HTTPException(409, str(e))

            return {
                "ok": True,
                "game_id": upcoming_game_id,
                "status": "started",
                "verification": inspection["verification"],
                "start": result,
            }

        finally:
            try:
                release_game_generation_lock(
                    upcoming_game_id,
                    lock_token,
                )
            except ValueError:
                pass




    @app.get("/api/gm/upcoming-games/{upcoming_game_id}/archivist-view")
    def gm_get_archivist_game_view(
        upcoming_game_id: str,
        request: Request,
    ):
        from account_store import (
            list_upcoming_games,
            parse_account_token,
            is_owner_account,
            list_account_archivist_games,
        )
        from game_store import load_archivist_game_record

        token = request.cookies.get("lockin_owner_session")
        if not token:
            raise HTTPException(401, "Owner login required.")

        try:
            account = parse_account_token(token)
        except (ValueError, KeyError, TypeError):
            raise HTTPException(401, "Invalid owner session.")

        if not is_owner_account(account["id"]):
            raise HTTPException(403, "Owner access required.")

        owned_games = list_account_archivist_games(account["id"])
        if not any(
            item["id"] == upcoming_game_id
            for item in owned_games
        ):
            raise HTTPException(403, "You do not own this game.")

        token = request.cookies.get("lockin_owner_session")
        if not token:
            raise HTTPException(401, "Owner login required.")

        try:
            account = parse_account_token(token)
        except (ValueError, KeyError, TypeError):
            raise HTTPException(401, "Invalid owner session.")

        if not is_owner_account(account["id"]):
            raise HTTPException(403, "Owner access required.")

        owned_games = list_account_archivist_games(account["id"])
        if not any(
            item["id"] == upcoming_game_id
            for item in owned_games
        ):
            raise HTTPException(403, "You do not own this game.")

        game = next(
            (
                item for item in list_upcoming_games()
                if item["id"] == upcoming_game_id
            ),
            None,
        )

        if not game:
            raise HTTPException(
                404,
                "Upcoming game could not be found."
            )

        if game["status"] not in ("starting", "started"):
            raise HTTPException(
                409,
                "This game has not been started."
            )

        
        try:
            record = load_archivist_game_record(
                upcoming_game_id
            )

            if game["status"] == "started":
                from account_store import list_game_release_audit

                record["release_audit"] = (
                    list_game_release_audit(upcoming_game_id)
                )
            else:
                record["release_audit"] = []

            return record

        except (ValueError, OSError) as e:
            raise HTTPException(409, str(e))

    @app.get("/api/gm/upcoming-games/{upcoming_game_id}/ability-history")
    def gm_upcoming_game_ability_history(
        upcoming_game_id: str,
        request: Request,
    ):
        from account_store import (
            list_upcoming_games,
            list_game_ability_events,
            parse_account_token,
            is_owner_account,
            list_account_archivist_games,
        )

        token = request.cookies.get("lockin_owner_session")
        if not token:
            raise HTTPException(401, "Owner login required.")

        try:
            account = parse_account_token(token)
        except (ValueError, KeyError, TypeError):
            raise HTTPException(401, "Invalid owner session.")

        if not is_owner_account(account["id"]):
            raise HTTPException(403, "Owner access required.")

        owned_games = list_account_archivist_games(account["id"])
        if not any(
            item["id"] == upcoming_game_id
            for item in owned_games
        ):
            raise HTTPException(403, "You do not own this game.")

        game = next(
            (
                item for item in list_upcoming_games()
                if item["id"] == upcoming_game_id
            ),
            None,
        )

        if not game:
            raise HTTPException(404, "Game not found.")

        if game["status"] not in ("started", "completed"):
            raise HTTPException(
                409,
                "This game has not started."
            )

        try:
            events = list_game_ability_events(upcoming_game_id)
        except ValueError as error:
            raise HTTPException(409, str(error))

        return {
            "ok": True,
            "game_id": upcoming_game_id,
            "events": events,
            "count": len(events),
        }

    @app.get("/api/gm/upcoming-games/{upcoming_game_id}/announcements")
    def gm_list_upcoming_game_announcements(
        upcoming_game_id: str,
        request: Request,
    ):
        from account_store import (
            list_upcoming_games,
            list_game_announcements,
            parse_account_token,
            is_owner_account,
            list_account_archivist_games,
        )

        token = request.cookies.get("lockin_owner_session")
        if not token:
            raise HTTPException(401, "Owner login required.")

        try:
            account = parse_account_token(token)
        except (ValueError, KeyError, TypeError):
            raise HTTPException(401, "Invalid owner session.")

        if not is_owner_account(account["id"]):
            raise HTTPException(403, "Owner access required.")

        owned_games = list_account_archivist_games(account["id"])
        if not any(
            item["id"] == upcoming_game_id
            for item in owned_games
        ):
            raise HTTPException(403, "You do not own this game.")

        game = next(
            (
                item for item in list_upcoming_games()
                if item["id"] == upcoming_game_id
            ),
            None,
        )

        if not game:
            raise HTTPException(404, "Game not found.")

        if game["status"] != "started":
            raise HTTPException(409, "This game is not active.")

        try:
            announcements = list_game_announcements(
                upcoming_game_id,
                limit=30,
            )
        except ValueError as error:
            raise HTTPException(409, str(error))

        return {
            "ok": True,
            "game_id": upcoming_game_id,
            "announcements": announcements,
        }


    @app.post("/api/gm/upcoming-games/{upcoming_game_id}/announcements")
    def gm_publish_upcoming_game_announcement(
        upcoming_game_id: str,
        body: HouseAnnouncementRequest,
        request: Request,
    ):
        from account_store import (
            list_upcoming_games,
            publish_game_announcement,
            parse_account_token,
            is_owner_account,
            list_account_archivist_games,
        )

        token = request.cookies.get("lockin_owner_session")
        if not token:
            raise HTTPException(401, "Owner login required.")

        try:
            account = parse_account_token(token)
        except (ValueError, KeyError, TypeError):
            raise HTTPException(401, "Invalid owner session.")

        if not is_owner_account(account["id"]):
            raise HTTPException(403, "Owner access required.")

        owned_games = list_account_archivist_games(account["id"])
        if not any(
            item["id"] == upcoming_game_id
            for item in owned_games
        ):
            raise HTTPException(403, "You do not own this game.")

        game = next(
            (
                item for item in list_upcoming_games()
                if item["id"] == upcoming_game_id
            ),
            None,
        )

        if not game:
            raise HTTPException(404, "Game not found.")

        if game["status"] != "started":
            raise HTTPException(409, "This game is not active.")

        try:
            announcement = publish_game_announcement(
                upcoming_game_id,
                body.message,
                "THE HOUSE",
            )
        except ValueError as error:
            raise HTTPException(400, str(error))

        return {
            "ok": True,
            "game_id": upcoming_game_id,
            "announcement": announcement,
        }

    @app.get("/api/gm/upcoming-games")
    def gm_list_upcoming_games(request: Request):
        from account_store import (
            parse_account_token,
            is_owner_account,
            list_account_archivist_games,
        )

        token = request.cookies.get("lockin_owner_session")
        if not token:
            raise HTTPException(401, "Owner login required.")

        try:
            account = parse_account_token(token)
        except (ValueError, KeyError, TypeError):
            raise HTTPException(401, "Invalid owner session.")

        if not is_owner_account(account["id"]):
            raise HTTPException(403, "Owner access required.")

        games = list_account_archivist_games(account["id"])

        return {
            "ok": True,
            "games": games,
        }

    @app.get("/api/gm/active-game")
    def gm_get_active_game(request: Request):
        from account_store import (
            parse_account_token,
            is_owner_account,
            list_account_archivist_games,
        )
        from game_store import load_archivist_game_record

        token = request.cookies.get("lockin_owner_session")
        if not token:
            raise HTTPException(401, "Owner login required.")

        try:
            account = parse_account_token(token)
        except (ValueError, KeyError, TypeError):
            raise HTTPException(401, "Invalid owner session.")

        if not is_owner_account(account["id"]):
            raise HTTPException(403, "Owner access required.")

        games = list_account_archivist_games(account["id"])
        active_games = [
            game for game in games
            if game["status"] == "started"
        ]

        if len(active_games) > 1:
            raise HTTPException(
                409,
                "More than one active game was found."
            )

        if not active_games:
            return {
                "ok": True,
                "game": None,
            }

        game = active_games[0]

        try:
            record = load_archivist_game_record(game["id"])

            from account_store import list_game_release_audit
            record["release_audit"] = list_game_release_audit(
                game["id"]
            )

            return {
                "ok": True,
                **record,
            }

        except (ValueError, OSError) as error:
            raise HTTPException(409, str(error))

    @app.get("/api/gm/active-game/ability-log")
    def gm_active_game_ability_log(request: Request):
        from account_store import (
            parse_account_token,
            is_owner_account,
            list_account_archivist_games,
            list_game_ability_events,
        )

        token = request.cookies.get("lockin_owner_session")
        if not token:
            raise HTTPException(401, "Owner login required.")

        try:
            account = parse_account_token(token)
        except (ValueError, KeyError, TypeError):
            raise HTTPException(401, "Invalid owner session.")

        if not is_owner_account(account["id"]):
            raise HTTPException(403, "Owner access required.")

        active = [
            game for game in list_account_archivist_games(account["id"])
            if game["status"] == "started"
        ]

        if len(active) > 1:
            raise HTTPException(409, "More than one active game was found.")

        if not active:
            return {"uses": []}

        events = list_game_ability_events(active[0]["id"])

        return {
            "uses": [
                {
                    **(item.get("event") or {}),
                    "player": item.get("player_name"),
                }
                for item in events
            ]
        }

    @app.get("/api/gm/active-game/evidence")
    def gm_active_game_evidence(request: Request):
        from account_store import (
            parse_account_token,
            is_owner_account,
            list_account_archivist_games,
        )
        from game_store import read_game_json
        from skin import sk

        token = request.cookies.get("lockin_owner_session")
        if not token:
            raise HTTPException(401, "Owner login required.")

        try:
            account = parse_account_token(token)
        except (ValueError, KeyError, TypeError):
            raise HTTPException(401, "Invalid owner session.")

        if not is_owner_account(account["id"]):
            raise HTTPException(403, "Owner access required.")

        active = [
            game for game in list_account_archivist_games(account["id"])
            if game["status"] == "started"
        ]

        if len(active) > 1:
            raise HTTPException(409, "More than one active game was found.")

        if not active:
            return []

        scenario = read_game_json(active[0]["id"], "scenario.json", {})
        if not isinstance(scenario, dict):
            raise HTTPException(409, "Game scenario is unavailable.")

        evidence = []
        for item in scenario.get("evidence") or []:
            if not isinstance(item, dict):
                continue
            entry = dict(item)
            for key in ("title", "text", "summary", "truth"):
                if isinstance(entry.get(key), str):
                    entry[key] = sk(entry[key], scenario)
            evidence.append(entry)

        return evidence

    @app.get("/api/gm/active-game/moments")
    def gm_active_game_moments(request: Request):
        from account_store import (
            parse_account_token,
            is_owner_account,
            list_account_archivist_games,
            get_game_soft_pressure_state,
        )
        from game_store import read_game_json

        token = request.cookies.get("lockin_owner_session")
        if not token:
            raise HTTPException(401, "Owner login required.")

        try:
            account = parse_account_token(token)
        except (ValueError, KeyError, TypeError):
            raise HTTPException(401, "Invalid owner session.")

        if not is_owner_account(account["id"]):
            raise HTTPException(403, "Owner access required.")

        active = [
            game for game in list_account_archivist_games(account["id"])
            if game["status"] == "started"
        ]

        if len(active) > 1:
            raise HTTPException(409, "More than one active game was found.")

        if not active:
            return {"ok": True, "game": None}

        game_id = active[0]["id"]

        try:
            state = get_game_soft_pressure_state(game_id)
            scenario = read_game_json(game_id, "scenario.json", {})
        except (ValueError, OSError) as error:
            raise HTTPException(409, str(error))

        if not isinstance(scenario, dict):
            raise HTTPException(409, "Game scenario is unavailable.")

        players = scenario.get("players") or {}
        archivist_role = (scenario.get("archivist") or {}).get("role")

        investigators = [
            item["name"]
            for role, item in players.items()
            if role != archivist_role
            and isinstance(item, dict)
            and item.get("name")
        ]

        cast = [
            item["name"]
            for item in players.values()
            if isinstance(item, dict) and item.get("name")
        ]

        evidence = [
            {
                "no": item["no"],
                "title": item["title"],
                "day": item.get("day", 99),
            }
            for item in scenario.get("evidence", [])
            if isinstance(item, dict)
            and isinstance(item.get("no"), int)
            and item.get("day", 99) <= 4
            and item.get("title")
        ]

        return {
            "ok": True,
            "game_id": game_id,
            "investigators": investigators,
            "cast": cast,
            "evidence": evidence,
            "suspects": state["suspects"],
            "challenge": state["challenge"],
            "locks": state["locks"],
            "commitments": state["commitments"],
            "suspects_recap": "",
            "challenge_result": "",
        }

    @app.post("/api/gm/active-game/moments/lock")
    def gm_active_game_moment_lock(
        request: Request,
        kind: str = "suspects",
        locked: bool = True,
    ):
        from account_store import (
            parse_account_token,
            is_owner_account,
            list_account_archivist_games,
            update_game_soft_pressure_state,
        )

        token = request.cookies.get("lockin_owner_session")
        if not token:
            raise HTTPException(401, "Owner login required.")

        try:
            account = parse_account_token(token)
        except (ValueError, KeyError, TypeError):
            raise HTTPException(401, "Invalid owner session.")

        if not is_owner_account(account["id"]):
            raise HTTPException(403, "Owner access required.")

        active = [
            game for game in list_account_archivist_games(account["id"])
            if game["status"] == "started"
        ]

        if len(active) != 1:
            raise HTTPException(409, "Exactly one active game is required.")

        try:
            update_game_soft_pressure_state(
                active[0]["id"],
                "locks",
                kind,
                locked,
            )
        except ValueError as error:
            raise HTTPException(400, str(error))

        return {"ok": True, "message": "Game section lock updated."}

    @app.post("/api/gm/active-game/moments/record")
    def gm_active_game_record_moment(request: Request, body: dict):
        from account_store import (
            parse_account_token,
            is_owner_account,
            list_account_archivist_games,
            update_game_soft_pressure_state,
        )
        from game_store import read_game_json

        token = request.cookies.get("lockin_owner_session")
        if not token:
            raise HTTPException(401, "Owner login required.")

        try:
            account = parse_account_token(token)
        except (ValueError, KeyError, TypeError):
            raise HTTPException(401, "Invalid owner session.")

        if not is_owner_account(account["id"]):
            raise HTTPException(403, "Owner access required.")

        active = [
            game for game in list_account_archivist_games(account["id"])
            if game["status"] == "started"
        ]

        if len(active) != 1:
            raise HTTPException(409, "Exactly one active game is required.")

        game_id = active[0]["id"]
        scenario = read_game_json(game_id, "scenario.json", {})
        if not isinstance(scenario, dict):
            raise HTTPException(409, "Game scenario is unavailable.")

        players = scenario.get("players") or {}
        archivist_role = (scenario.get("archivist") or {}).get("role")
        investigators = {
            item["name"]
            for role, item in players.items()
            if role != archivist_role
            and isinstance(item, dict)
            and item.get("name")
        }
        cast = {
            item["name"]
            for item in players.values()
            if isinstance(item, dict) and item.get("name")
        }

        kind = body.get("kind")
        player = body.get("player")

        if player not in investigators:
            raise HTTPException(400, "Choose a valid investigator.")

        try:
            if kind == "suspects":
                first = body.get("first", "")
                second = body.get("second", "")
                if first not in cast or second not in cast:
                    raise ValueError("Choose two valid cast members.")
                update_game_soft_pressure_state(
                    game_id, "suspects", player, [first, second]
                )
            elif kind == "challenge":
                evidence_no = body.get("evidence_no")
                valid_evidence = {
                    item.get("no")
                    for item in scenario.get("evidence", [])
                    if isinstance(item, dict)
                    and isinstance(item.get("no"), int)
                    and item.get("day", 99) <= 4
                }
                if evidence_no not in valid_evidence:
                    raise ValueError("Choose valid evidence from Days 1–4.")
                update_game_soft_pressure_state(
                    game_id, "challenge", player, evidence_no
                )
            else:
                raise ValueError("Kind must be suspects or challenge.")
        except ValueError as error:
            raise HTTPException(400, str(error))

        return {"ok": True, "message": "Player declaration recorded."}

    @app.get("/api/gm/active-game/final-votes")
    def gm_active_game_final_votes(request: Request):
        from account_store import (
            parse_account_token,
            is_owner_account,
            list_account_archivist_games,
            list_game_final_votes,
            get_game_final_vote_overview,
        )

        token = request.cookies.get("lockin_owner_session")
        if not token:
            raise HTTPException(401, "Owner login required.")

        try:
            account = parse_account_token(token)
        except (ValueError, KeyError, TypeError):
            raise HTTPException(401, "Invalid owner session.")

        if not is_owner_account(account["id"]):
            raise HTTPException(403, "Owner access required.")

        games = list_account_archivist_games(account["id"])
        active = [
            game for game in games
            if game["status"] == "started"
        ]

        if len(active) > 1:
            raise HTTPException(409, "More than one active game was found.")

        if not active:
            return {
                "ok": True,
                "game": None,
                "overview": None,
                "ballots": [],
            }

        game_id = active[0]["id"]

        try:
            return {
                "ok": True,
                "game": active[0],
                "overview": get_game_final_vote_overview(game_id),
                "ballots": list_game_final_votes(game_id),
            }
        except ValueError as error:
            raise HTTPException(409, str(error))

    @app.get("/api/gm/active-game/day5/reveal-preview")
    def gm_active_game_day5_reveal_preview(request: Request):
        from account_store import (
            parse_account_token,
            is_owner_account,
            list_account_archivist_games,
            get_game_final_vote_overview,
            get_game_soft_pressure_state,
            list_game_ability_events,
        )
        from game_store import read_game_json, verify_prepared_game
        from game_scoring import calculate_game_final_scores
        from build_day5_reveal import render_reveal

        token = request.cookies.get("lockin_owner_session")
        if not token:
            raise HTTPException(401, "Owner login required.")

        try:
            account = parse_account_token(token)
        except (ValueError, KeyError, TypeError):
            raise HTTPException(401, "Invalid owner session.")

        if not is_owner_account(account["id"]):
            raise HTTPException(403, "Owner access required.")

        games = [
            game for game in list_account_archivist_games(account["id"])
            if game["status"] == "started"
        ]

        if len(games) != 1:
            raise HTTPException(409, "Exactly one active game is required.")

        game_id = games[0]["id"]

        try:
            verify_prepared_game(game_id)
            vote_state = get_game_final_vote_overview(game_id)
            if not vote_state["locked"]:
                raise HTTPException(
                    409,
                    "Lock final voting before preparing the Day 5 reveal."
                )

            scenario = read_game_json(
                game_id,
                "scenario.json",
                default=None,
            )
            if not isinstance(scenario, dict):
                raise HTTPException(409, "The active game's scenario is unavailable.")

            planted_items = [
                item["event"]["planted"]
                for item in list_game_ability_events(game_id)
                if isinstance(item.get("event"), dict)
                and isinstance(item["event"].get("planted"), dict)
            ]

            reveal = render_reveal(
                scenario,
                soft_pressure_state=get_game_soft_pressure_state(game_id),
                planted_items_data=planted_items,
            )
            scores = calculate_game_final_scores(game_id)

            return {
                "ok": True,
                "game_id": game_id,
                "reveal": reveal + "\n\n" + scores["score_text"],
                "published": False,
                "message": "Active game's Day 5 reveal preview prepared. The scheduled release is unchanged.",
            }

        except HTTPException:
            raise
        except ValueError as error:
            raise HTTPException(409, str(error))
    @app.get("/api/gm/active-game/final-score-preview")
    def gm_active_game_final_score_preview(request: Request):
        from account_store import (
            parse_account_token,
            is_owner_account,
            list_account_archivist_games,
        )
        from game_scoring import calculate_game_final_scores

        token = request.cookies.get("lockin_owner_session")
        if not token:
            raise HTTPException(401, "Owner login required.")

        try:
            account = parse_account_token(token)
        except (ValueError, KeyError, TypeError):
            raise HTTPException(401, "Invalid owner session.")

        if not is_owner_account(account["id"]):
            raise HTTPException(403, "Owner access required.")

        games = [
            game for game in list_account_archivist_games(account["id"])
            if game["status"] == "started"
        ]

        if len(games) != 1:
            raise HTTPException(409, "Exactly one active game is required.")

        try:
            return calculate_game_final_scores(games[0]["id"])
        except ValueError as error:
            raise HTTPException(409, str(error))

    @app.get("/api/gm/active-game/final-score-state")
    def gm_active_game_final_score_state(request: Request):
        from account_store import (
            parse_account_token,
            is_owner_account,
            list_account_archivist_games,
            get_game_final_score_state,
        )

        token = request.cookies.get("lockin_owner_session")
        if not token:
            raise HTTPException(401, "Owner login required.")

        try:
            account = parse_account_token(token)
        except (ValueError, KeyError, TypeError):
            raise HTTPException(401, "Invalid owner session.")

        if not is_owner_account(account["id"]):
            raise HTTPException(403, "Owner access required.")

        games = [
            game for game in list_account_archivist_games(account["id"])
            if game["status"] == "started"
        ]

        if len(games) != 1:
            raise HTTPException(409, "Exactly one active game is required.")

        try:
            from game_store import read_game_json

            game_id = games[0]["id"]
            state = get_game_final_score_state(game_id)
            scenario = read_game_json(
                game_id,
                "scenario.json",
                default={}
            )
            state["bonus_key"] = (
                (scenario.get("bonus") or {}).get("key")
                if isinstance(scenario, dict)
                else None
            )
            return state
        except ValueError as error:
            raise HTTPException(409, str(error))

    @app.put("/api/gm/active-game/final-score-state")
    def gm_save_active_game_final_score_state(
        request: Request,
        body: AccountGameFinalScoreStateRequest,
    ):
        from account_store import (
            parse_account_token,
            is_owner_account,
            list_account_archivist_games,
            save_game_final_score_state,
        )
        from game_store import load_archivist_game_record

        token = request.cookies.get("lockin_owner_session")
        if not token:
            raise HTTPException(401, "Owner login required.")

        try:
            account = parse_account_token(token)
        except (ValueError, KeyError, TypeError):
            raise HTTPException(401, "Invalid owner session.")

        if not is_owner_account(account["id"]):
            raise HTTPException(403, "Owner access required.")

        games = [
            game for game in list_account_archivist_games(account["id"])
            if game["status"] == "started"
        ]

        if len(games) != 1:
            raise HTTPException(409, "Exactly one active game is required.")

        game_id = games[0]["id"]

        try:
            record = load_archivist_game_record(game_id)
            valid_names = {
                item["player_name"]
                for item in record["roster"]
                if item.get("player_name")
            }

            overrides = body.overrides or {}
            if not isinstance(overrides, dict):
                raise HTTPException(400, "Overrides must be an object.")

            if any(name not in valid_names for name in overrides):
                raise HTTPException(
                    400,
                    "An override refers to an unknown player.",
                )

            return save_game_final_score_state(
                game_id,
                body.group or {},
                overrides,
            )

        except HTTPException:
            raise
        except ValueError as error:
            raise HTTPException(409, str(error))
    
    @app.get("/api/gm/active-game/office-hours")
    def gm_active_game_office_hours(request: Request):
        from account_store import (
            parse_account_token,
            is_owner_account,
            list_account_archivist_games,
            list_game_office_hours_for_gm,
        )

        token = request.cookies.get("lockin_owner_session")
        if not token:
            raise HTTPException(401, "Owner login required.")

        try:
            account = parse_account_token(token)
        except (ValueError, KeyError, TypeError):
            raise HTTPException(401, "Invalid owner session.")

        if not is_owner_account(account["id"]):
            raise HTTPException(403, "Owner access required.")

        games = [
            game for game in list_account_archivist_games(account["id"])
            if game["status"] == "started"
        ]

        if len(games) > 1:
            raise HTTPException(409, "More than one active game was found.")

        if not games:
            return {"ok": True, "questions": []}

        try:
            return list_game_office_hours_for_gm(
                games[0]["id"], account["id"]
            )
        except ValueError as error:
            raise HTTPException(409, str(error))

    @app.post("/api/gm/active-game/office-hours/{question_id}/answer")
    def gm_answer_active_game_office_hour(
        question_id: int,
        body: OfficeHoursAnswerRequest,
        request: Request,
    ):
        from account_store import (
            parse_account_token,
            is_owner_account,
            list_account_archivist_games,
            answer_game_office_hour,
        )

        token = request.cookies.get("lockin_owner_session")
        if not token:
            raise HTTPException(401, "Owner login required.")

        try:
            account = parse_account_token(token)
        except (ValueError, KeyError, TypeError):
            raise HTTPException(401, "Invalid owner session.")

        if not is_owner_account(account["id"]):
            raise HTTPException(403, "Owner access required.")

        games = [
            game for game in list_account_archivist_games(account["id"])
            if game["status"] == "started"
        ]

        if len(games) != 1:
            raise HTTPException(409, "Exactly one active game is required.")

        try:
            return answer_game_office_hour(
                games[0]["id"], account["id"], question_id, body.answer
            )
        except ValueError as error:
            raise HTTPException(400, str(error))

    @app.get("/api/account/games/{game_id}/office-hours")
    def account_game_office_hours(
        game_id: str,
        authorization: Optional[str] = Header(default=None),
    ):
        access = require_started_game_player(game_id, authorization)
        from account_store import list_game_office_hours_for_player
        from game_config import OFFICE_HOURS_QUESTIONS

        return list_game_office_hours_for_player(
            game_id,
            access["account"]["id"],
            daily_limit=OFFICE_HOURS_QUESTIONS,
        )

    @app.post("/api/account/games/{game_id}/office-hours")
    def account_game_submit_office_hour(
        game_id: str,
        body: OfficeHoursRequest,
        authorization: Optional[str] = Header(default=None),
    ):
        access = require_started_game_player(game_id, authorization)
        from account_store import submit_game_office_hour
        from game_config import OFFICE_HOURS_QUESTIONS

        try:
            return submit_game_office_hour(
                game_id,
                access["account"]["id"],
                "",
                body.question,
                daily_limit=OFFICE_HOURS_QUESTIONS,
            )
        except ValueError as error:
            raise HTTPException(400, str(error))


    @app.post("/api/gm/active-game/schedule/{schedule_id}/release")
    def gm_release_active_game_schedule_item(
        schedule_id: str,
        request: Request,
    ):
        from account_store import (
            parse_account_token,
            is_owner_account,
            list_account_archivist_games,
            record_game_scheduled_release,
        )
        from game_store import read_game_json

        token = request.cookies.get("lockin_owner_session")

        if not token:
            raise HTTPException(401, "Owner login required.")

        try:
            account = parse_account_token(token)
        except (ValueError, KeyError, TypeError):
            raise HTTPException(401, "Invalid owner session.")

        if not is_owner_account(account["id"]):
            raise HTTPException(403, "Owner access required.")

        games = list_account_archivist_games(account["id"])
        active_games = [
            game for game in games
            if game["status"] == "started"
        ]

        if len(active_games) != 1:
            raise HTTPException(
                409,
                "Exactly one active game is required."
            )

        game_id = active_games[0]["id"]

        schedule = read_game_json(
            game_id,
            "master_schedule.json",
            [],
        )

        item = next(
            (
                entry for entry in schedule
                if isinstance(entry, dict)
                and entry.get("id") == schedule_id
            ),
            None,
        )

        if not item:
            raise HTTPException(404, "Scheduled message not found.")

        if item.get("dynamic"):
            raise HTTPException(
                409,
                "This message is generated automatically and cannot "
                "be manually released."
            )

        target_type = item.get("target_type")
        message = item.get("message")

        if target_type not in ("group", "dm"):
            raise HTTPException(400, "Invalid message recipient.")

        if not isinstance(message, str) or not message.strip():
            raise HTTPException(400, "Message content is unavailable.")

        recipient_account_id = (
            str(item.get("account_id") or "").strip()
            if target_type == "dm"
            else None
        )

        payload = {"message": message}

        if item.get("evidence_no") is not None:
            payload["evidence_no"] = item["evidence_no"]

        try:
            result = record_game_scheduled_release(
                game_id=game_id,
                schedule_id=schedule_id,
                send_at=item.get("send_at"),
                target_type=target_type,
                payload=payload,
                account_id=recipient_account_id,
                release_source="manual",
            )
        except ValueError as error:
            raise HTTPException(409, str(error))

        return {
            "ok": True,
            "game_id": game_id,
            "schedule_id": schedule_id,
            "inserted": result["inserted"],
        }


    @app.post("/api/gm/upcoming-games")
    def gm_create_upcoming_game(body: UpcomingGameRequest):
        from account_store import create_upcoming_game

        try:
            game = create_upcoming_game(
                body.title,
                body.case_id,
                body.start_date,
                body.archivist_name,
                body.archivist_account_id,
            )
        except ValueError as e:
            raise HTTPException(400, str(e))

        return {
            "ok": True,
            "game": game,
        }


    @app.get("/api/account/me")
    def account_me(authorization: Optional[str] = Header(default=None)):
        account = require_account(authorization)

        from account_store import list_memberships

        return {
            "account": account,
            "memberships": list_memberships(account["id"]),
        }

    
    @app.get("/api/account/archivist-games")
    def account_archivist_games(
        authorization: Optional[str] = Header(default=None),
    ):
        account = require_account(authorization)

        from account_store import list_account_archivist_games

        games = list_account_archivist_games(account["id"])

        return {
            "ok": True,
            "games": games,
        }


    @app.get("/api/account/archivist-games/{game_id}")
    def account_archivist_game_view(
        game_id: str,
        authorization: Optional[str] = Header(default=None),
    ):
        account = require_account(authorization)

        from account_store import list_account_archivist_games
        from game_store import load_archivist_game_record

        assigned_games = list_account_archivist_games(
            account["id"]
        )

        game = next(
            (
                item for item in assigned_games
                if item["id"] == game_id
            ),
            None,
        )

        if not game:
            raise HTTPException(
                403,
                "This game is not assigned to your Archivist account."
            )

        if game["status"] not in ("starting", "started"):
            raise HTTPException(
                409,
                "This game has not started yet."
            )

        try:
            record = load_archivist_game_record(game_id)

            if game["status"] == "started":
                from account_store import list_game_release_audit

                record["release_audit"] = (
                    list_game_release_audit(game_id)
                )
            else:
                record["release_audit"] = []

            return record

        except (ValueError, OSError) as error:
            raise HTTPException(409, str(error))


    
    @app.get("/api/account/active-game")
    def account_active_game(
        authorization: Optional[str] = Header(default=None),
    ):
        account = require_account(authorization)

        from account_store import (
            list_upcoming_games,
            list_account_upcoming_game_enrolments,
        )
        from game_store import load_account_player_record

        enrolments = list_account_upcoming_game_enrolments(
            account["id"]
        )

        enrolled_game_ids = {
            item["upcoming_game_id"]
            for item in enrolments
        }

        active_games = [
            game
            for game in list_upcoming_games()
            if game["status"] == "started"
            and game["id"] in enrolled_game_ids
        ]

        if not active_games:
            raise HTTPException(
                404,
                "You do not have an active game yet."
            )

        if len(active_games) > 1:
            raise HTTPException(
                409,
                "More than one active game was found."
            )

        game = active_games[0]

        try:
            record = load_account_player_record(
                game["id"],
                account["id"],
            )
        except ValueError as e:
            raise HTTPException(409, str(e))

        record["game"]["start_date"] = (
            game.get("start_date")
            or record["game"].get("start_date")
        )

        return {
            "ok": True,
            **record,
        }

    
    @app.get("/api/account/games/{game_id}/me")
    def account_game_player(
        game_id: str,
        authorization: Optional[str] = Header(default=None),
    ):
        access = require_started_game_player(
            game_id,
            authorization,
        )

        return {
            "ok": True,
            "game_id": access["game_id"],
            "game": access["game"],
            "player": access["player"],
        }

    @app.get("/api/account/games/{game_id}/abilities")
    def account_game_abilities(
        game_id: str,
        authorization: Optional[str] = Header(default=None),
    ):
        access = require_started_game_player(game_id, authorization)

        try:
            from game_store import (
                load_account_game_scenario,
                read_game_json,
            )
            from abilities import status_for_game
            from game_day import day_info
            from skin import sk

            scenario = load_account_game_scenario(
                game_id,
                access["account"]["id"],
            )
            schedule = read_game_json(
                game_id,
                "master_schedule.json",
                [],
            )
            day_number = day_info(schedule)["current_day"]
            day = f"{access['game'].get('case_id')}:day{day_number}"

            role, rows = status_for_game(
                scenario,
                access["player"]["player_name"],
                access["account"]["id"],
                game_id,
                day,
            )

            return {
                "ok": True,
                "game_id": game_id,
                "player": access["player"]["player_name"],
                "role": role,
                "current_day": day_number,
                "abilities": [
                    {
                        "key": ability["key"],
                        "name": ability["name"],
                        "limit": ability["limit"],
                        "used": bool(used),
                        "blurb": sk(ability["blurb"], scenario),
                        "arg": ability.get("arg"),
                    }
                    for ability, used in rows
                ],
            }

        except HTTPException:
            raise
        except ValueError as error:
            raise HTTPException(400, str(error))
        except Exception as error:
            raise HTTPException(
                500,
                f"Could not load abilities: {type(error).__name__}: {error}",
            )


    @app.post("/api/account/games/{game_id}/abilities/use")
    def account_game_ability_use(
        game_id: str,
        body: PlayerAbilityRequest,
        authorization: Optional[str] = Header(default=None),
    ):
        access = require_started_game_player(game_id, authorization)

        try:
            from game_store import (
                load_account_game_scenario,
                read_game_json,
            )
            from abilities import (
                status_for_game,
                use_game_ability,
            )
            from game_day import day_info
            from skin import sk

            scenario = load_account_game_scenario(
                game_id,
                access["account"]["id"],
            )
            schedule = read_game_json(
                game_id,
                "master_schedule.json",
                [],
            )
            day_number = day_info(schedule)["current_day"]
            day = f"{access['game'].get('case_id')}:day{day_number}"
            key = (body.key or "").strip()

            if body.preview:
                role, rows = status_for_game(
                    scenario,
                    access["player"]["player_name"],
                    access["account"]["id"],
                    game_id,
                    day,
                )
                match = next(
                    (
                        ability for ability, _used in rows
                        if ability["key"] == key
                    ),
                    None,
                )
                if not match:
                    raise ValueError("That power is not yours.")

                return {
                    "ok": True,
                    "preview": True,
                    "reply": sk(match["blurb"], scenario),
                }

            result = use_game_ability(
                scenario,
                access["player"]["player_name"],
                access["account"]["id"],
                game_id,
                key,
                body.arg or None,
                day=day,
            )

            return {
                "ok": True,
                "preview": False,
                "reply": result.get("reply"),
                "public": result.get("public"),
            }

        except HTTPException:
            raise
        except ValueError as error:
            raise HTTPException(400, str(error))
        except Exception as error:
            raise HTTPException(
                400,
                f"Ability failed: {type(error).__name__}: {error}",
            )




    
    @app.post("/api/account/resume")
    def account_resume(
        body: AccountResumeRequest,
        authorization: Optional[str] = Header(default=None),
    ):
        account = require_account(authorization)

        from account_store import list_memberships
        from player_access import load_access, issue_token

        room_code = (body.room_code or "").strip().upper()

        if not room_code:
            raise HTTPException(400, "Enter your room code.")

        # The active roster is the authority for current game access.
        active = load_access()

        if not active:
            raise HTTPException(404, "There is no active game.")

        active_code = (active.get("case_code") or "").strip().upper()

        if room_code != active_code:
            raise HTTPException(404, "That game is not currently active.")

        # Find this account's membership for the requested game.
        memberships = list_memberships(account["id"])

        membership = next(
            (
                item for item in memberships
                if (item.get("room_code") or "").strip().upper()
                == active_code
                and item.get("status") == "active"
            ),
            None,
        )

        if not membership:
            raise HTTPException(
                403,
                "This account is not linked to that game."
            )

        # Confirm the saved character assignment still matches
        # the live roster before issuing any game access token.
        player = next(
            (
                item for item in (active.get("players") or [])
                if (item.get("name") or "").strip().casefold()
                == (membership.get("player_name") or "").strip().casefold()
            ),
            None,
        )

        if not player:
            raise HTTPException(
                403,
                "Your character is no longer on this game's roster."
            )

        if (
            player.get("role_key") != membership.get("role_key")
            or bool(player.get("is_archivist"))
            != bool(membership.get("is_archivist"))
        ):
            raise HTTPException(
                403,
                "Your saved character assignment does not match this game."
            )

        # Issue a fresh temporary game token.
        game_token = issue_token(
            player["name"],
            player["role_key"],
            active_code,
        )

        return {
            "ok": True,
            "game_token": game_token,
            "account": account,
            "player": {
                "name": player["name"],
                "role_key": player["role_key"],
                "is_archivist": bool(player.get("is_archivist")),
            },
            "case_name": active.get("case_name"),
            "case_code": active_code,
        }

    
    @app.get("/api/me/house-chat")
    def get_house_chat(
        authorization: Optional[str] = Header(default=None)
    ):
        p = require_player(authorization)

        from house_chat import list_messages

        return {
            "messages": list_messages(p["case_code"])
        }


    @app.post("/api/me/house-chat")
    def send_house_chat(
        body: HouseChatRequest,
        authorization: Optional[str] = Header(default=None)
    ):
        p = require_player(authorization)

        from house_chat import (
            post_message,
            ChatRateLimitError,
        )

        try:
            message = post_message(
                p["case_code"],
                p["name"],
                body.message,
            )

            return {
                "ok": True,
                "message": message,
            }

        except ChatRateLimitError as e:
            raise HTTPException(429, str(e))

        except ValueError as e:
            raise HTTPException(400, str(e))
    
    @app.get("/api/me/announcements")
    def get_house_announcements(
        authorization: Optional[str] = Header(default=None)
    ):
        p = require_player(authorization)

        from house_announcements import list_announcements

        return {
            "announcements": list_announcements(
                p["case_code"],
                limit=30
            )
        }


    @app.post("/api/account/join")
    def account_join(
        body: AccountJoinRequest,
        authorization: Optional[str] = Header(default=None),
    ):
        account = require_account(authorization)

        try:
            from player_access import verify_join
            from account_store import create_membership

            # Validate the room code, player name and GM-issued PIN
            # against the existing active game roster.
            joined = verify_join(
                body.room_code,
                body.name,
                body.pin,
            )

            player = joined["player"]

            # Link this permanent account to this character in this room.
            membership = create_membership(
                account_id=account["id"],
                room_code=joined["case_code"],
                player_name=player["name"],
                role_key=player["role_key"],
                is_archivist=player["is_archivist"],
            )

            return {
                "ok": True,
                "account": account,
                "membership": membership,
                "game_token": joined["token"],
                "player": player,
                "case_name": joined.get("case_name"),
                "case_code": joined.get("case_code"),
            }

        except ValueError as e:
            raise HTTPException(400, str(e))

    
    @app.post("/api/account/link-current")
    def account_link_current(
        body: AccountLinkRequest,
        authorization: Optional[str] = Header(default=None),
    ):
        """Link the current game character to the signed-in account."""

        account = require_account(authorization)

        from player_access import parse_token, load_access
        from account_store import create_membership, list_memberships

        try:
            player = parse_token(body.game_token)
        except ValueError as e:
            raise HTTPException(401, str(e))

        code = (player.get("case_code") or "").strip().upper()

        if not code:
            raise HTTPException(400, "The game token has no room code.")

        active = load_access()

        if not active:
            raise HTTPException(404, "There is no active game.")

        active_code = (active.get("case_code") or "").strip().upper()

        if code != active_code:
            raise HTTPException(403, "This character does not belong to the active game.")

        roster_player = next(
            (
                p for p in (active.get("players") or [])
                if (p.get("name") or "").strip().casefold()
                == (player.get("name") or "").strip().casefold()
            ),
            None
        )

        if not roster_player:
            raise HTTPException(403, "This character is not on the active roster.")

        if (
            roster_player.get("role_key") != player.get("role_key")
            or bool(roster_player.get("is_archivist"))
            != bool(player.get("is_archivist"))
        ):
            raise HTTPException(403, "The character assignment does not match the active roster.")

        existing = next(
            (
                m for m in list_memberships(account["id"])
                if (m.get("room_code") or "").strip().upper() == code
            ),
            None
        )

        if existing:
            same_character = (
                (existing.get("player_name") or "").strip().casefold()
                == (player.get("name") or "").strip().casefold()
                and existing.get("role_key") == player.get("role_key")
                and bool(existing.get("is_archivist"))
                == bool(player.get("is_archivist"))
            )

            if not same_character:
                raise HTTPException(
                    409,
                    "This account already has a different character in this game."
                )

            if existing.get("status") != "active":
                raise HTTPException(
                    403,
                    "This game membership is inactive. Ask the Archivist for help."
                )

            return {
                "ok": True,
                "membership": existing,
                "already": True,
            }

        try:
            membership = create_membership(
                account_id=account["id"],
                room_code=code,
                player_name=roster_player["name"],
                role_key=roster_player["role_key"],
                is_archivist=bool(roster_player.get("is_archivist")),
            )

        except ValueError as e:
            raise HTTPException(409, str(e))

        return {
            "ok": True,
            "membership": membership,
        }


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
        proto = (request.headers.get("x-forwarded-proto") or request.url.scheme or "https").split(",")[0].strip()
        host = (request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc).split(",")[0].strip()
        if host and "railway.app" in host and proto != "https":
            proto = "https"
        base = f"{proto}://{host}".rstrip("/") if host else str(request.base_url).rstrip("/")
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

    @app.get("/api/public/today")
    def public_today(authorization: Optional[str] = Header(default=None)):
        p = require_player(authorization)
        s = load_json("scenario.json") or {}
        sched = message_catalog(load_json)
        raw_sched = load_json("master_schedule.json") or []
        from game_day import day_info
        info = day_info(raw_sched)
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
            if eid not in released:
                continue
            send_at = e.get("send_at") or ""
            msg = e.get("message") or e.get("body") or ""
            title = (e.get("title") or "").strip()
            if not title:
                title = msg.strip().split("\n")[0].replace("*", "").replace("_", "").strip()[:70]
            plain = msg.replace("*", "").replace("_", "").strip()
            preview = plain
            if title and preview.upper().startswith(title.upper()):
                preview = preview[len(title):].lstrip(" —–-:|").strip()
            public.append({
                "id": eid,
                "time": send_at[11:16] if len(send_at) >= 16 else "",
                "title": title or eid,
                "preview": preview[:180],
                "text": msg.strip(),
                "released": True,
            })
        from office_hours import remaining
        from game_config import OFFICE_HOURS_QUESTIONS as OHQ
        try:
            left = remaining(p["name"])
        except Exception:
            left = OHQ
        from abilities import feed
        for u in reversed(feed(p["name"], p["case_code"])[0]):
            plain = u["text"].replace("*", "").replace("_", "")
            public.insert(0, {"id": u["id"], "time": "", "title": u["title"], "preview": plain[:180], "text": u["text"], "released": True})
        private = []
        if not p.get("is_archivist"):
            from private_feed import player_private_items
            private = player_private_items(sched, p["name"], date)
        loc = case_location_meta(s)
        from case_briefing import build_public_briefing, apply_public_override

        briefing = build_public_briefing(s, day, public)
        briefing = apply_public_override(s, briefing)
        guidance = None
        if p.get("role_key") == "killer":
            guidance = {
                1: ("Keep your cover", "Arrive as anyone would. Be curious, be helpful, and keep your account of the evening short enough to repeat."),
                2: ("Control the story", "Accounts are being compared. Stay consistent, and let others fill the silences before you do."),
                3: ("Read the room", "Suspicions are taking shape. Notice who is watching you, and who they are watching instead."),
                4: ("Protect your position", "The evidence is being challenged. Question what points your way calmly, without defending too hard."),
                5: ("Survive the final vote", "One decision remains. Hold your story, stay composed, and give the room a reason to look elsewhere."),
            }.get(day)
        return {
            "role_guidance": {"title": guidance[0], "text": guidance[1]} if guidance else None,
            "case_name": (s.get("case") or {}).get("name"),
            "case_id": loc["case_id"],
            "venue": loc["venue"],
            "location_key": loc["location_key"],
            "current_day": day,
            "date": date,
            "total_days": info["total_days"],
            "public_items": public[:12],
            "private_items": private[:20],
            "private_count": len(private),
            "case_briefing": briefing,
            "office_hours_left": 0 if p["is_archivist"] else left,
            "office_hours_max": OHQ,
            "moments_hint": "Day 3: top two suspects · Day 4: evidence challenge · Day 5: final vote" if day >= 3 else None,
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
        structured = {
            "role_key": role_key,
            "role_name": "The Killer" if is_killer else role_meta.get("name", role_key),
            "category": "killer" if is_killer else CATEGORY.get(role_key, ""),
            "is_killer": is_killer,
            "lock_id": sk(str((s.get("ids") or {}).get(role_key, "")), s),
            "oneline": sk(role_meta.get("oneline", "") or "", s),
            "objective": sk(role_meta.get("objective", "") or "", s),
            "knows": clean_bullets(clue_bullets) or ["Nothing beyond what you saw."],
            "did": clean_bullets(tl),
            "secret": [sk(raw_secret, s)] if raw_secret else clean_bullets(secret_bullets),
            "abilities": [sk(str(x).lstrip("•").strip(), s) for x in ab_lines],
            "archivist_note": arch_note,
            "scoring": scoring,
        }
        return {
            "name": p["name"],
            "role_key": role_key,
            "role_name": structured["role_name"],
            "category": structured.get("category"),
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
            "is_killer": is_killer,
        }

    
    @app.get("/api/me/evidence-notes")
    def get_evidence_notes(
        authorization: Optional[str] = Header(default=None)
    ):
        p = require_player(authorization)
        from paths import data_file
        import json

        path = data_file("player_evidence_notes.json")

        if not path.exists():
            return {"notes": {}}

        try:
            all_notes = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            all_notes = {}

        return {
            "notes": all_notes.get(p["name"], {})
        }

    @app.post("/api/me/evidence-notes")
    def save_evidence_notes(
        body: PlayerEvidenceNoteRequest,
        authorization: Optional[str] = Header(default=None)
    ):
        p = require_player(authorization)
        from paths import data_file
        import json

        if body.status not in (
            "unmarked", "trusted", "uncertain", "disputed"
        ):
            raise HTTPException(400, "Invalid evidence assessment")

        path = data_file("player_evidence_notes.json")

        try:
            all_notes = (
                json.loads(path.read_text(encoding="utf-8"))
                if path.exists() else {}
            )
        except (ValueError, OSError):
            all_notes = {}

        player_notes = all_notes.setdefault(p["name"], {})

        player_notes[body.evidence_key] = {
            "status": body.status,
            "note": body.note[:2000]
        }

        path.write_text(
            json.dumps(all_notes, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )

        return {"ok": True}
    @app.get("/api/account/games/{game_id}/dossier")
    def account_game_dossier(
        game_id: str,
        authorization: Optional[str] = Header(default=None),
    ):
        access = require_started_game_player(
            game_id,
            authorization,
        )

        from game_store import read_game_json
        from abilities import ability_lines
        from dossiers import (
            SCORE_KILLER,
            SCORE_LINE,
            render_dossier,
            role_parts,
            secret_text,
        )
        from roles import CATEGORY, ROLE
        from skin import sk

        player = access["player"]
        role_key = player["role_key"]
        is_killer = bool(player.get("is_killer"))

        scenario = read_game_json(
            game_id,
            "scenario.json",
            {},
        )

        role_meta = ROLE.get(role_key, {})
        timeline, secret_bullets, clue_bullets = role_parts(
            role_key,
            scenario,
        )

        try:
            raw_secret = secret_text(role_key, scenario)
        except Exception:
            raw_secret = ""

        try:
            abilities = ability_lines(role_key) or []
        except Exception:
            abilities = []

        def clean_bullets(items):
            return [
                sk(item.lstrip("•").strip(), scenario)
                for item in (items or [])
                if item and item.strip()
            ]

        score_raw = (
            SCORE_KILLER if role_key == "killer" else SCORE_LINE
        ).replace("*HOW YOU SCORE:*", "").strip()

        scoring = []

        for chunk in score_raw.split("|"):
            item = chunk.strip().rstrip(".")
            if not item:
                continue

            parts = item.split(" ", 1)

            if len(parts) == 2 and parts[0].startswith(("+", "-")):
                scoring.append({
                    "pts": parts[0],
                    "label": parts[1].strip(),
                })
            else:
                scoring.append({
                    "pts": "PTS",
                    "label": item,
                })

        archivist_name = (
            (scenario.get("archivist") or {}).get("name")
            or "The Archivist"
        )

        archivist_note = sk(
            f"{archivist_name} (the Archivist) holds the full file "
            "but may be loyal, corrupt, chaotic, self-interested or "
            "vengeful. Treat their word as testimony, not evidence.",
            scenario,
        )

        structured = {
            "role_key": role_key,
            "role_name": (
                "The Killer"
                if is_killer
                else role_meta.get("name", role_key)
            ),
            "category": (
                "killer"
                if is_killer
                else CATEGORY.get(role_key, "")
            ),
            "is_killer": is_killer,
            "lock_id": player.get("smart_lock_id"),
            "oneline": sk(role_meta.get("oneline", "") or "", scenario),
            "objective": sk(role_meta.get("objective", "") or "", scenario),
            "knows": clean_bullets(clue_bullets)
                or ["Nothing beyond what you saw."],
            "did": clean_bullets(timeline),
            "secret": (
                [sk(raw_secret, scenario)]
                if raw_secret
                else clean_bullets(secret_bullets)
            ),
            "abilities": [
                sk(str(item).lstrip("•").strip(), scenario)
                for item in abilities
            ],
            "archivist_note": archivist_note,
            "scoring": scoring,
        }

        return {
            "ok": True,
            "game_id": game_id,
            "name": player["player_name"],
            "role_key": role_key,
            "role_name": structured["role_name"],
            "category": structured["category"],
            "is_killer": is_killer,
            "text": player["dossier"],
            "oneline": structured["oneline"],
            "objective": structured["objective"],
            "knows": structured["knows"],
            "did": structured["did"],
            "secret": structured["secret"],
            "abilities": structured["abilities"],
            "archivist_note": structured["archivist_note"],
            "scoring": structured["scoring"],
            "dossier": structured,
        }

    @app.get("/api/account/games/{game_id}/today")
    def account_game_today(
        game_id: str,
        authorization: Optional[str] = Header(default=None),
    ):
        access = require_started_game_player(
            game_id,
            authorization,
        )

        from game_store import read_game_json
        from game_day import day_info
        from case_briefing import (
            build_public_briefing,
            apply_public_override,
        )
        from account_store import list_game_public_releases

        scenario = read_game_json(
            game_id,
            "scenario.json",
            {},
        )
        schedule = read_game_json(
            game_id,
            "master_schedule.json",
            [],
        )

        if not isinstance(scenario, dict) or not isinstance(schedule, list):
            raise HTTPException(
                409,
                "This game's Today data is not ready.",
            )

        info = day_info(schedule)
        day = info["current_day"]

        try:
            releases = list_game_public_releases(game_id)
        except ValueError as error:
            raise HTTPException(409, str(error))

        public = []

        for item in releases:
            payload = item.get("payload") or {}
            message = (
                payload.get("message")
                or payload.get("body")
                or ""
            )
            title = (payload.get("title") or "").strip()

            if not title:
                title = message.strip().split("\n")[0][:70]

            plain = message.replace("*", "").replace("_", "").strip()
            preview = plain

            if title and preview.upper().startswith(title.upper()):
                preview = preview[len(title):].lstrip(" —–-:|").strip()

            send_at = item.get("send_at") or ""

            public.append({
                "id": item.get("schedule_id"),
                "time": send_at[11:16] if len(send_at) >= 16 else "",
                "title": title or "House announcement",
                "preview": preview[:180],
                "text": message.strip(),
                "released": True,
            })

        public.reverse()
        from abilities import feed_game

        try:
            ability_public, ability_private = feed_game(
                game_id,
                access["account"]["id"],
                access["player"]["player_name"],
            )
        except ValueError as error:
            raise HTTPException(409, str(error))

        for item in ability_public:
            message = item.get("text") or ""
            public.insert(0, {
                "id": item["id"],
                "time": "",
                "title": item.get("title") or "Case update",
                "preview": message[:180],
                "text": message,
                "released": True,
            })

        location = case_location_meta(scenario)
        briefing = build_public_briefing(
            scenario,
            day,
            public,
        )
        briefing = apply_public_override(
            scenario,
            briefing,
        )

        guidance = None
        if access["player"].get("is_killer"):
            guidance = {
                1: (
                    "Keep your cover",
                    "Arrive as anyone would. Be curious, be helpful, and keep your account of the evening short enough to repeat.",
                ),
                2: (
                    "Control the story",
                    "Accounts are being compared. Stay consistent, and let others fill the silences before you do.",
                ),
                3: (
                    "Read the room",
                    "Suspicions are taking shape. Notice who is watching you, and who they are watching instead.",
                ),
                4: (
                    "Protect your position",
                    "The evidence is being challenged. Question what points your way calmly, without defending too hard.",
                ),
                5: (
                    "Survive the final vote",
                    "One decision remains. Hold your story, stay composed, and give the room a reason to look elsewhere.",
                ),
            }.get(day)

        return {
            "game_id": game_id,
            "role_guidance": (
                {"title": guidance[0], "text": guidance[1]}
                if guidance else None
            ),
            "case_name": (scenario.get("case") or {}).get("name"),
            "case_id": location["case_id"],
            "venue": location["venue"],
            "location_key": location["location_key"],
            "current_day": day,
            "date": info["date"],
            "total_days": info["total_days"],
            "public_items": public[:12],
            "private_items": [
                {
                    "id": item["id"],
                    "day": item["day"],
                    "title": item["title"],
                    "preview": item["text"][:180],
                    "text": item["text"],
                }
                for item in ability_private
            ],
            "private_count": len(ability_private),
            "case_briefing": briefing,
            "moments_hint": (
                "Day 3: top two suspects · Day 4: evidence challenge · Day 5: final vote"
                if day >= 3 else None
            ),
        }

    
    @app.get("/api/account/games/{game_id}/public-evidence")
    def account_game_public_evidence(
        game_id: str,
        authorization: Optional[str] = Header(default=None),
    ):
        require_started_game_player(game_id, authorization)

        from game_store import read_game_json
        from game_day import day_info
        from skin import sk
        from evidence_images import resolve_evidence_image

        scenario = read_game_json(
            game_id,
            "scenario.json",
            {},
        )
        schedule = read_game_json(
            game_id,
            "master_schedule.json",
            [],
        )

        if not isinstance(scenario, dict) or not isinstance(schedule, list):
            raise HTTPException(
                409,
                "This game's evidence files are not ready.",
            )

        day = day_info(schedule)["current_day"]

        safe_rel = {
            "reliable": "solid",
            "ambiguous": "unclear",
        }

        evidence = []

        for item in scenario.get("evidence", []):
            evidence_day = int(item.get("day") or 99)

            if evidence_day > day:
                continue

            reliability = (
                item.get("reliability") or ""
            ).lower().strip()

            title = sk(item.get("title") or "", scenario)
            text = sk(item.get("text") or "", scenario)

            evidence_key = str(item.get("no") or "")
            clue = str(item.get("key") or "")
            kind = _evidence_kind(title, text)

            evidence.append({
                "key": evidence_key,
                "no": item.get("no"),
                "day": evidence_day,
                "title": title,
                "reliability": safe_rel.get(reliability),
                "text": text,
                "clue": clue,
                "display_kind": kind,
                "image": resolve_evidence_image(
                    clue,
                    kind,
                    item.get("image"),
                ),
                "source": "house",
            })

        return {
            "ok": True,
            "game_id": game_id,
            "day": day,
            "evidence": evidence,
        }

    @app.get("/api/account/games/{game_id}/evidence-notes")
    def account_game_evidence_notes(
        game_id: str,
        authorization: Optional[str] = Header(default=None),
    ):
        access = require_started_game_player(
            game_id,
            authorization,
        )

        from account_store import list_game_evidence_notes

        try:
            notes = list_game_evidence_notes(
                game_id,
                access["account"]["id"],
            )
        except ValueError as error:
            raise HTTPException(409, str(error))

        return {
            "ok": True,
            "game_id": game_id,
            "notes": notes,
        }


    @app.post("/api/account/games/{game_id}/evidence-notes")
    def account_save_game_evidence_note(
        game_id: str,
        body: PlayerEvidenceNoteRequest,
        authorization: Optional[str] = Header(default=None),
    ):
        access = require_started_game_player(
            game_id,
            authorization,
        )

        from account_store import save_game_evidence_note

        try:
            result = save_game_evidence_note(
                game_id,
                access["account"]["id"],
                body.evidence_key,
                body.status,
                body.note,
            )
        except ValueError as error:
            raise HTTPException(400, str(error))

        return {
            "ok": True,
            "game_id": game_id,
            **result,
        }

    @app.get("/api/account/games/{game_id}/notebook")
    def account_game_notebook(
        game_id: str,
        authorization: Optional[str] = Header(default=None),
    ):
        access = require_started_game_player(
            game_id,
            authorization,
        )

        from account_store import list_game_notebook_notes

        try:
            notes = list_game_notebook_notes(
                game_id,
                access["account"]["id"],
            )
        except ValueError as error:
            raise HTTPException(409, str(error))

        return {
            "ok": True,
            "game_id": game_id,
            "notes": notes,
        }


    @app.post("/api/account/games/{game_id}/notebook")
    def account_save_game_notebook(
        game_id: str,
        body: PlayerNotebookRequest,
        authorization: Optional[str] = Header(default=None),
    ):
        access = require_started_game_player(
            game_id,
            authorization,
        )

        from account_store import save_game_notebook_notes

        try:
            result = save_game_notebook_notes(
                game_id,
                access["account"]["id"],
                body.notes,
            )
        except ValueError as error:
            raise HTTPException(400, str(error))

        return {
            "ok": True,
            "game_id": game_id,
            **result,
        }

    @app.get("/api/account/games/{game_id}/releases")
    def account_game_releases(
        game_id: str,
        authorization: Optional[str] = Header(default=None),
    ):
        access = require_started_game_player(
            game_id,
            authorization,
        )

        from account_store import (
            list_game_public_releases,
            list_game_private_releases,
        )

        try:
            public = list_game_public_releases(game_id)
            private = list_game_private_releases(
                game_id,
                access["account"]["id"],
            )
            
        except ValueError as error:
            raise HTTPException(409, str(error))

        return {
            "ok": True,
            "game_id": game_id,
            "public": public,
            "private": private,
        }

    @app.get("/api/account/games/{game_id}/house-chat")
    def account_game_house_chat_get(
        game_id: str,
        authorization: Optional[str] = Header(default=None),
    ):
        access = require_started_game_player(
            game_id,
            authorization,
        )

        from account_store import list_game_house_chat

        try:
            messages = list_game_house_chat(
                game_id,
                access["account"]["id"],
            )
        except ValueError as error:
            raise HTTPException(409, str(error))

        return {
            "ok": True,
            "game_id": game_id,
            "messages": messages,
        }

    @app.post("/api/account/games/{game_id}/house-chat")
    def account_game_house_chat_post(
        game_id: str,
        body: HouseChatRequest,
        authorization: Optional[str] = Header(default=None),
    ):
        access = require_started_game_player(
            game_id,
            authorization,
        )

        from account_store import (
            post_game_house_chat,
            GameChatRateLimitError,
        )

        try:
            message = post_game_house_chat(
                game_id,
                access["account"]["id"],
                access["player"]["player_name"],
                body.message,
            )
        except GameChatRateLimitError as error:
            raise HTTPException(429, str(error))
        except ValueError as error:
            raise HTTPException(400, str(error))

        return {
            "ok": True,
            "game_id": game_id,
            "message": message,
        }

    @app.get("/api/account/games/{game_id}/announcements")
    def account_game_announcements(
        game_id: str,
        authorization: Optional[str] = Header(default=None),
    ):
        require_started_game_player(
            game_id,
            authorization,
        )

        from account_store import list_game_announcements

        try:
            announcements = list_game_announcements(
                game_id,
                limit=30,
            )
        except ValueError as error:
            raise HTTPException(409, str(error))

        return {
            "ok": True,
            "game_id": game_id,
            "announcements": announcements,
        }

    
    @app.get("/api/account/games/{game_id}/final-vote")
    def account_game_final_vote_get(
        game_id: str,
        authorization: Optional[str] = Header(default=None),
    ):
        access = require_started_game_player(game_id, authorization)

        from account_store import get_game_final_vote_status
        from game_store import read_game_json

        scenario = read_game_json(game_id, "scenario.json", {})
        if not isinstance(scenario, dict):
            raise HTTPException(409, "Game scenario is unavailable.")

        player = access["player"]
        role = player["role_key"]
        status = get_game_final_vote_status(
            game_id,
            access["account"]["id"],
        )

        submission = status.get("payload") or {
            "vote": "",
            "exposed": [],
            "mentions_bonus": False,
            "rumour_influenced": False,
            "treated_plant_as_real": False,
            "lookout_path": None,
            "choice": None,
        }

        return {
            "ok": True,
            "player": player["player_name"],
            "role": role,
            "needs_lookout_path": role == "lookout",
            "bonus_text": __import__("skin").sk((scenario.get("bonus") or {}).get("text", ""), scenario),
            "majority": scenario.get("majority"),
            "voters": scenario.get("voters"),
            "cast": [
                item.get("name")
                for role_key, item in (scenario.get("players") or {}).items()
                if role_key != (scenario.get("archivist") or {}).get("role")
                and isinstance(item, dict)
                and item.get("name")
            ],
            "submission": submission,
            "submitted": status["submitted"],
            "opened": status["opened"],
            "locked": status["locked"],
            "receipt": (
                "Ballot sealed as " + submission["vote"]
                if status["submitted"] and submission.get("vote")
                else None
            ),
        }

    
    @app.get("/api/account/games/{game_id}/moments")
    def account_game_moments(
        game_id: str,
        authorization: Optional[str] = Header(default=None),
    ):
        access = require_started_game_player(game_id, authorization)

        from account_store import get_game_soft_pressure_state
        from game_store import read_game_json

        try:
            state = get_game_soft_pressure_state(game_id)
        except ValueError as error:
            raise HTTPException(409, str(error))

        scenario = read_game_json(game_id, "scenario.json", {})
        if not isinstance(scenario, dict):
            raise HTTPException(409, "Game scenario is unavailable.")

        players = scenario.get("players")
        if not isinstance(players, dict):
            raise HTTPException(409, "Game cast is unavailable.")

        archivist_role = (scenario.get("archivist") or {}).get("role")

        cast = [
            item["name"]
            for role, item in players.items()
            if role != archivist_role
            and isinstance(item, dict)
            and isinstance(item.get("name"), str)
            and item["name"].strip()
        ]

        evidence_items = scenario.get("evidence")
        if not isinstance(evidence_items, list):
            raise HTTPException(409, "Game evidence is unavailable.")

        evidence = []
        for item in evidence_items:
            if not isinstance(item, dict):
                continue

            number = item.get("no")
            day = item.get("day", 99)
            title = item.get("title")

            if (
                isinstance(number, int)
                and not isinstance(number, bool)
                and isinstance(day, int)
                and not isinstance(day, bool)
                and day <= 4
                and isinstance(title, str)
                and title.strip()
            ):
                evidence.append({
                    "no": number,
                    "day": day,
                    "title": title,
                })

        name = access["player"]["player_name"]

        return {
            "ok": True,
            "game_id": game_id,
            "player": name,
            "role_key": access["player"]["role_key"],
            "cast": cast,
            "evidence": evidence,
            "suspects": state["suspects"].get(name),
            "challenge": state["challenge"].get(name),
            "locks": state["locks"],
            "commitments": state["commitments"].get(name, {}),
        }



    @app.post("/api/account/games/{game_id}/suspects")
    def account_game_suspects(
        game_id: str,
        body: PlayerSuspectsRequest,
        authorization: Optional[str] = Header(default=None),
    ):
        access = require_started_game_player(game_id, authorization)

        from account_store import update_game_soft_pressure_state
        from game_store import read_game_json

        scenario = read_game_json(game_id, "scenario.json", {})
        players = scenario.get("players") if isinstance(scenario, dict) else {}

        cast = {
            item["name"].casefold(): item["name"]
            for item in (players or {}).values()
            if isinstance(item, dict) and item.get("name")
        }

        name = access["player"]["player_name"]
        a = cast.get((body.suspect_a or "").strip().casefold())
        b = cast.get((body.suspect_b or "").strip().casefold())

        if not a or not b or a == b:
            raise HTTPException(400, "Choose two different players on the cast.")

        if a == name or b == name:
            raise HTTPException(400, "You cannot name yourself as a suspect.")

        try:
            result = update_game_soft_pressure_state(
                game_id,
                "suspects",
                name,
                [a, b],
            )
        except ValueError as error:
            raise HTTPException(400, str(error))

        return {"ok": True, "state": result["state"]}


    @app.post("/api/account/games/{game_id}/challenge")
    def account_game_challenge(
        game_id: str,
        body: PlayerChallengeRequest,
        authorization: Optional[str] = Header(default=None),
    ):
        access = require_started_game_player(game_id, authorization)

        from account_store import update_game_soft_pressure_state
        from game_store import read_game_json

        scenario = read_game_json(game_id, "scenario.json", {})
        evidence = scenario.get("evidence") if isinstance(scenario, dict) else None

        if not isinstance(evidence, list):
            raise HTTPException(409, "Game evidence is unavailable.")

        valid_numbers = set()

        for item in evidence:
            if not isinstance(item, dict):
                continue

            number = item.get("no")
            day = item.get("day", 99)

            if (
                isinstance(number, int)
                and not isinstance(number, bool)
                and isinstance(day, int)
                and not isinstance(day, bool)
                and day <= 4
            ):
                valid_numbers.add(number)

        if body.evidence_no not in valid_numbers:
            raise HTTPException(400, "Choose a valid public evidence number from Day 1–4.")

        name = access["player"]["player_name"]

        try:
            result = update_game_soft_pressure_state(
                game_id,
                "challenge",
                name,
                body.evidence_no,
            )
        except ValueError as error:
            raise HTTPException(400, str(error))

        return {"ok": True, "state": result["state"]}


    @app.post("/api/account/games/{game_id}/commitment")
    def account_game_commitment(
        game_id: str,
        body: AccountGameCommitmentRequest,
        authorization: Optional[str] = Header(default=None),
    ):
        access = require_started_game_player(game_id, authorization)

        from account_store import update_game_soft_pressure_state

        name = access["player"]["player_name"]
        role = access["player"]["role_key"]
        key = (body.key or "").strip().lower()
        value = (body.value or "").strip().lower()

        if key not in ("lookout_path", "double_dealer"):
            raise HTTPException(400, "Unknown private commitment.")

        if key == "lookout_path" and value not in ("private", "shared"):
            raise HTTPException(400, "Lookout path must be private or shared.")

        if key == "double_dealer" and value not in ("a", "b"):
            raise HTTPException(400, "Double-Dealer choice must be A or B.")

        if key == "lookout_path" and role != "lookout":
            raise HTTPException(403, "Only the Lookout can make this choice.")

        if key == "double_dealer" and role != "double_dealer":
            raise HTTPException(403, "Only the Double-Dealer can make this choice.")

        try:
            result = update_game_soft_pressure_state(
                game_id,
                "commitments",
                name,
                {key: value},
            )
        except ValueError as error:
            raise HTTPException(400, str(error))

        return {"ok": True, "state": result["state"]}

    @app.post("/api/account/games/{game_id}/final-vote")
    def account_game_final_vote_post(
        game_id: str,
        body: AccountGameFinalVoteRequest,
        authorization: Optional[str] = Header(default=None),
    ):
        access = require_started_game_player(game_id, authorization)

        from account_store import save_game_final_vote
        from game_store import read_game_json

        scenario = read_game_json(game_id, "scenario.json", {})
        if not isinstance(scenario, dict):
            raise HTTPException(409, "Game scenario is unavailable.")

        players = scenario.get("players") or {}
        archivist_role = (scenario.get("archivist") or {}).get("role")
        voters = [
            item.get("name")
            for role, item in players.items()
            if role != archivist_role
            and isinstance(item, dict)
            and item.get("name")
        ]

        player = access["player"]
        player_name = player["player_name"]
        role = player["role_key"]

        if player_name not in voters:
            raise HTTPException(409, "Your character is not on the voting cast.")

        vote_lookup = {name.casefold(): name for name in voters}
        vote_input = (body.vote or "").strip()
        vote = vote_lookup.get(vote_input.casefold(), "") if vote_input else ""

        if vote_input and not vote:
            raise HTTPException(400, "Vote for a player on the cast.")

        if vote == player_name:
            raise HTTPException(400, "You cannot vote for yourself.")

        exposed = []
        for name in body.exposed:
            clean = (name or "").strip()
            if not clean:
                continue
            match = vote_lookup.get(clean.casefold())
            if match and match != player_name and match not in exposed:
                exposed.append(match)

        lookout_path = None
        if body.lookout_path is not None:
            if role != "lookout":
                raise HTTPException(
                    400,
                    "Only the Lookout can submit a Lookout path.",
                )

            lookout_path = body.lookout_path.strip().lower()
            if lookout_path not in ("private", "shared"):
                raise HTTPException(400, "Lookout path must be PRIVATE or SHARED.")

        choice = None
        if body.choice is not None:
            if role != "double_dealer":
                raise HTTPException(
                    400,
                    "Only the Double Dealer can submit this choice.",
                )

            choice = body.choice.strip().upper()
            if choice not in ("A", "B"):
                raise HTTPException(
                    400,
                    "Double Dealer choice must be A or B.",
                )

        payload = {
            "vote": vote,
            "exposed": exposed,
            "mentions_bonus": bool(body.mentions_bonus),
            "rumour_influenced": bool(body.rumour_influenced),
            "treated_plant_as_real": bool(body.treated_plant_as_real),
            "lookout_path": lookout_path,
            "choice": choice,
        }

        try:
            result = save_game_final_vote(
                game_id,
                access["account"]["id"],
                player_name,
                payload,
            )
        except ValueError as error:
            raise HTTPException(400, str(error))

        return {
            "ok": True,
            "player": player_name,
            "submission": payload,
            "submitted_at": result["submitted_at"],
            "locked": False,
        }

    @app.get("/api/gm/upcoming-games/{game_id}/final-score-state")
    def gm_get_game_final_score_state(game_id: str):
        from account_store import get_game_final_score_state

        try:
            return get_game_final_score_state(game_id)
        except ValueError as error:
            raise HTTPException(409, str(error))


    @app.put("/api/gm/upcoming-games/{game_id}/final-score-state")
    def gm_save_game_final_score_state(
        game_id: str,
        body: AccountGameFinalScoreStateRequest,
    ):
        from account_store import (
            save_game_final_score_state,
        )
        from game_store import load_archivist_game_record

        try:
            record = load_archivist_game_record(game_id)

            valid_names = {
                item["player_name"]
                for item in record["roster"]
                if item.get("player_name")
            }

            overrides = body.overrides or {}

            if not isinstance(overrides, dict):
                raise HTTPException(400, "Overrides must be an object.")

            if any(name not in valid_names for name in overrides):
                raise HTTPException(
                    400,
                    "An override refers to an unknown player.",
                )

            return save_game_final_score_state(
                game_id,
                body.group or {},
                overrides,
            )

        except HTTPException:
            raise
        except ValueError as error:
            raise HTTPException(409, str(error))

    @app.get("/api/gm/upcoming-games/{game_id}/final-score-preview")
    def gm_preview_game_final_scores(game_id: str):
        from game_scoring import calculate_game_final_scores

        try:
            return calculate_game_final_scores(game_id)
        except ValueError as error:
            raise HTTPException(409, str(error))



    @app.get("/api/public/evidence")
    def public_evidence(authorization: Optional[str] = Header(default=None)):
        p = require_player(authorization)
        s = require_scenario()
        sched = load_json("master_schedule.json") or []

        from game_day import day_info
        from skin import sk

        day = day_info(sched)["current_day"]

        safe_rel = {
            "reliable": "solid",
            "ambiguous": "unclear"
        }

        from evidence_images import resolve_evidence_image, secret_image

        out = []

        # Public house evidence
        for e in s.get("evidence", []):
            eday = int(e.get("day") or 99)

            if eday > day:
                continue

            rel = (e.get("reliability") or "").lower().strip()
            title = sk(e.get("title") or "", s)
            text = sk(e.get("text", ""), s)

            evidence_key = str(e.get("no") or "")
            clue = str(e.get("key") or "")
            kind = _evidence_kind(title, text)

            out.append({
                "key": evidence_key,
                "no": e.get("no"),
                "day": eday,
                "title": title,
                "reliability": safe_rel.get(rel),
                "text": text,
                "clue": clue,
                "display_kind": kind,
                "image": resolve_evidence_image(clue, kind, e.get("image")),
                "source": "house",
            })

        # Add private drops and player discoveries.
        try:
            from game_day import day_info as _di
            info = _di(sched)
            release_date = info.get("date")
            current_day = info.get("current_day") or day
        except Exception:
            release_date = None
            current_day = day

        if not p.get("is_archivist"):
            try:
                from private_feed import player_private_items

                items = player_private_items(
                    message_catalog(load_json),
                    p.get("name"),
                    release_date
                ) or []

                for item in items:
                    # The role sheet lives on My story, not the evidence board.
                    if str(item.get("id") or "").startswith("priv_dossier_") or (item.get("kind") or "") == "dossier":
                        continue
                    out.append({
                        "no": None,
                        "day": current_day,
                        "title": item.get("title") or "Sealed note",
                        "reliability": "private",
                        "text": (
                            item.get("body")
                            or item.get("preview")
                            or ""
                        ).strip(),
                        "display_kind": "note",
                        "source": "private",
                        "id": item.get("id"),
                        "image": secret_image(),  # sealed cover if added; else UI stamps TOP SECRET
                        "classified": True,
                    })

            except Exception:
                pass

            try:
                from ability_finds import list_player_finds

                for item in list_player_finds(p.get("name") or "") or []:
                    item_text = (item.get("text") or "").strip()

                    if not item_text:
                        continue

                    out.append({
                        "no": None,
                        "day": item.get("day") or current_day,
                        "title": item.get("title") or "Find",
                        "reliability": "find",
                        "text": item_text,
                        "display_kind": _evidence_kind(
                            item.get("title") or "",
                            item_text
                        ),
                        "source": "find",
                        "id": item.get("id"),
                        "image": item.get("image") or resolve_evidence_image("", "note"),
                    })

            except Exception:
                pass

        from abilities import feed
        _, mine, planted = feed(p["name"], p["case_code"])
        for u in planted:
            out.append({**u, "key": u["id"], "no": None, "display_kind": "object", "source": "house",
                        "image": resolve_evidence_image("", "object")})
        for u in mine:
            out.append({**u, "no": None, "display_kind": "note", "source": "private", "reliability": "private",
                        "image": secret_image(), "classified": True})

        out.sort(
            key=lambda x: (
                x.get("day") or 0,
                x.get("no") or 0
            )
        )

        return out


    @app.get("/api/me/players")
    def me_players(authorization: Optional[str] = Header(default=None)):
        p = require_player(authorization)
        s = require_scenario()
        from soft_pressure import humans
        names = humans(s)
        return {"players": names}

    @app.get("/api/me/abilities")
    def me_abilities(authorization: Optional[str] = Header(default=None)):
        try:
            p = require_player(authorization)
            s = require_scenario()
        except HTTPException:
            raise
        except Exception as e:
            return {"player": None, "role": None, "abilities": [], "message": str(e)}
        try:
            from abilities import status_for
            from skin import sk
            from game_day import day_info
            n = day_info(load_json("master_schedule.json") or [])["current_day"]
            role, rows = status_for(s, p["name"], f"{p['case_code']}:day{n}")
            return {
                "player": p["name"],
                "role": role,
                "abilities": [
                    {
                        "key": ab["key"],
                        "name": ab["name"],
                        "limit": ab["limit"],
                        "used": bool(used),
                        "blurb": sk(ab["blurb"], s),
                        "arg": ab.get("arg"),
                    }
                    for ab, used in rows
                ],
            }
        except ValueError as e:
            return {"player": p["name"], "role": None, "abilities": [], "message": str(e)}
        except Exception as e:
            return {"player": p.get("name"), "role": None, "abilities": [], "message": f"{type(e).__name__}: {e}"}

    @app.post("/api/me/abilities/use")
    def me_ability_use(body: PlayerAbilityRequest, authorization: Optional[str] = Header(default=None)):
        try:
            p = require_player(authorization)
            s = require_scenario()
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Auth/scenario: {e}")
        try:
            from abilities import use_ability, status_for
            from game_day import day_info
            from skin import sk
            n = day_info(load_json("master_schedule.json") or [])["current_day"]
            day = f"{p['case_code']}:day{n}"
            key = (body.key or "").strip()
            if body.preview:
                # Never run the power for a preview: that would reveal the answer for free.
                _, rows = status_for(s, p["name"], day)
                ab = next((a for a, _used in rows if a["key"] == key), None)
                if not ab:
                    raise ValueError("That power is not yours.")
                return {"ok": True, "preview": True, "reply": sk(ab["blurb"], s)}
            result = use_ability(
                s,
                p["name"],
                key,
                (body.arg or None),
                day=day,
            )
            return {"ok": True, "preview": False, "reply": result.get("reply"), "public": result.get("public")}
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except HTTPException:
            raise
        except Exception as e:
            import traceback
            traceback.print_exc()
            raise HTTPException(status_code=400, detail=f"Ability failed: {type(e).__name__}: {e}")

    @app.get("/api/me/office-hours")
    def me_office_hours_get(authorization: Optional[str] = Header(default=None)):
        p = require_player(authorization)
        from office_hours import remaining, player_history
        from game_config import OFFICE_HOURS_QUESTIONS as OHQ
        try:
            left = remaining(p["name"])
        except Exception:
            left = OHQ
        hist = []
        try:
            hist = player_history(p["name"])
        except Exception:
            hist = []
        return {
            "remaining": left,
            "max": OHQ,
            "history": hist,
        }

    @app.post("/api/me/office-hours")
    def me_office_hours_post(body: OfficeHoursRequest, authorization: Optional[str] = Header(default=None)):
        p = require_player(authorization)
        s = require_scenario()
        from office_hours import ask_question
        try:
            return ask_question(p["name"], body.question, scenario=s)
        except ValueError as e:
            raise HTTPException(400, str(e))

    @app.get("/api/me/moments")
    def me_moments(authorization: Optional[str] = Header(default=None)):
        p = require_player(authorization)
        s = require_scenario()
        from soft_pressure import moment_status
        return moment_status(s, p["name"])

    @app.post("/api/me/suspects")
    def me_suspects(body: PlayerSuspectsRequest, authorization: Optional[str] = Header(default=None)):
        p = require_player(authorization)
        s = require_scenario()
        from soft_pressure import record_suspects
        try:
            msg = record_suspects(s, p["name"], body.suspect_a, body.suspect_b)
            return {"ok": True, "message": msg}
        except ValueError as e:
            raise HTTPException(400, str(e))

    @app.post("/api/me/challenge")
    def me_challenge(body: PlayerChallengeRequest, authorization: Optional[str] = Header(default=None)):
        p = require_player(authorization)
        s = require_scenario()
        from soft_pressure import record_challenge
        try:
            msg = record_challenge(s, p["name"], body.evidence_no)
            return {"ok": True, "message": msg}
        except ValueError as e:
            raise HTTPException(400, str(e))

    @app.get("/api/me/final-vote")
    def me_final_vote_get(authorization: Optional[str] = Header(default=None)):
        p = require_player(authorization)
        s = require_scenario()
        try:
            from score import player_final_status
            return player_final_status(s, p["name"])
        except Exception as e:
            return {"submitted": False, "locked": False, "message": str(e)}

    @app.post("/api/me/final-vote")
    def me_final_vote_post(body: FinalVoteRequest, authorization: Optional[str] = Header(default=None)):
        p = require_player(authorization)
        s = require_scenario()
        from score import submit_player_final
        try:
            return submit_player_final(
                s,
                p["name"],
                vote=body.vote,
                exposed=body.exposed,
                mentions_bonus=body.mentions_bonus,
                rumour_influenced=body.rumour_influenced,
                treated_plant_as_real=body.treated_plant_as_real,
                lookout_path=body.lookout_path,
            )
        except ValueError as e:
            raise HTTPException(400, str(e))
