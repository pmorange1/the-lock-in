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

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

WEB = ROOT / "web"

app = FastAPI(
    title="The Lock-In API",
    description="API + Archivist Companion + Player app for The Lock-In",
    version="0.7.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def load_json(name: str):
    p = ROOT / name
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def require_scenario() -> dict:
    s = load_json("scenario.json")
    if not s:
        raise HTTPException(404, "No active game. POST /api/games first.")
    return s


def try_build_web_data():
    try:
        from scripts.build_web_data import build
        return build()
    except Exception:
        return None


class StartGameRequest(BaseModel):
    case_id: str = "cotswolds"
    seed: Optional[int] = None
    archivist_variant: Optional[str] = None
    start_date: Optional[str] = None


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
    preview: bool = True
    day: Optional[str] = None


class RosterPlayer(BaseModel):
    name: str
    phone: Optional[str] = ""


class RosterUpdate(BaseModel):
    archivist_name: Optional[str] = None
    players: Optional[list[RosterPlayer]] = None


class RosterAddPlayer(BaseModel):
    name: str
    phone: Optional[str] = ""


class OfficeAnswerRequest(BaseModel):
    answer: str


@app.get("/health")
def health():
    return {
        "status": "ok",
        "engine_root": str(ROOT),
        "has_scenario": (ROOT / "scenario.json").exists(),
        "has_ui": (WEB / "index.html").exists(),
        "has_player_ui": (WEB / "player" / "index.html").exists(),
        "has_player_access": (ROOT / "player_access.json").exists(),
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


@app.get("/api/games/current/dossier/{player_name}")
def dossier(player_name: str):
    from dossiers import render_dossier
    s = require_scenario()
    role = next((r for r, p in s["players"].items() if p["name"].lower() == player_name.lower()), None)
    if not role:
        raise HTTPException(404, f"Player {player_name!r} not found")
    if role == s.get("archivist", {}).get("role"):
        raise HTTPException(400, "Use master-file for the Archivist")
    return {"player": player_name, "role": role, "text": render_dossier(role, s)}


@app.get("/api/games/current/archivist-file")
def archivist_file():
    p = ROOT / "archivist_master_file.txt"
    if not p.exists():
        raise HTTPException(404, "Archivist file not generated")
    return {"text": p.read_text(encoding="utf-8")}


@app.get("/api/games/current/evidence")
def evidence():
    from skin import sk
    s = require_scenario()
    return [{**e, **{k: sk(e[k], s) for k in ("title", "text", "summary", "truth") if isinstance(e.get(k), str)}}
            for e in s.get("evidence", [])]


@app.get("/api/games/current/schedule")
def schedule(target_type: Optional[str] = Query(None)):
    data = load_json("master_schedule.json")
    if not data:
        raise HTTPException(404, "No schedule")
    if target_type:
        data = [e for e in data if e.get("target_type") == target_type]
    return data


@app.post("/api/games/current/soft-pressure/suspects")
def post_suspects(body: SuspectsRequest):
    from soft_pressure import record_suspects
    s = require_scenario()
    try:
        msg = record_suspects(s, body.player, body.suspect_a, body.suspect_b)
        return {"ok": True, "message": msg}
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/games/current/soft-pressure/suspects/recap")
def get_suspects_recap():
    from soft_pressure import suspects_recap
    return {"text": suspects_recap(require_scenario())}


@app.post("/api/games/current/soft-pressure/challenge")
def post_challenge(body: ChallengeRequest):
    from soft_pressure import record_challenge
    s = require_scenario()
    try:
        msg = record_challenge(s, body.player, body.evidence_no)
        return {"ok": True, "message": msg}
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/games/current/soft-pressure/challenge/result")
def get_challenge_result():
    from soft_pressure import challenge_result
    return {"text": challenge_result(require_scenario())}


@app.get("/api/games/current/abilities/{player_name}")
def ability_status(player_name: str):
    from abilities import status_for
    s = require_scenario()
    try:
        from skin import sk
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
        return {
            "ok": True,
            "preview": body.preview,
            "reply": result.get("reply"),
            "public": result.get("public"),
            "tips": [{"name": n, "phone": p, "message": m} for n, p, m in result.get("tips", [])],
            "gm_note": result.get("gm_note"),
        }
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/games/current/day5/reveal")
def build_reveal():
    try:
        from build_day5_reveal import build_day5_reveal
        text = build_day5_reveal()
        return {"ok": True, "reveal_preview": (text or "")[:2000]}
    except Exception as e:
        raise HTTPException(400, str(e))


@app.get("/api/games/current/artifacts")
def artifacts():
    names = [
        "scenario.json", "master_schedule.json", "archivist_master_file.txt",
        "game_packets.json", "private_intel_drops.json", "soft_pressure.json",
        "ability_log.json", "final_sheet.json", "day5_reveal_message.txt",
        "day5_scorecard.md", "player_access.json",
    ]
    return {n: (ROOT / n).exists() for n in names}


from player_routes import register_player_routes
register_player_routes(app, load_json, require_scenario)

from lock_routes import register_lock_routes
register_lock_routes(app, require_scenario)


@app.get("/api/roster")
def get_roster():
    from roster import load_roster
    r = load_roster()
    return {**r, "count": len(r["players"]), "min": 5, "max": 8}


@app.put("/api/roster")
def put_roster(body: RosterUpdate):
    from roster import load_roster, save_roster, set_archivist
    r = load_roster()
    if body.players is not None:
        r["players"] = [{"name": p.name, "phone": p.phone or ""} for p in body.players]
        r = save_roster(r)
    if body.archivist_name:
        try:
            r = set_archivist(body.archivist_name)
        except ValueError as e:
            raise HTTPException(400, str(e))
    n = len(r["players"])
    if n < 5 or n > 8:
        raise HTTPException(400, f"Roster must have 5–8 players (currently {n})")
    return {**r, "count": n}


@app.post("/api/roster/players")
def roster_add(body: RosterAddPlayer):
    from roster import add_player
    try:
        r = add_player(body.name, body.phone or "")
        return {**r, "count": len(r["players"])}
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.delete("/api/roster/players/{name}")
def roster_remove(name: str):
    from roster import remove_player
    try:
        r = remove_player(name)
        return {**r, "count": len(r["players"])}
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/gm/office-hours")
def gm_office_hours():
    from office_hours import list_questions, remaining
    from game_config import OFFICE_HOURS_QUESTIONS as OHQ
    s = load_json("scenario.json") or {}
    arch = (s.get("archivist") or {}).get("role")
    players = []
    for r, p in (s.get("players") or {}).items():
        if r == arch:
            continue
        players.append({"name": p["name"], "remaining": remaining(p["name"]), "max": OHQ})
    return {"questions": list_questions(80), "players": players}


@app.post("/api/gm/office-hours/{qid}/answer")
def gm_office_answer(qid: int, body: OfficeAnswerRequest):
    from office_hours import answer_question
    try:
        entry = answer_question(qid, body.answer)
        return {"ok": True, "entry": entry}
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/gm/final-votes")
def gm_final_votes():
    from score import gm_final_overview
    return gm_final_overview(require_scenario())


@app.get("/api/gm/ability-log")
def gm_ability_log():
    from abilities import _load as load_ability_log
    st = load_ability_log()
    uses = list(reversed(st.get("uses") or []))[:40]
    return {"uses": uses, "planted": st.get("planted") or []}


@app.post("/api/gm/player-invites/refresh")
def refresh_invites():
    """Rebuild PINs + magic links for the current scenario cast."""
    s = require_scenario()
    from player_access import build_player_access, invite_links
    build_player_access(s)
    return invite_links("")


@app.get("/")
def index():
    index_path = WEB / "index.html"
    if index_path.exists():
        return FileResponse(index_path)
    return {
        "message": "The Lock-In API is running",
        "docs": "/docs",
        "health": "/health",
        "player": "/player",
        "hint": "web/index.html not found in this deploy",
    }


@app.get("/gm_vote_locks.js")
def gm_vote_locks_js():
    path = WEB / "gm_vote_locks.js"
    if not path.exists():
        raise HTTPException(404, "gm_vote_locks.js missing")
    return FileResponse(path, media_type="application/javascript")


@app.get("/app.js")
def app_js():
    path = WEB / "app.js"
    if not path.exists():
        raise HTTPException(404, "app.js missing")
    return FileResponse(path, media_type="application/javascript")


@app.get("/styles.css")
def styles_css():
    path = WEB / "styles.css"
    if not path.exists():
        raise HTTPException(404, "styles.css missing")
    return FileResponse(path, media_type="text/css")


@app.get("/player")
@app.get("/player/")
def player_index():
    path = WEB / "player" / "index.html"
    if path.exists():
        return FileResponse(path)
    raise HTTPException(404, "Player app not deployed")


@app.get("/player/{asset}")
def player_asset(asset: str):
    if asset not in ("app.js", "styles.css", "private_today.js", "investigation.js"):
        raise HTTPException(404)
    path = WEB / "player" / asset
    if not path.exists():
        raise HTTPException(404)
    media = "application/javascript" if asset.endswith(".js") else "text/css"
    return FileResponse(path, media_type=media)


@app.get("/data.json")
def data_json():
    if (ROOT / "scenario.json").exists():
        payload = try_build_web_data()
        if payload:
            return payload
    path = WEB / "data.json"
    if path.exists():
        return FileResponse(path, media_type="application/json")
    raise HTTPException(
        404,
        "No game data. Open New case and POST /api/games, or ship web/data.json",
    )
