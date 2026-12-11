"""Track schedule messages released into the player app."""
from __future__ import annotations

import json
from pathlib import Path

from paths import data_file
PATH = data_file("message_releases.json")


def _load() -> dict:
    if not PATH.exists():
        return {"ids": [], "released_at": {}}
    try:
        return json.loads(PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"ids": [], "released_at": {}}


def _save(data: dict) -> None:
    PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")


def is_released(msg_id: str) -> bool:
    return msg_id in set((_load().get("ids") or []))


def list_released() -> list[str]:
    return list(_load().get("ids") or [])


def release(msg_id: str) -> dict:
    if not msg_id:
        raise ValueError("Message id required")
    data = _load()
    ids = list(data.get("ids") or [])
    if msg_id not in ids:
        ids.append(msg_id)
        from datetime import datetime, timezone
        data.setdefault("released_at", {})[msg_id] = datetime.now(timezone.utc).isoformat()
    data["ids"] = ids
    _save(data)
    return {"ok": True, "id": msg_id, "ids": ids}


def release_many(msg_ids: list[str]) -> dict:
    out = []
    for mid in msg_ids or []:
        release(mid)
        out.append(mid)
    return {"ok": True, "released": out, "ids": list_released()}
