"""House day timings (Game Bible 8; Design Standard 12) and idempotent releases.

Europe/London, so GMT/BST changes are automatic. 09:00 House opens, 12:00 main
Archivist window, 21:00 official House events close. Private conversations stay open.
"""
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

LONDON = ZoneInfo("Europe/London")
OPEN, ARCHIVIST_WINDOW, CLOSE = time(9), time(12), time(21)
DAY_THEMES = {
    1: "Gathering / Public Face",
    2: "Behind Closed Doors / Private Life",
    3: "Fractures / Secrets",
    4: "Reckoning / Unfinished Business",
    5: "Truth",
}


def house_status(now, start_date):
    """now: aware datetime. start_date: date of Day 1. Returns day number and whether House events are open."""
    local = now.astimezone(LONDON)
    day = (local.date() - start_date).days + 1
    if day < 1:
        return dict(day=0, phase="before")
    if day > 5:
        return dict(day=5, phase="after")
    t = local.time()
    phase = "overnight" if t < OPEN else ("open" if t < CLOSE else "closed")
    return dict(day=day, theme=DAY_THEMES[day], phase=phase,
                archivist_window=ARCHIVIST_WINDOW <= t < CLOSE)


def release_time(start_date, day, at=OPEN):
    """The London wall-clock moment a release is due, as an aware datetime."""
    return datetime.combine(start_date + timedelta(days=day - 1), at, LONDON)


class ReleaseLog:
    """Bound to one game and schedule version. Running a release twice does nothing the second time."""

    def __init__(self, game_id, schedule_version):
        self.game_id, self.version = game_id, schedule_version
        self.done = {}
        self.paused = False

    def key(self, release_id):
        return f"{self.game_id}:{self.version}:{release_id}"

    def run(self, release_id, deliver, game_id=None, schedule_version=None):
        if (game_id, schedule_version) != (None, None) and (game_id, schedule_version) != (self.game_id, self.version):
            raise ValueError("This release belongs to a different game or schedule version.")
        if self.paused:
            return "paused"  # resuming later must not replay anything already done
        k = self.key(release_id)
        if k in self.done:
            return "already_released"
        deliver()
        self.done[k] = True
        return "released"
