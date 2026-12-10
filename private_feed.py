"""Player-private DM drops from master_schedule (intel + dossier pointers)."""


def norm_name(n: str) -> str:
    return (n or "").strip().lower()


def player_private_items(sched, player_name: str, current_date: str | None, released_ids: set | None = None):
    """DM schedule rows for this player only.

    Prefer GM-released items. Dossiers can still appear by day-gate.
    """
    try:
        from message_releases import list_released
        if released_ids is None:
            released_ids = set(list_released())
    except Exception:
        released_ids = released_ids or set()

    out = []
    for e in sched or []:
        if (e.get("target_type") or "").lower() != "dm":
            continue
        if norm_name(e.get("recipient_name")) != norm_name(player_name):
            continue
        eid = e.get("id") or ""
        send_at = e.get("send_at") or ""
        send_date = send_at[:10] if len(send_at) >= 10 else ""
        if eid in released_ids:
            pass
        elif current_date and send_date and send_date > current_date:
            continue
        elif released_ids and eid not in released_ids and not eid.startswith("priv_dossier_"):
            continue
        msg = e.get("message") or ""
        is_dossier = eid.startswith("priv_dossier_") or "SECRET ROLE" in msg.upper()[:80]
        first = msg.strip().splitlines()[0] if msg.strip() else ""
        title_line = first.replace("*", "").replace("_", "").strip()[:70]
        if is_dossier:
            title = "Your private case file"
            preview = "Your role sheet is ready. Open My file to read it in private."
            body = preview
            kind = "dossier"
        else:
            title = title_line or "Private intel"
            plain = msg.replace("*", "").replace("_", "").strip()
            preview = plain[:180]
            body = msg
            kind = "intel" if ("INTEL" in (title_line or "").upper() or eid.startswith("priv_intel_")) else "dm"
        out.append({
            "id": eid,
            "kind": kind,
            "send_at": send_at,
            "time": send_at[11:16] if len(send_at) >= 16 else "",
            "date": send_date,
            "title": title,
            "preview": preview,
            "body": body,
            "recipient_name": e.get("recipient_name") or player_name,
            "released": eid in released_ids,
        })
    out.sort(key=lambda x: x.get("send_at") or "", reverse=True)
    return out
