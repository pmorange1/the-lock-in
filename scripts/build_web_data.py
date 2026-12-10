"""Build web/data.json from current engine artifacts."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def build():
    from roles import ROLE
    from skin import sk

    s_path = ROOT / "scenario.json"
    if not s_path.exists():
        return None
    s = json.loads(s_path.read_text(encoding="utf-8"))
    sched = []
    sp = ROOT / "master_schedule.json"
    if sp.exists():
        sched = json.loads(sp.read_text(encoding="utf-8"))
    arch = ""
    ap = ROOT / "archivist_master_file.txt"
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
        items.append({
            "id": e.get("id", ""),
            "send_at": e.get("send_at", ""),
            "date": (e.get("send_at") or "")[:10],
            "time": (e.get("send_at") or "00:00")[11:16] if e.get("send_at") and len(e.get("send_at", "")) >= 16 else "",
            "target_type": e.get("target_type", "group"),
            "recipient": e.get("recipient_name") or "Group",
            "phone": e.get("phone") or "",
            "title": title_of(msg, e.get("id", "")),
            "body": msg,
            "dynamic": bool(e.get("dynamic")),
            "sent": False,
        })
    dates = sorted({i["date"] for i in items if i["date"]})
    players = []
    for r, p in s.get("players", {}).items():
        players.append({
            "name": p["name"],
            "role_key": r,
            "role_name": ROLE.get(r, {}).get("name", r),
            "id": s.get("ids", {}).get(r, ""),
            "is_archivist": r == s.get("archivist", {}).get("role"),
        })

    # Current day from schedule dates
    from datetime import date as date_cls
    today = date_cls.today().isoformat()
    current_day = 1
    for i, d in enumerate(dates):
        if d <= today:
            current_day = i + 1

    evidence = []
    for e in s.get("evidence", []):
        evidence.append({
            "no": e.get("no"),
            "day": e.get("day"),
            "title": sk(e.get("title") or "", s),
            "text": sk(e.get("text") or "", s),
            "reliability": e.get("reliability"),
            "truth": sk(e.get("truth") or "", s) if e.get("truth") else "",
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
    out = ROOT / "web" / "data.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


if __name__ == "__main__":
    p = build()
    print("Wrote web/data.json" if p else "No scenario.json — nothing to build.")
