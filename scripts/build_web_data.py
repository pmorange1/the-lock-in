"""Build web/data.json from the active game artifacts."""

import json
from datetime import date as date_cls
from pathlib import Path

from paths import DATA

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"


def build():
    from roles import ROLE
    from skin import sk

    # Mutable game files live in DATA, not necessarily the repository root.
    s_path = DATA / "scenario.json"
    if not s_path.exists():
        return None

    s = json.loads(s_path.read_text(encoding="utf-8"))

    sched = []
    sp = DATA / "master_schedule.json"
    if sp.exists():
        sched = json.loads(sp.read_text(encoding="utf-8"))

    arch = ""
    ap = DATA / "archivist_master_file.txt"
    if ap.exists():
        arch = ap.read_text(encoding="utf-8")

    def title_of(msg, fallback):
        if not msg:
            return fallback
        line = msg.strip().split("\n")[0].replace("*", "").replace("_", "").strip()
        return line[:70] if len(line) >= 3 else fallback

    items = []
    for e in sched:
        msg = e.get("message") or ""
        send_at = e.get("send_at") or ""
        items.append({
            "id": e.get("id", ""),
            "send_at": send_at,
            "date": send_at[:10],
            "time": send_at[11:16] if len(send_at) >= 16 else "",
            "target_type": e.get("target_type", "group"),
            "recipient": e.get("recipient_name") or "Group",
            "phone": e.get("phone") or "",
            "title": title_of(msg, e.get("id", "")),
            "body": msg,
            "dynamic": bool(e.get("dynamic")),
            "sent": False,
        })

    dates = sorted({item["date"] for item in items if item["date"]})

    players = []
    for role_key, player in s.get("players", {}).items():
        players.append({
            "name": player["name"],
            "role_key": role_key,
            "role_name": ROLE.get(role_key, {}).get("name", role_key),
            "id": s.get("ids", {}).get(role_key, ""),
            "is_archivist": role_key == s.get("archivist", {}).get("role"),
        })

    today = date_cls.today().isoformat()
    current_day = 1
    for index, scheduled_date in enumerate(dates):
        if scheduled_date <= today:
            current_day = index + 1

    evidence = []
    for item in s.get("evidence", []):
        evidence.append({
            "no": item.get("no"),
            "day": item.get("day"),
            "title": sk(item.get("title") or "", s),
            "text": sk(item.get("text") or "", s),
            "reliability": item.get("reliability"),
            "truth": sk(item.get("truth") or "", s) if item.get("truth") else "",
        })

    payload = {
        "case_name": s.get("case", {}).get("name") or s.get("case", {}).get("id", "Case"),
        "case_id": s.get("case", {}).get("id", ""),
        "total": s.get("total"),
        "voters": s.get("voters"),
        "majority": s.get("majority"),
        "archivist_name": s.get("archivist", {}).get("name"),
        "archivist_role": s.get("archivist", {}).get("role"),
        "archivist_variant": s.get("archivist", {}).get("variant"),
        "motive_short": s.get("motive", {}).get("short"),
        "motive_reveal": s.get("motive", {}).get("reveal"),
        "bonus": s.get("bonus", {}).get("text"),
        "dates": dates,
        "current_day": current_day,
        "items": items,
        "players": players,
        "evidence": evidence,
        "master_file": arch,
    }

    WEB.mkdir(parents=True, exist_ok=True)
    output = WEB / "data.json"
    output.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


if __name__ == "__main__":
    result = build()
    print("Wrote web/data.json" if result else "No scenario.json — nothing to build.")
