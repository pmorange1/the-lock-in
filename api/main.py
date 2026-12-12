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
from fastapi.responses import FileResponse
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from paths import DATA, ensure_data_dir
ensure_data_dir()
os.chdir(str(DATA))

WEB = ROOT / "web"

app = FastAPI(
    title="The Lock-In API",
    description="API + Archivist Companion + Player app for The Lock-In",
    version="0.8.0",
)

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


@app.get("/health")
def health():
    return {
        "ok": True,
        "engine_root": str(ROOT),
        "has_scenario": Path("scenario.json").exists(),
        "has_web": WEB.exists(),
        "has_player_ui": (WEB / "player" / "index.html").exists(),
        "has_player_access": Path("player_access.json").exists(),
    }


@app.post("/api/games/start")
def start_game(body: StartGameRequest):
    from start_fresh_game import start_fresh
    result = start_fresh(
        case_id=body.case_id,
        start_date=body.start_date,
        seed=body.seed,
        archivist_variant=body.archivist_variant,
    )
    try:
        s = require_scenario()
        from player_access import invite_links, build_player_access
        build_player_access(s)
        invites = invite_links("")
    except Exception:
        invites = {}
    return {
        "ok": True,
        "result": result,
        "player_invites": invites,
    }
