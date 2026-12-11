"""Ability find items for the player evidence board."""
from __future__ import annotations
from paths import data_file
import json

LOG_PATH = data_file("ability_log.json")

def list_player_finds(player_name: str) -> list[dict]:
    if not LOG_PATH.exists():
        return []
    try:
        st = json.loads(LOG_PATH.read_text(encoding="utf-8"))
    except Exception:
        return []
    out = []
    for u in st.get("uses") or []:
        if (u.get("player") or u.get("name") or "").lower() != (player_name or "").lower():
            continue
        if u.get("preview"):
            continue
        reply = (u.get("reply") or u.get("result") or u.get("text") or "").strip()
        if not reply:
            continue
        out.append({
            "id": u.get("id") or f"find-{u.get('key')}-{u.get('at') or len(out)}",
            "title": u.get("ability_name") or u.get("name") or u.get("key") or "Find",
            "text": reply,
            "day": u.get("day"),
            "key": u.get("key"),
        })
    return out
