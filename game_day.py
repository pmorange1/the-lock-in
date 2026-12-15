"""Compute current game day from the schedule and calendar date."""
from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo


def schedule_dates(sched: list) -> list[str]:
    dates = []
    for e in sched or []:
        d = (e.get("send_at") or "")[:10]
        if d and d not in dates:
            dates.append(d)
    return sorted(dates)


def current_day_index(dates: list[str], today: date | None = None) -> int:
    """1-based day index. Before start -> 1; after end -> last day."""
    if not dates:
        return 1
    today = today or datetime.now(ZoneInfo("Europe/London")).date()
    today_s = today.isoformat()
    if today_s <= dates[0]:
        return 1
    if today_s >= dates[-1]:
        return len(dates)
    for i, d in enumerate(dates):
        if d == today_s:
            return i + 1
        if d > today_s:
            return max(1, i)
    return len(dates)


def day_info(sched: list, today: date | None = None) -> dict:
    dates = schedule_dates(sched)
    day = current_day_index(dates, today)
    return {
        "dates": dates,
        "current_day": day,
        "date": dates[day - 1] if dates else None,
        "total_days": len(dates) or 5,
    }
