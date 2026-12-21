"""
The Lock-In — FastAPI layer
Serves API + Archivist Companion + Player app.

  uvicorn api.main:app --reload --port 8000
"""

from __future__ import annotations

import json
import asyncio
import os
import sqlite3
import sys
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
import hashlib
import hmac
import time
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from paths import DATA, ensure_data_dir
ensure_data_dir()
os.chdir(str(DATA))

# Initialise permanent player account storage.
from account_store import init_db
init_db()

WEB = ROOT / "web"

app = FastAPI(
    title="The Lock-In API",
    description="API + Archivist Companion + Player app for The Lock-In",
    version="0.8.0",
)
_scheduler_task = None


async def scheduled_release_worker():
    from scheduled_releases import process_due_releases
    print("Scheduled release worker started.")

    while True:
        try:
            result = await asyncio.to_thread(
                process_due_releases
            )

            if result["released"]:
                print(
                    f"Scheduled releases: "
                    f"{result['released']} released."
                )

        except Exception as error:
            print(f"Scheduled release worker error: {error}")

        await asyncio.sleep(30)


@app.on_event("startup")
async def start_scheduled_release_worker():
    global _scheduler_task

    if _scheduler_task is None or _scheduler_task.done():
        _scheduler_task = asyncio.create_task(
            scheduled_release_worker()
        )


@app.on_event("shutdown")
async def stop_scheduled_release_worker():
    global _scheduler_task

    if _scheduler_task is not None:
        _scheduler_task.cancel()
        _scheduler_task = None


# =========================================================
# GM AUTHENTICATION — THE LOCK-IN
# =========================================================

class GMLoginRequest(BaseModel):
    password: str

class OwnerLoginRequest(BaseModel):
    email: str
    password: str


class OwnerPasswordChangeRequest(BaseModel):
    password_change_token: str
    new_password: str


OWNER_SESSION_COOKIE = "lockin_owner_session"
OWNER_SESSION_SECONDS = 60 * 60 * 24 * 30


GM_SESSION_COOKIE = "lockin_gm_session"
GM_SESSION_SECONDS = 60 * 60 * 12


def gm_session_secret():
    return os.environ.get("GM_SESSION_SECRET", "").strip().encode("utf-8")


