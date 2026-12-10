"""Tracks Archivist office-hours questions so you can enforce the daily limit.

  python office_hours.py ask "Sophie Bowell"   # logs one question for today
  python office_hours.py status                # who has how many left today
"""
import json
import sys
from datetime import date
from pathlib import Path

from game_config import ARCHIVIST_NAME, OFFICE_HOURS_QUESTIONS, PLAYERS

STATE = Path("office_hours.json")
LOG = Path("office_hours_log.json")


def _load():
    return json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}


def _load_log():
    return json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else []


def used_today(name, data=None):
    return (data or _load()).get(str(date.today()), {}).get(name, 0)


def remaining(name, data=None):
    return max(0, OFFICE_HOURS_QUESTIONS - used_today(name, data))


def ask(name):
    """Legacy counter-only ask."""
    names = [p["name"] for p in PLAYERS if p["name"] != ARCHIVIST_NAME]
    match = next((n for n in names if n.lower() == name.lower()), None)
    if not match:
        return f"Unknown player {name!r}. Players: {', '.join(names)}"
    data = _load()
    today = data.setdefault(str(date.today()), {})
    if today.get(match, 0) >= OFFICE_HOURS_QUESTIONS:
        return f"{match} has used all {OFFICE_HOURS_QUESTIONS} questions today. Decline politely."
    today[match] = today.get(match, 0) + 1
    STATE.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return f"{match}: question {today[match]} of {OFFICE_HOURS_QUESTIONS} logged."


def ask_question(player_name: str, question: str, scenario: dict | None = None) -> dict:
    """Record a player office-hours question for the GM to answer."""
    q = (question or "").strip()
    if not q:
        raise ValueError("Write a question first.")
    if len(q) > 800:
        raise ValueError("Keep questions under 800 characters.")

    if scenario:
        arch = scenario.get("archivist", {}).get("role")
        names = [p["name"] for r, p in scenario.get("players", {}).items() if r != arch]
    else:
        names = [p["name"] for p in PLAYERS if p["name"] != ARCHIVIST_NAME]

    match = next((n for n in names if n.lower() == player_name.lower()), None)
    if not match:
        raise ValueError(f"Unknown player {player_name!r}.")

    data = _load()
    today_key = str(date.today())
    today = data.setdefault(today_key, {})
    used = today.get(match, 0)
    if used >= OFFICE_HOURS_QUESTIONS:
        raise ValueError(f"No office-hours questions left today ({OFFICE_HOURS_QUESTIONS} max).")

    today[match] = used + 1
    STATE.write_text(json.dumps(data, indent=2), encoding="utf-8")

    from datetime import datetime, timezone
    log = _load_log()
    entry = {
        "id": len(log),
        "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "day_key": today_key,
        "player": match,
        "question": q,
        "status": "pending",
        "answer": None,
    }
    log.append(entry)
    LOG.write_text(json.dumps(log, indent=2), encoding="utf-8")

    return {
        "ok": True,
        "message": f"Question {today[match]} of {OFFICE_HOURS_QUESTIONS} sent to the Archivist.",
        "remaining": OFFICE_HOURS_QUESTIONS - today[match],
        "question": q,
    }


def list_questions(limit: int = 50) -> list:
    log = _load_log()
    return list(reversed(log[-limit:]))


def answer_question(qid: int, answer: str) -> dict:
    """Mark a log entry answered by id."""
    a = (answer or "").strip()
    if not a:
        raise ValueError("Write an answer first.")
    log = _load_log()
    if not log:
        raise ValueError("No questions logged.")
    entry_i = next((i for i, e in enumerate(log) if e.get("id") == qid), None)
    if entry_i is None:
        if 0 <= qid < len(log):
            entry_i = qid
        else:
            raise ValueError("Question not found.")
    entry = log[entry_i]
    entry["status"] = "answered"
    entry["answer"] = a
    from datetime import datetime, timezone
    entry["answered_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    log[entry_i] = entry
    LOG.write_text(json.dumps(log, indent=2), encoding="utf-8")
    return entry


def player_history(player_name: str) -> list:
    log = _load_log()
    return [e for e in log if e.get("player", "").lower() == player_name.lower()][-20:]


def status():
    data = _load()
    return "\n".join(
        f"{p['name']}: {OFFICE_HOURS_QUESTIONS - used_today(p['name'], data)} left"
        for p in PLAYERS if p["name"] != ARCHIVIST_NAME
    )


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "ask":
        print(ask(" ".join(sys.argv[2:])))
    else:
        print(status())
