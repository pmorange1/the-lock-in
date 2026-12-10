
"""Player-private DM drops from the schedule and ability outcomes."""

import json
from pathlib import Path


def norm_name(n: str) -> str:
    return (n or "").strip().lower()


def player_private_items(
    sched,
    player_name: str,
    current_date: str | None,
    released_ids: set | None = None,
):
    """Return scheduled DMs and ability tips for this player only."""
    try:
        from message_releases import list_released
        if released_ids is None:
            released_ids = set(list_released())
    except Exception:
        released_ids = released_ids or set()

    out = []

    # Scheduled private messages.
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
        is_dossier = (
            eid.startswith("priv_dossier_")
            or "SECRET ROLE" in msg.upper()[:80]
        )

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
            kind = (
                "intel"
                if "INTEL" in title_line.upper() or eid.startswith("priv_intel_")
                else "dm"
            )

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

    # Ability tips: deliver each tip only to its named recipient.
    try:
        log_path = Path("ability_log.json")
        log = (
            json.loads(log_path.read_text(encoding="utf-8"))
            if log_path.exists()
            else {"uses": []}
        )

        for use_index, use in enumerate(log.get("uses", [])):
            use_date = str(use.get("date") or "")

            if current_date and use_date and use_date > current_date:
                continue

            for tip_index, tip in enumerate(use.get("tips", [])):
                recipient = tip.get("name") or ""

                if norm_name(recipient) != norm_name(player_name):
                    continue

                message = tip.get("message") or ""
                if not message:
                    continue

                out.append({
                    "id": f"ability_tip_{use_index}_{tip_index}",
                    "kind": "intel",
                    "send_at": use_date,
                    "time": "",
                    "date": use_date,
                    "title": "Anonymous private tip",
                    "preview": message.replace("*", "").replace("_", "").strip()[:180],
                    "body": message,
                    "recipient_name": player_name,
                    "released": True,
                })

    except Exception:
        # A missing or unreadable ability log must not break the private feed.
        pass

    out.sort(
        key=lambda x: (x.get("send_at") or "", x.get("id") or ""),
        reverse=True,
    )
    return out