def make_gm_session():
    secret = gm_session_secret()

    if not secret:
        raise HTTPException(
            status_code=503,
            detail="GM session secret is not configured."
        )

    expires = int(time.time()) + GM_SESSION_SECONDS
    payload = str(expires)

    signature = hmac.new(
        secret,
        payload.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()

    return payload + "." + signature


def valid_gm_session(token):
    if not token:
        return False

    secret = gm_session_secret()
    if not secret:
        return False

    try:
        expires_text, supplied_signature = token.split(".", 1)
        expires = int(expires_text)

        if expires <= int(time.time()):
            return False

        expected_signature = hmac.new(
            secret,
            expires_text.encode("utf-8"),
            hashlib.sha256
        ).hexdigest()

        return hmac.compare_digest(
            supplied_signature,
            expected_signature
        )

    except (ValueError, TypeError):
        return False

def valid_owner_session(token):
    if not token:
        return False

    try:
        from account_store import (
            parse_account_token,
            is_owner_account,
        )

        account = parse_account_token(token)
        return is_owner_account(account["id"])

    except (ValueError, KeyError, TypeError):
        return False


def set_owner_session_cookie(response, token):
    response.set_cookie(
        key=OWNER_SESSION_COOKIE,
        value=token,
        max_age=OWNER_SESSION_SECONDS,
        httponly=True,
        secure=True,
        samesite="strict",
        path="/",
    )


@app.post("/api/gm/auth/owner-login")
def owner_login(body: OwnerLoginRequest):
    from account_store import (
        authenticate_account,
        issue_account_token,
        issue_password_change_token,
        is_owner_account,
    )

    account = authenticate_account(body.email, body.password)

    if not account:
        raise HTTPException(
            status_code=401,
            detail="Email address or password is incorrect.",
        )

    if not is_owner_account(account["id"]):
        raise HTTPException(
            status_code=403,
            detail="This account does not have Owner access.",
        )

    if account.get("must_change_password"):
        return {
            "ok": True,
            "must_change_password": True,
            "password_change_token": issue_password_change_token(
                account["id"]
            ),
        }

    token = issue_account_token(
        account["id"],
        ttl_s=OWNER_SESSION_SECONDS,
    )

    response = JSONResponse({"ok": True})
    set_owner_session_cookie(response, token)
    return response


@app.post("/api/gm/auth/owner-change-password")
def owner_change_password(body: OwnerPasswordChangeRequest):
    from account_store import (
        parse_password_change_token,
        change_account_password,
        is_owner_account,
        issue_account_token,
    )

    try:
        account_id = parse_password_change_token(
            body.password_change_token
        )

        if not is_owner_account(account_id):
            raise HTTPException(
                status_code=403,
                detail="This account does not have Owner access.",
            )

        change_account_password(
            account_id,
            body.new_password,
        )

        token = issue_account_token(
            account_id,
            ttl_s=OWNER_SESSION_SECONDS,
        )

    except ValueError as error:
        raise HTTPException(400, str(error))

    response = JSONResponse({"ok": True})
    set_owner_session_cookie(response, token)
    return response


@app.post("/api/gm/auth/login")
def gm_login(body: GMLoginRequest):
    configured_password = os.environ.get("GM_PASSWORD", "")

    if not configured_password.strip():
        raise HTTPException(
            status_code=503,
            detail="GM password has not been configured."
        )

    if not gm_session_secret():
        raise HTTPException(
            status_code=503,
            detail="GM session secret has not been configured."
        )

    supplied = (body.password or "").encode("utf-8")
    expected = configured_password.encode("utf-8")

    if not hmac.compare_digest(supplied, expected):
        raise HTTPException(
            status_code=401,
            detail="Incorrect GM password."
        )

    response = JSONResponse({"ok": True})

    response.set_cookie(
        key=GM_SESSION_COOKIE,
        value=make_gm_session(),
        max_age=GM_SESSION_SECONDS,
        httponly=True,
        secure=True,
        samesite="strict",
        path="/"
    )

    return response


@app.get("/api/gm/auth/me")
def gm_auth_status(request: Request):
    authenticated = (
        valid_gm_session(
            request.cookies.get(GM_SESSION_COOKIE)
        )
        or valid_owner_session(
            request.cookies.get(OWNER_SESSION_COOKIE)
        )
    )

    return {"authenticated": authenticated}

@app.post("/api/gm/auth/logout")
def gm_logout():
    response = JSONResponse({"ok": True})

    response.delete_cookie(
        key=GM_SESSION_COOKIE,
        path="/",
        httponly=True,
        secure=True,
        samesite="strict",
    )

    response.delete_cookie(
        key=OWNER_SESSION_COOKIE,
        path="/",
        httponly=True,
        secure=True,
        samesite="strict",
    )

    return response


@app.middleware("http")
async def protect_gm_endpoints(request: Request, call_next):
    path = request.url.path

    # These authentication endpoints must remain accessible.
    auth_routes = {
        "/api/gm/auth/login",
        "/api/gm/auth/me",
        "/api/gm/auth/logout",
        "/api/gm/auth/owner-login",
        "/api/gm/auth/owner-change-password"
    }

    # GM-only data and management endpoints.
    protected = (
        path == "/data.json"
        or path == "/api/cases"
        or path == "/api/roster"
        or path.startswith("/api/roster/")
        or path == "/api/games"
        or path.startswith("/api/games/")
        or path == "/api/gm"
        or path.startswith("/api/gm/")
    )

    if protected and path not in auth_routes:
        gm_token = request.cookies.get(GM_SESSION_COOKIE)
        owner_token = request.cookies.get(OWNER_SESSION_COOKIE)

        if not (
            valid_gm_session(gm_token)
            or valid_owner_session(owner_token)
        ):
            return JSONResponse(
                {"detail": "GM login required."},
                status_code=401
            )

    return await call_next(request)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def load_json(name: str):
    from paths import data_file
    for p in (data_file(name), ROOT / name, Path(name)):
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
    return None


def require_scenario() -> dict:
    s = load_json("scenario.json")
    if not s:
        raise HTTPException(404, "No active case. Start a game first.")
    return s


def try_build_web_data():
    scripts_dir = str(ROOT / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)

    from build_web_data import build
    return build()


class StartGameRequest(BaseModel):
    case_id: str = "wedding"  # skin.FIRST_CASE
    start_date: Optional[str] = None
    seed: Optional[int] = None
    archivist_variant: Optional[str] = None
    challenges: bool = False   # opt-in: daily and signature challenges
    clue_pool: bool = False    # opt-in: three rotating extra clues


class RosterUpdate(BaseModel):
    archivist_name: Optional[str] = None


class RosterAddPlayer(BaseModel):
    name: str
    phone: Optional[str] = None


class SuspectsRequest(BaseModel):
    player: str
    suspect_a: str
    suspect_b: str


class ChallengeRequest(BaseModel):
    player: str
    evidence_no: int


class AbilityUseRequest(BaseModel):
    player: str
    key: str
    arg: Optional[str] = None
    day: Optional[str] = None
    preview: bool = True


class OfficeAnswerRequest(BaseModel):
    answer: str

class HouseAnnouncementRequest(BaseModel):
    message: str

class CaseBriefingOverride(BaseModel):
    summary: str = ""
    talking_points: list[str] = []


@app.get("/health")
def health():
    data_scenario = DATA / "scenario.json"
    root_scenario = ROOT / "scenario.json"
    data_access = DATA / "player_access.json"
    root_access = ROOT / "player_access.json"
    db_path = DATA / "player_accounts.sqlite3"

    # Check whether /data is on a separate filesystem from /app.
    try:
        data_is_separate_mount = (
            DATA.stat().st_dev != ROOT.stat().st_dev
        )
    except OSError:
        data_is_separate_mount = False

    # Check database presence, size and read-only account counts.
    db_exists = db_path.is_file()
    db_size = db_path.stat().st_size if db_exists else 0
    db_readable = False
    accounts_count = None
    memberships_count = None

    if db_exists:
        try:
            db = sqlite3.connect(
                f"file:{db_path.as_posix()}?mode=ro",
                uri=True,
                timeout=5,
            )
            try:
                db.execute("PRAGMA query_only = ON")
                accounts_count = db.execute(
                    "SELECT COUNT(*) FROM player_accounts"
                ).fetchone()[0]
                memberships_count = db.execute(
                    "SELECT COUNT(*) FROM room_memberships"
                ).fetchone()[0]
                db_readable = True
            finally:
                db.close()
        except Exception:
            db_readable = False

    return {
        "ok": True,
        "engine_root": str(ROOT),
        "data_dir": str(DATA),

        "using_volume": data_is_separate_mount,
        "data_is_separate_mount": data_is_separate_mount,
        "data_directory_writable": os.access(DATA, os.W_OK),

        "has_scenario": data_scenario.exists() or root_scenario.exists(),
        "scenario_in_data": data_scenario.exists(),
        "scenario_in_root": root_scenario.exists(),

        "has_player_access": data_access.exists() or root_access.exists(),
        "player_access_in_data": data_access.exists(),
        "player_access_in_root": root_access.exists(),

        "has_web": WEB.exists(),
        "has_player_ui": (WEB / "player" / "index.html").exists(),

        "has_player_accounts_db": db_exists,
        "player_accounts_db_size": db_size,
        "player_accounts_db_readable": db_readable,
        "player_accounts_count": accounts_count,
        "player_memberships_count": memberships_count,
    }


@app.get("/api/cases")
def get_cases():
    from skin import list_cases, load_case
    return [{"id": c, "name": load_case(c).get("name"), "blurb": load_case(c).get("blurb")} for c in list_cases()]


@app.post("/api/games")
def start_game(body: StartGameRequest):
    try:
        from start_fresh_game import start_fresh_game
        variant = (body.archivist_variant or "").strip() or None
        start_fresh_game(
            start_date_str=body.start_date,
            seed=body.seed,
            archivist_variant=variant,
            case_id=body.case_id,
            features={"challenges": body.challenges, "clue_pool": body.clue_pool},
        )
        try_build_web_data()
        s = require_scenario()
        invites = None
        try:
            from player_access import invite_links, build_player_access, load_access
            # start_fresh_game already issues the room code and PINs; only
            # build access here if that step did not, so the code shown in
            # the setup log matches the one players use.
            if not load_access():
                build_player_access(s)
            invites = invite_links("")
        except Exception:
            pass
        return {
            "ok": True,
            "total": s.get("total"),
            "case": s.get("case", {}).get("id"),
            "archivist": s.get("archivist"),
            "motive": s.get("motive", {}).get("short"),
            "features": s.get("features") or {},
            "player_invites": invites,
        }
    except Exception as e:
        raise HTTPException(400, str(e))


@app.get("/api/games/current")
def current_game():
    from roles import ROLE
    s = require_scenario()
    return {
        "total": s.get("total"),
        "voters": s.get("voters"),
        "majority": s.get("majority"),
        "case": s.get("case"),
        "motive": s.get("motive"),
        "bonus": s.get("bonus"),
        "archivist": s.get("archivist"),
        "ids": s.get("ids"),
        "players": {
            r: {"name": p["name"], "role_name": ROLE.get(r, {}).get("name", r)}
            for r, p in s.get("players", {}).items()
        },
    }


@app.get("/api/games/current/dossier/{player_name}")
def dossier(player_name: str):
    from dossiers import render_dossier
    from skin import sk
    s = require_scenario()
    role = next((r for r, p in (s.get("players") or {}).items()
                 if p.get("name", "").lower() == (player_name or "").strip().lower()), None)
    if role is None:
        raise HTTPException(404, f"{player_name!r} is not on this cast.")
    return {"player": s["players"][role]["name"], "role": role, "text": sk(render_dossier(role, s), s)}


@app.get("/api/games/current/master")
def archivist_file():
    p = Path("archivist_master_file.txt")
    if not p.exists():
        p = ROOT / "archivist_master_file.txt"
    if not p.exists():
        raise HTTPException(404, "No master file")
    return {"text": p.read_text(encoding="utf-8")}


@app.get("/api/games/current/evidence")
def evidence():
    from skin import sk
    s = require_scenario()
    out = []
    for e in s.get("evidence") or []:
        e = dict(e)
        for k in ("title", "text", "summary", "truth"):
            if isinstance(e.get(k), str):
                e[k] = sk(e[k], s)
        out.append(e)
    return out


@app.get("/api/games/current/schedule")
def schedule(target_type: Optional[str] = Query(None)):
    data = load_json("master_schedule.json") or []
    if target_type:
        data = [e for e in data if e.get("target_type") == target_type]
    return data


@app.get("/api/gm/messages/released")
def gm_released_messages():
    from message_releases import list_released
    return {"ids": list_released()}



@app.get("/api/gm/case-briefing")
def gm_case_briefing(
    preview_day: Optional[int] = Query(None, ge=1, le=5)
):
    from case_briefing import build_public_briefing, apply_public_override
    from player_routes import message_catalog
    from message_releases import list_released
    from game_day import day_info

    s = require_scenario()
    schedule = message_catalog(load_json)
    raw_schedule = load_json("master_schedule.json") or []
    info = day_info(raw_schedule)
    released = set(list_released())

    public = []

    for item in schedule:
        if item.get("target_type") != "group":
            continue
        if item.get("id") not in released:
            continue

        message = item.get("message") or item.get("body") or ""
        title = (item.get("title") or "").strip()

        if not title:
            title = message.strip().split("\n")[0][:70]

        public.append({
            "title": title,
            "preview": message[:180],
            "released": True,
        })

    live_day = info["current_day"]
    total_days = max(1, int(info.get("total_days") or 5))

    selected_day = preview_day if preview_day is not None else live_day
    selected_day = max(1, min(selected_day, total_days))

    generated = build_public_briefing(
        s, selected_day, public
    )

    return {
        "generated": generated,
        "briefing": apply_public_override(s, generated),
        "override": s.get("public_briefing_override") or {},
        "live_day": live_day,
        "preview_day": selected_day,
        "is_preview": selected_day != live_day,
        "total_days": total_days,
    }



@app.put("/api/gm/case-briefing")
def save_gm_case_briefing(body: CaseBriefingOverride):
    from paths import data_file

    s = require_scenario()

    s["public_briefing_override"] = {
        "summary": body.summary.strip()[:3000],
        "talking_points": [
            str(point).strip()[:300]
            for point in body.talking_points[:4]
            if str(point).strip()
        ],
    }

    data_file("scenario.json").write_text(
        json.dumps(s, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return {"ok": True}


@app.delete("/api/gm/case-briefing")
def reset_gm_case_briefing():
    from paths import data_file

    s = require_scenario()
    s.pop("public_briefing_override", None)

    data_file("scenario.json").write_text(
        json.dumps(s, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return {"ok": True}


@app.post("/api/gm/messages/{message_id}/release")
def gm_release_message(message_id: str):
    from message_releases import release
    from player_routes import message_catalog

    # Use the same catalogue as the player app and GM dashboard.
    messages = message_catalog(load_json)

    message = next(
        (
            item for item in messages
            if str(item.get("id", "")).strip() == str(message_id).strip()
        ),
        None
    )

    # Still allow release by id even if catalogue is stale/missing the row
    # (GM UI may show schedule entries not yet merged into message_catalog).
    try:
        result = release(str(message_id).strip())
        if message is None:
            result = {**result, "warning": "id not in catalogue; released anyway"}
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))




@app.post("/api/games/current/suspects")
def post_suspects(body: SuspectsRequest):
    from soft_pressure import record_suspects
    try:
        msg = record_suspects(require_scenario(), body.player, body.suspect_a, body.suspect_b)
        return {"ok": True, "message": msg}
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/games/current/suspects/recap")
def get_suspects_recap():
    from soft_pressure import suspects_recap
    return {"text": suspects_recap(require_scenario())}


@app.post("/api/games/current/challenge")
def post_challenge(body: ChallengeRequest):
    from soft_pressure import record_challenge
    try:
        msg = record_challenge(require_scenario(), body.player, body.evidence_no)
        return {"ok": True, "message": msg}
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/games/current/challenge/result")
def get_challenge_result():
    from soft_pressure import challenge_result
    return {"text": challenge_result(require_scenario())}


@app.get("/api/games/current/abilities/{player_name}")
def ability_status(player_name: str):
    from abilities import status_for
    from skin import sk
    s = require_scenario()
    try:
        role, rows = status_for(s, player_name)
        return {
            "player": player_name,
            "role": role,
            "abilities": [
                {"key": ab["key"], "name": ab["name"], "limit": ab["limit"], "used": used,
                 "blurb": sk(ab["blurb"], s), "arg": ab.get("arg") or ""}
                for ab, used in rows
            ],
        }
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/games/current/abilities/use")
def ability_use(body: AbilityUseRequest):
    from abilities import use_ability
    s = require_scenario()
    try:
        result = use_ability(s, body.player, body.key, body.arg, day=body.day, preview=body.preview)
        return {"ok": True, "preview": body.preview, **{k: result.get(k) for k in ("reply", "public", "gm_note", "tips")}}
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/games/current/day5/reveal")
def build_reveal():
    """Preview the Day 5 reveal without touching the schedule."""
    try:
        from build_day5_reveal import render_reveal
        return {"reveal_preview": render_reveal(require_scenario())}
    except Exception as e:
        raise HTTPException(400, str(e))


@app.post("/api/games/current/day5/wrap-up")
def wrap_up_reveal():
    """GM equivalent of `python wrap_up_day5.py`: write the reveal and queue it for 21:00 on Day 5."""
    require_scenario()
    try:
        from build_day5_reveal import build_day5_reveal
        text = build_day5_reveal(append_to_schedule=True)
    except Exception as e:
        raise HTTPException(400, str(e))
    try:
        try_build_web_data()
    except Exception:
        pass
    return {"ok": True, "reveal": text, "message": "Reveal written and queued for 21:00 on Day 5."}


@app.get("/api/roster")
def get_roster():
    from roster import load_roster
    r = load_roster()
    return r


@app.put("/api/roster")
def put_roster(body: RosterUpdate):
    from roster import load_roster, save_roster, set_archivist
    r = load_roster()
    if body.archivist_name:
        r = set_archivist(body.archivist_name)
    else:
        r = save_roster(r)
    return r


@app.post("/api/roster/players")
def roster_add(body: RosterAddPlayer):
    from roster import add_player
    try:
        return add_player(body.name, body.phone or "")
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.delete("/api/roster/players/{name}")
def roster_remove(name: str):
    from roster import remove_player
    try:
        return remove_player(name)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/gm/office-hours")
def gm_office_hours():
    from office_hours import list_questions, remaining
    from game_config import OFFICE_HOURS_QUESTIONS as OHQ
    s = load_json("scenario.json") or {}
    players = []
    arch = (s.get("archivist") or {}).get("role")
    for role, p in (s.get("players") or {}).items():
        if role == arch:
            continue
        try:
            left = remaining(p["name"])
        except Exception:
            left = OHQ
        players.append({"name": p["name"], "remaining": left})
    return {"questions": list_questions(), "players": players, "max": OHQ}


@app.post("/api/gm/office-hours/{qid}/answer")
def gm_office_answer(qid: int, body: OfficeAnswerRequest):
    from office_hours import answer_question
    try:
        return answer_question(qid, body.answer)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/gm/house-chat")
def gm_house_chat():
    # Confirm that a game is active.
    require_scenario()

    # Use the room code belonging to the current player game.
    from player_access import load_access
    from house_chat import list_messages

    access = load_access()

    if not access or not access.get("case_code"):
        raise HTTPException(
            status_code=404,
            detail="No active player game is available."
        )

    messages = list_messages(
        access["case_code"],
        limit=100
    )

    return {
        "messages": messages,
        "count": len(messages)
    }
@app.get("/api/gm/announcements")
def gm_list_announcements():
    require_scenario()

    from player_access import load_access
    from house_announcements import list_announcements

    access = load_access()

    if not access or not access.get("case_code"):
        raise HTTPException(
            status_code=404,
            detail="No active player game is available."
        )

    announcements = list_announcements(
        access["case_code"],
        limit=30
    )

    return {
        "announcements": announcements,
        "count": len(announcements)
    }

@app.post("/api/gm/announcements")
def gm_publish_announcement(body: HouseAnnouncementRequest):
    require_scenario()
  
    from player_access import load_access
    from house_announcements import publish_announcement

    access = load_access()

    if not access or not access.get("case_code"):
        raise HTTPException(
            status_code=404,
            detail="No active player game is available."
        )

    try:
        announcement = publish_announcement(
            access["case_code"],
            body.message,
            "THE HOUSE"
        )

        return {
            "ok": True,
            "announcement": announcement
        }

    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/gm/ability-log")
def gm_ability_log():
    from abilities import _load
    return _load()


@app.post("/api/gm/player-invites/refresh")
def refresh_invites(request: Request):
    s = require_scenario()
    from player_access import build_player_access, invite_links, load_access
    # Keep the room code and PINs: rebuilding them would break every link
    # already sent and unlink registered player accounts from this game.
    if not load_access():
        build_player_access(s)
    proto = (request.headers.get("x-forwarded-proto") or "https").split(",")[0].strip()
    host = (request.headers.get("x-forwarded-host") or request.headers.get("host") or "").split(",")[0].strip()
    if host and "railway.app" in host:
        proto = "https"
    base = f"{proto}://{host}".rstrip("/") if host else ""
    return invite_links(base)


from player_routes import register_player_routes
register_player_routes(app, load_json, require_scenario)

from location_images import register_location_routes
register_location_routes(app)

from lock_routes import register_lock_routes
register_lock_routes(app, require_scenario)


@app.get("/data.json")
def data_json():
    try_build_web_data()
    p = WEB / "data.json"
    if p.exists():
        return FileResponse(p, media_type="application/json")
    s = load_json("scenario.json") or {}
    sched = load_json("master_schedule.json") or []
    from game_day import day_info
    info = day_info(sched)
    return {
        "case_name": (s.get("case") or {}).get("name"),
        "case_id": (s.get("case") or {}).get("id"),
        "current_day": info.get("current_day") or 1,
        "dates": info.get("dates") or [],
        "items": [],
        "players": [],
        "total": s.get("total"),
    }


@app.get("/")
def index():
    index_path = WEB / "index.html"
    if index_path.exists():
        return FileResponse(index_path)
    return {"ok": True, "service": "the-lock-in"}


@app.get("/app.js")
def app_js():
    path = WEB / "app.js"
    if path.exists():
        return FileResponse(path, media_type="application/javascript")
    raise HTTPException(404)


@app.get("/player")
@app.get("/player/")
def player_index():
    path = WEB / "player" / "index.html"
    if path.exists():
        return FileResponse(path)
    raise HTTPException(404, "Player UI missing")


@app.get("/player/{rest:path}")
def player_static(rest: str):
    base = (WEB / "player").resolve()
    path = (base / rest).resolve()
    if base not in path.parents:
        raise HTTPException(404)
    if path.exists() and path.is_file():
        media = "text/css" if rest.endswith(".css") else ("application/javascript" if rest.endswith(".js") else None)
        return FileResponse(path, media_type=media)
    raise HTTPException(404)


@app.get("/{rest:path}")
def web_fallback(rest: str):
    if rest.startswith("api/"):
        raise HTTPException(404)
    base = WEB.resolve()
    path = (base / rest).resolve()
    if base in path.parents and path.exists() and path.is_file():
        return FileResponse(path)
    raise HTTPException(404)
