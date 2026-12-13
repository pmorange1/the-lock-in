"""
The Lock-In — FastAPI layer
Serves API + Archivist Companion + Player app.

  uvicorn api.main:app --reload --port 8000
"""

from __future__ import annotations

import json
import os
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


# =========================================================
# GM AUTHENTICATION — THE LOCK-IN
# =========================================================

class GMLoginRequest(BaseModel):
    password: str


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
    authenticated = valid_gm_session(
        request.cookies.get(GM_SESSION_COOKIE)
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
        samesite="strict"
    )

    return response


@app.middleware("http")
async def protect_gm_endpoints(request: Request, call_next):
    path = request.url.path

    # These authentication endpoints must remain accessible.
    auth_routes = {
        "/api/gm/auth/login",
        "/api/gm/auth/me",
        "/api/gm/auth/logout"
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
        token = request.cookies.get(GM_SESSION_COOKIE)

        if not valid_gm_session(token):
            return JSONResponse(
                {"detail": "GM login required."},
                status_code=401
            )

    return await call_next(request)


class GMLoginRequest(BaseModel):
    password: str


GM_SESSION_COOKIE = "lockin_gm_session"
GM_SESSION_SECONDS = 60 * 60 * 12


def gm_session_secret():
    """Use a stable secret to sign GM sessions."""
    value = os.environ.get("GM_SESSION_SECRET", "").strip()

    if value:
        return value.encode("utf-8")

    from player_access import _secret
    return _secret()


def make_gm_session():
    expires = int(time.time()) + GM_SESSION_SECONDS
    payload = str(expires)

    signature = hmac.new(
        gm_session_secret(),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    return payload + "." + signature


def valid_gm_session(token):
    if not token:
        return False

    try:
        expires_text, supplied_signature = token.split(".", 1)
        expires = int(expires_text)

        if expires < int(time.time()):
            return False

        expected = hmac.new(
            gm_session_secret(),
            expires_text.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        return hmac.compare_digest(
            supplied_signature,
            expected,
        )
    except Exception:
        return False


@app.post("/api/gm/auth/login")
def gm_login(body: GMLoginRequest, request: Request):
    configured_password = os.environ.get("GM_PASSWORD", "")

    if not configured_password:
        raise HTTPException(
            503,
            "GM password has not been configured.",
        )

    supplied = (body.password or "").encode("utf-8")
    expected = configured_password.encode("utf-8")

    if not hmac.compare_digest(supplied, expected):
        raise HTTPException(401, "Incorrect GM password.")

    response = JSONResponse({"ok": True})

    response.set_cookie(
        key=GM_SESSION_COOKIE,
        value=make_gm_session(),
        max_age=GM_SESSION_SECONDS,
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="strict",
        path="/",
    )

    return response


@app.get("/api/gm/auth/me")
def gm_auth_status(request: Request):
    authenticated = valid_gm_session(
        request.cookies.get(GM_SESSION_COOKIE)
    )

    return {"authenticated": authenticated}


@app.post("/api/gm/auth/logout")
def gm_logout():
    response = JSONResponse({"ok": True})
    response.delete_cookie(
        key=GM_SESSION_COOKIE,
        path="/",
        httponly=True,
        samesite="strict",
    )
    return response


@app.middleware("http")
async def protect_gm_endpoints(request: Request, call_next):
    path = request.url.path

    auth_routes = {
        "/api/gm/auth/login",
        "/api/gm/auth/me",
        "/api/gm/auth/logout",
    }

    protected = (
        path == "/data.json"
        or path == "/api/cases"
        or path == "/api/roster"
        or path.startswith("/api/roster/")
        or path == "/api/games"
        or path.startswith("/api/games/")
        or path.startswith("/api/gm/")
    )

    if protected and path not in auth_routes:
        token = request.cookies.get(GM_SESSION_COOKIE)

        if not valid_gm_session(token):
            return JSONResponse(
                {"detail": "GM login required."},
                status_code=401,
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
    case_id: str = "cotswolds"
    start_date: Optional[str] = None
    seed: Optional[int] = None
    archivist_variant: Optional[str] = None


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

class CaseBriefingOverride(BaseModel):
    summary: str = ""
    talking_points: list[str] = []

@app.get("/health")
def health():
    data_scenario = DATA / "scenario.json"
    root_scenario = ROOT / "scenario.json"
    data_access = DATA / "player_access.json"
    root_access = ROOT / "player_access.json"
    

    return {
        "ok": True,
        "engine_root": str(ROOT),
        "data_dir": str(DATA),
        "using_volume": str(DATA.resolve()) != str(ROOT.resolve()),

        "has_scenario": data_scenario.exists() or root_scenario.exists(),
        "scenario_in_data": data_scenario.exists(),
        "scenario_in_root": root_scenario.exists(),

        "has_player_access": data_access.exists() or root_access.exists(),
        "player_access_in_data": data_access.exists(),
        "player_access_in_root": root_access.exists(),

        "has_web": WEB.exists(),
        "has_player_ui": (WEB / "player" / "index.html").exists(),
        "has_player_accounts_db": (DATA / "player_accounts.sqlite3").is_file(),
        "player_accounts_db_size": (
            (DATA / "player_accounts.sqlite3").stat().st_size
            if (DATA / "player_accounts.sqlite3").is_file()
            else 0
            ),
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
        )
        try_build_web_data()
        s = require_scenario()
        invites = None
        try:
            from player_access import invite_links, build_player_access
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
    s = require_scenario()
    return {"text": render_dossier(player_name, s)}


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
    s = require_scenario()
    return s.get("evidence") or []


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
                {"key": ab["key"], "name": ab["name"], "limit": ab["limit"], "used": used, "blurb": sk(ab["blurb"], s)}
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
    try:
        from build_day5_reveal import build_reveal_text
        text = build_reveal_text(require_scenario())
        return {"reveal_preview": text}
    except Exception as e:
        raise HTTPException(400, str(e))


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


@app.get("/api/gm/ability-log")
def gm_ability_log():
    from abilities import _load
    return _load()


@app.post("/api/gm/player-invites/refresh")
def refresh_invites(request: Request):
    s = require_scenario()
    from player_access import build_player_access, invite_links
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

try:
    from lock_routes import register_lock_routes
    register_lock_routes(app, require_scenario)
except Exception:
    pass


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


@app.get("/styles.css")
def styles_css():
    path = WEB / "styles.css"
    if path.exists():
        return FileResponse(path, media_type="text/css")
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
