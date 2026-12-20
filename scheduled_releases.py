
"""Automatic scheduled releases for isolated Lock-In games."""

from collections import Counter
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
    list_game_ability_events,
)
from game_store import read_game_json, verify_prepared_game
from game_scoring import calculate_game_final_scores
from build_day5_reveal import render_reveal


UK_TIME = ZoneInfo("Europe/London")


def _process_due_releases_for_games(now, game_ids):
    """Process due releases and Day 5 voting actions."""

    now = now or datetime.now(UK_TIME)

    if now.tzinfo is None:
        raise ValueError("Scheduler time must include a timezone.")

    released = 0
    skipped = 0

    for game_id in game_ids:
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

            try:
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
                    verify_prepared_game(game_id)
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
                        soft_pressure_state=get_game_soft_pressure_state(game_id),
                        planted_items_data=[
                            item["event"]["planted"]
                            for item in list_game_ability_events(game_id)
                            if isinstance(item.get("event"), dict)
                            and isinstance(item["event"].get("planted"), dict)
                        ],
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

                elif dynamic in (
                    "suspects_recap",
                    "challenge_open",
                    "challenge_result",
                ):
                    scenario = read_game_json(
                        game_id,
                        "scenario.json",
                        default=None,
                    )

                    if not isinstance(scenario, dict):
                        raise ValueError(
                            "The game scenario is unavailable for this release."
                        )

                    state = get_game_soft_pressure_state(game_id)

                    if dynamic == "suspects_recap":
                        declarations = state["suspects"]

                        if not declarations:
                            message = (
                                "*TOP SUSPECTS — RECORDED*\n\n"
                                "No declarations were recorded."
                            )
                        else:
                            tally = Counter(
                                name
                                for pair in declarations.values()
                                for name in pair
                            )
                            lines = [
                                f"• {player}: {pair[0]} and {pair[1]}"
                                for player, pair in declarations.items()
                            ]
                            top = ", ".join(
                                f"{name} ({count})"
                                for name, count in tally.most_common(3)
                            )
                            message = (
                                "*TOP SUSPECTS — RECORDED*\n\n"
                                + "\n".join(lines)
                                + f"\n\n*Most named:* {top}"
                                + "\n\n_These are on the record. "
                                "They come back on Day 5._"
                            )

                    elif dynamic == "challenge_open":
                        evidence = scenario.get("evidence")

                        if not isinstance(evidence, list):
                            raise ValueError(
                                "The game's public evidence list is invalid."
                            )

                        available = [
                            item for item in evidence
                            if isinstance(item, dict)
                            and isinstance(item.get("day"), int)
                            and not isinstance(item.get("day"), bool)
                            and item["day"] <= 4
                            and isinstance(item.get("no"), int)
                            and isinstance(item.get("title"), str)
                        ]

                        if not available:
                            raise ValueError(
                                "No eligible public evidence was found."
                            )

                        evidence_lines = "\n".join(
                            f"E{item['no']}. {item['title']}"
                            for item in available
                        )

                        message = (
                            "*DAY 4 — EVIDENCE CHALLENGE*\n\n"
                            "One piece of public evidence may be misleading, "
                            "planted or unreliable. Vote for the *one* you "
                            "trust least before *20:30*.\n\n"
                            + evidence_lines
                            + "\n\n_The Archivist may comment but does not "
                            "have to confirm or deny._"
                        )

                    else:
                        votes = state["challenge"]

                        if not votes:
                            message = (
                                "*EVIDENCE CHALLENGE — RESULT*\n\n"
                                "No votes were recorded."
                            )
                        else:
                            tally = Counter(votes.values())
                            evidence_titles = {
                                item["no"]: item["title"]
                                for item in scenario.get("evidence", [])
                                if isinstance(item, dict)
                                and isinstance(item.get("no"), int)
                                and isinstance(item.get("title"), str)
                            }
                            highest = max(tally.values())
                            winners = [
                                number
                                for number, count in tally.items()
                                if count == highest
                            ]
                            lines = [
                                f"E{number} "
                                f"{evidence_titles.get(number, 'Unknown evidence')}: "
                                f"{count} vote(s)"
                                for number, count in tally.most_common()
                            ]
                            message = (
                                "*EVIDENCE CHALLENGE — RESULT*\n\n"
                                + "\n".join(lines)
                                + "\n\n*Most challenged:* "
                                + ", ".join(f"E{number}" for number in winners)
                                + ".\n\n_Whether the group was right is "
                                "revealed on Day 5._"
                            )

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

            except Exception as error:
                print(
                    f"Scheduled release error for game "
                    f"{game_id}, item "
                    f"{item.get('id', 'unknown')}: {error}"
                )
                skipped += 1
                continue

    return {
        "released": released,
        "skipped": skipped,
    }


def process_due_releases(now=None):
    """Process each started game independently."""

    now = now or datetime.now(UK_TIME)

    if now.tzinfo is None:
        raise ValueError("Scheduler time must include a timezone.")

    totals = {
        "released": 0,
        "skipped": 0,
    }

    for game_id in list_started_game_ids():
        try:
            result = _process_due_releases_for_games(
                now,
                [game_id],
            )

            totals["released"] += result["released"]
            totals["skipped"] += result["skipped"]

        except Exception as error:
            print(
                f"Scheduled release error for game "
                f"{game_id}: {error}"
            )
            totals["skipped"] += 1

    return totals
