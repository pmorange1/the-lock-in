
"""Automatic scheduled releases for isolated Lock-In games."""

from datetime import datetime
from zoneinfo import ZoneInfo

from account_store import (
    list_started_game_ids,
    record_game_scheduled_release,
    record_game_final_reveal,
    set_game_final_vote_opened,
    set_game_final_vote_locked,
    get_game_soft_pressure_state,
    update_game_soft_pressure_state,
)
from game_store import read_game_json
from game_scoring import calculate_game_final_scores
from build_day5_reveal import render_reveal


UK_TIME = ZoneInfo("Europe/London")


def process_due_releases(now=None):
    """Process due releases and Day 5 voting actions."""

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

        for item in sorted(
            schedule,
            key=lambda entry: str(entry.get("send_at") or "")
            if isinstance(entry, dict) else "",
        ):
            if not isinstance(item, dict):
                skipped += 1
                continue

            schedule_id = str(item.get("id") or "").strip()
            send_at = str(item.get("send_at") or "").strip()
            target_type = item.get("target_type")
            dynamic = item.get("dynamic")

            if (
                not schedule_id
                or not send_at
                or target_type not in ("group", "dm")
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

            if schedule_id == "pub_d5_0930_final_call":
                set_game_final_vote_opened(game_id)

            if schedule_id in (
                "pub_d3_2030_suspects_recap",
                "pub_d4_2030_challenge_result",
            ):
                state = get_game_soft_pressure_state(game_id)

                section = (
                    "suspects"
                    if schedule_id == "pub_d3_2030_suspects_recap"
                    else "challenge"
                )

                if not state["locks"].get(section, False):
                    update_game_soft_pressure_state(
                        game_id,
                        "locks",
                        section,
                        True,
                    )

            if dynamic == "final_vote_close":
                set_game_final_vote_locked(game_id, True)
                message = (
                    "*FINAL VOTING CLOSED*\n\n"
                    "All final answers are now locked. "
                    "The Killer and final scores will be revealed at 21:00."
                )

            elif dynamic == "final_reveal":
                scenario = read_game_json(
                    game_id,
                    "scenario.json",
                    default=None,
                )

                if not isinstance(scenario, dict):
                    raise ValueError(
                        "The game scenario is unavailable for final reveal."
                    )

                score_result = calculate_game_final_scores(game_id)
                reveal_text = render_reveal(
                    scenario,
                    soft_pressure_state={},
                )

                payload = {
                    "message": (
                        reveal_text
                        + "\n\n"
                        + score_result["score_text"]
                    )
                }

                result = record_game_final_reveal(
                    game_id=game_id,
                    send_at=send_at,
                    payload=payload,
                )

                if result.get("inserted"):
                    released += 1

                continue

            elif dynamic:
                skipped += 1
                continue

            else:
                message = item.get("message")

            if not isinstance(message, str) or not message.strip():
                skipped += 1
                continue

            account_id = None

            if target_type == "dm":
                account_id = str(
                    item.get("account_id") or ""
                ).strip()

                if not account_id:
                    skipped += 1
                    continue

            payload = {"message": message}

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
