
"""Automatic scheduled releases for isolated Lock-In games."""

from datetime import datetime
from zoneinfo import ZoneInfo

from account_store import (
    list_started_game_ids,
    record_game_scheduled_release,
)
from game_store import read_game_json


UK_TIME = ZoneInfo("Europe/London")


def process_due_releases(now=None):
    """Release all due, non-dynamic schedule entries exactly once."""

    now = now or datetime.now(UK_TIME)

    if now.tzinfo is None:
        raise ValueError("Scheduler time must include a timezone.")

    released = 0
    skipped = 0

    for game_id in list_started_game_ids():
        schedule = read_game_json(
            game_id,
            "master_schedule.json",
            default=None,
        )

        if not isinstance(schedule, list):
            skipped += 1
            continue

        for item in schedule:
            if not isinstance(item, dict):
                skipped += 1
                continue

            # Dynamic messages need live game data and must not
            # be released as their placeholder text.
            if item.get("dynamic"):
                skipped += 1
                continue

            schedule_id = str(item.get("id") or "").strip()
            send_at = str(item.get("send_at") or "").strip()
            target_type = item.get("target_type")
            message = item.get("message")

            if (
                not schedule_id
                or not send_at
                or target_type not in ("group", "dm")
                or not isinstance(message, str)
                or not message.strip()
            ):
                skipped += 1
                continue

            try:
                scheduled_time = datetime.strptime(
                    send_at,
                    "%Y-%m-%d %H:%M",
                ).replace(tzinfo=UK_TIME)
            except ValueError:
                skipped += 1
                continue

            if scheduled_time > now:
                continue

            account_id = None

            if target_type == "dm":
                account_id = str(
                    item.get("account_id") or ""
                ).strip()

                if not account_id:
                    skipped += 1
                    continue

            payload = {
                "message": message,
            }

            if item.get("evidence_no") is not None:
                payload["evidence_no"] = item["evidence_no"]

            result = record_game_scheduled_release(
                game_id=game_id,
                schedule_id=schedule_id,
                send_at=send_at,
                target_type=target_type,
                payload=payload,
                account_id=account_id,
                release_source="automatic",
            )

            if result.get("inserted"):
                released += 1

    return {
        "released": released,
        "skipped": skipped,
    }
