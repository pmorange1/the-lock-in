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


def _load():
    return json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}


def used_today(name, data=None):
    return (data or _load()).get(str(date.today()), {}).get(name, 0)


def ask(name):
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


def status():
    data = _load()
    return "\n".join(f"{p['name']}: {OFFICE_HOURS_QUESTIONS - used_today(p['name'], data)} left"
                     for p in PLAYERS if p["name"] != ARCHIVIST_NAME)


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "ask":
        print(ask(" ".join(sys.argv[2:])))
    else:
        print(status())
