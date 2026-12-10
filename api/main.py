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

from fastapi import FastAPI, HTTPException, Query, Header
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
    version="0.4.0",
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


class JoinRequest(BaseModel):
    case_code: str
    name: str
    pin: str


class PlayerSuspectsRequest(BaseModel):
    suspect_a: str
    suspect_b: str


class PlayerChallengeRequest(BaseModel):
    evidence_no: int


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
            from player_access import gm_invite_list
            invites = gm_invite_list()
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
    return require_scenario().get("evidence", [])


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
        role, rows = status_for(s, player_name)
        return {
            "player": player_name,
            "role": role,
            "abilities": [
                {"key": ab["key"], "name": ab["name"], "limit": ab["limit"], "used": used, "blurb": ab["blurb"]}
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


# --- Player app (login + private views) ---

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


@app.get("/api/gm/player-invites")
def player_invites():
    """GM helper: case code + PINs to share with players."""
    from player_access import gm_invite_list
    data = gm_invite_list()
    if not data:
        raise HTTPException(404, "No player access yet — start a game first")
    return data


@app.get("/api/me")
def me(authorization: Optional[str] = Header(default=None)):
    p = require_player(authorization)
    s = load_json("scenario.json") or {}
    dates = []
    sched = load_json("master_schedule.json") or []
    for e in sched:
        d = (e.get("send_at") or "")[:10]
        if d and d not in dates:
            dates.append(d)
    dates.sort()
    return {
        "name": p["name"],
        "is_archivist": p["is_archivist"],
        "case_name": p.get("case_name") or (s.get("case") or {}).get("name"),
        "case_code": p.get("case_code"),
        "total": s.get("total"),
        "dates": dates,
        "current_day": 1,
        "role_label": "Archivist" if p["is_archivist"] else "Investigator",
    }


@app.get("/api/me/dossier")
def me_dossier(authorization: Optional[str] = Header(default=None)):
    p = require_player(authorization)
    if p["is_archivist"]:
        raise HTTPException(400, "Archivists use the GM Companion master file, not a player dossier.")
    s = require_scenario()
    from dossiers import render_dossier
    from roles import ROLE
    text = render_dossier(p["role_key"], s)
    return {
        "name": p["name"],
        "role_key": p["role_key"],
        "role_name": ROLE.get(p["role_key"], {}).get("name", p["role_key"]),
        "text": text,
    }


@app.get("/api/public/evidence")
def public_evidence(authorization: Optional[str] = Header(default=None)):
    require_player(authorization)
    s = require_scenario()
    out = []
    for e in s.get("evidence", []):
        out.append({
            "no": e.get("no"),
            "day": e.get("day"),
            "title": e.get("title"),
            "reliability": e.get("reliability"),
            "text": e.get("text", ""),
        })
    return out


@app.get("/api/public/today")
def public_today(authorization: Optional[str] = Header(default=None)):
    require_player(authorization)
    s = load_json("scenario.json") or {}
    sched = load_json("master_schedule.json") or []
    dates = sorted({(e.get("send_at") or "")[:10] for e in sched if e.get("send_at")})
    day = 1
    date = dates[day - 1] if dates else None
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
    return {
        "case_name": (s.get("case") or {}).get("name"),
        "current_day": day,
        "date": date,
        "public_items": public[:12],
    }


@app.post("/api/me/suspects")
def me_suspects(body: PlayerSuspectsRequest, authorization: Optional[str] = Header(default=None)):
    p = require_player(authorization)
    if p["is_archivist"]:
        raise HTTPException(400, "Archivist does not submit suspects")
    from soft_pressure import record_suspects
    s = require_scenario()
    try:
        msg = record_suspects(s, p["name"], body.suspect_a, body.suspect_b)
        return {"ok": True, "message": msg}
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/me/challenge")
def me_challenge(body: PlayerChallengeRequest, authorization: Optional[str] = Header(default=None)):
    p = require_player(authorization)
    if p["is_archivist"]:
        raise HTTPException(400, "Archivist does not submit the evidence challenge")
    from soft_pressure import record_challenge
    s = require_scenario()
    try:
        msg = record_challenge(s, p["name"], body.evidence_no)
        return {"ok": True, "message": msg}
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/me/players")
def me_players(authorization: Optional[str] = Header(default=None)):
    require_player(authorization)
    s = require_scenario()
    arch = s.get("archivist", {}).get("role")
    names = []
    for role, p in s.get("players", {}).items():
        if role == arch:
            continue
        names.append(p["name"])
    return {"players": sorted(names)}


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
    if asset not in ("app.js", "styles.css"):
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
