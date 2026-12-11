"""FastAPI entry for The Lock-In Archivist Companion."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Mutable game state lives in DATA_DIR when set (Railway volume), else repo root.
from paths import DATA, ROOT as ENGINE_ROOT, ensure_data_dir
ensure_data_dir()
os.chdir(str(DATA))

WEB = ROOT / "web"

app = FastAPI(title="The Lock-In", version="1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def load_json(name: str):
    from paths import data_file, ROOT as ER
    for p in (data_file(name), ER / name, Path(name)):
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
    return None


def require_scenario() -> dict:
    s = load_json("scenario.json")
    if not s:
        raise HTTPException(404, "No active case — generate one from Setup")
    return s


def try_build_web_data():
    try:
        from scripts.build_web_data import main as build
        build()
    except Exception:
        pass


class StartGameRequest(BaseModel):
    case_id: str = "cotswolds"
    start_date: Optional[str] = None
    seed: Optional[int] = None
    archivist_variant: Optional[str] = None


@app.get("/health")
def health():
    return {
        "ok": True,
        "engine_root": str(ROOT),
        "has_scenario": Path("scenario.json").exists(),
        "has_web": WEB.exists(),
        "has_player_ui": (WEB / "player" / "index.html").exists(),
        "has_player_access": Path("player_access.json").exists(),
        "data_dir": str(DATA),
        "using_volume": str(Path(DATA).resolve()) != str(ROOT.resolve()),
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
            from player_access import invite_links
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


@app.get("/data.json")
def data_json():
    try_build_web_data()
    p = WEB / "data.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    # minimal fallback
    s = load_json("scenario.json") or {}
    sched = load_json("master_schedule.json") or []
    from game_day import day_info
    info = day_info(sched)
    return {
        "case_name": (s.get("case") or {}).get("name"),
        "case_id": (s.get("case") or {}).get("id"),
        "current_day": info.get("current_day"),
        "dates": info.get("dates") or [],
        "items": [],
        "players": [],
        "total": s.get("total"),
    }


# Player + GM routes registered from modules
from player_routes import register_player_routes
register_player_routes(app, load_json, require_scenario)

try:
    from lock_routes import register_lock_routes
    register_lock_routes(app, require_scenario)
except Exception:
    pass


@app.get("/api/gm/office-hours")
def gm_office_hours():
    from office_hours import list_questions, remaining
    from game_config import OFFICE_HOURS_QUESTIONS as OHQ
    s = load_json("scenario.json") or {}
    players = []
    for role, p in (s.get("players") or {}).items():
        if role == (s.get("archivist") or {}).get("role"):
            continue
        try:
            left = remaining(p["name"])
        except Exception:
            left = OHQ
        players.append({"name": p["name"], "remaining": left})
    return {"questions": list_questions(), "players": players, "max": OHQ}


class OfficeAnswerRequest(BaseModel):
    answer: str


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


# Static web
if WEB.exists():
    app.mount("/assets", StaticFiles(directory=str(WEB)), name="assets")


@app.get("/")
def index():
    idx = WEB / "index.html"
    if idx.exists():
        return FileResponse(idx)
    return {"ok": True, "service": "the-lock-in"}


@app.get("/player")
@app.get("/player/")
def player_index():
    idx = WEB / "player" / "index.html"
    if idx.exists():
        return FileResponse(idx)
    raise HTTPException(404, "Player UI missing")


@app.get("/player/{path:path}")
def player_static(path: str):
    target = WEB / "player" / path
    if target.exists() and target.is_file():
        return FileResponse(target)
    raise HTTPException(404)


@app.get("/{path:path}")
def web_static(path: str):
    if path.startswith("api/"):
        raise HTTPException(404)
    target = WEB / path
    if target.exists() and target.is_file():
        return FileResponse(target)
    raise HTTPException(404)
