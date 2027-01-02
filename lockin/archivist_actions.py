
"""Shared Archivist action catalogue and resource engine.

All five Archivist agendas use identical actions, costs and resource limits.
This module manages resource reservations and action outcomes.
"""

from copy import deepcopy
from dataclasses import asdict, dataclass
from types import MappingProxyType


class ArchivistActionError(ValueError):
    """Raised when an Archivist action or resource operation is invalid."""


@dataclass(frozen=True)
class ActionSpec:
    action_id: str
    name: str
    routine_cost: int = 0
    influence_cost: int = 0
    information_release: bool = False
    daily_limit: int | None = None


_ACTIONS = {
    "information_release": ActionSpec(
        "information_release",
        "Discretionary information release",
        routine_cost=1,
        information_release=True,
    ),
    "accelerated_information_release": ActionSpec(
        "accelerated_information_release",
        "Accelerated information release",
        influence_cost=1,
    ),
    "publish_evidence": ActionSpec(
        "publish_evidence",
        "Publish existing eligible evidence",
        routine_cost=1,
    ),
    "highlight_evidence": ActionSpec(
        "highlight_evidence",
        "Highlight published evidence",
        routine_cost=1,
    ),
    "connect_evidence": ActionSpec(
        "connect_evidence",
        "Connect two published evidence items",
        routine_cost=1,
    ),
    "procedural_announcement": ActionSpec(
        "procedural_announcement",
        "Procedural House announcement",
    ),
    "information_announcement": ActionSpec(
        "information_announcement",
        "Discretionary information announcement",
        routine_cost=1,
        information_release=True,
    ),
    "standard_challenge": ActionSpec(
        "standard_challenge",
        "Standard challenge or opportunity",
    ),
    "special_challenge": ActionSpec(
        "special_challenge",
        "Special challenge",
        influence_cost=1,
    ),
    "major_complication": ActionSpec(
        "major_complication",
        "Major complication",
        influence_cost=2,
    ),
    "major_intervention": ActionSpec(
        "major_intervention",
        "Major intervention",
        influence_cost=3,
    ),
    "structured_interaction": ActionSpec(
        "structured_interaction",
        "Structured procedural interaction",
    ),
    "insight": ActionSpec(
        "insight",
        "Insight",
        influence_cost=1,
        daily_limit=1,
    ),
}

ACTION_CATALOGUE = MappingProxyType(_ACTIONS)

ROUTINE_ACTIONS_PER_DAY = 2
STARTING_INFLUENCE = 3
DAILY_INFLUENCE_REPLENISHMENT = 1
MAX_INFLUENCE = 4
DAILY_INFORMATION_RELEASE_LIMIT = 2


class ArchivistActionLedger:
    """Manage the shared Archivist resources for one game."""

    def __init__(self, game_id):
        if not isinstance(game_id, str) or not game_id.strip():
            raise ArchivistActionError("A valid game ID is required.")

        self.game_id = game_id.strip()
        self.current_day = 0
        self.routine_remaining = 0
        self.influence = 0
        self.reservations = {}
        self.completed = {}
        self.cancelled = {}

    @staticmethod
    def _valid_day(day):
        return (
            isinstance(day, int)
            and not isinstance(day, bool)
            and 1 <= day <= 10
        )

    def start_day(self, day):
        """Start the next game day and replenish its resources."""

        if not self._valid_day(day):
            raise ArchivistActionError(
                "Game day must be between 1 and 10."
            )

        if day != self.current_day + 1:
            raise ArchivistActionError(
                "Game days must start in sequence."
            )

        if self.current_day == 0:
            self.influence = STARTING_INFLUENCE
        else:
            self.influence = min(
                MAX_INFLUENCE,
                self.influence + DAILY_INFLUENCE_REPLENISHMENT,
            )

        self.current_day = day
        self.routine_remaining = ROUTINE_ACTIONS_PER_DAY

        return self.state()

    def _daily_usage(self, action_id):
        """Count today's uses, including active reservations."""

        records = (
            list(self.reservations.values())
            + list(self.completed.values())
        )

        if action_id in (
            "information_release",
            "information_announcement",
        ):
            return sum(
                1 for item in records
                if item["day"] == self.current_day
                and ACTION_CATALOGUE[item["action_id"]].information_release
            )

        return sum(
            1 for item in records
            if item["day"] == self.current_day
            and item["action_id"] == action_id
        )

    def schedule(self, action_id, target=None):
        """Reserve resources for an action on the current day."""

        if self.current_day == 0:
            raise ArchivistActionError(
                "The first game day has not started."
            )

        spec = ACTION_CATALOGUE.get(action_id)
        if spec is None:
            raise ArchivistActionError("Unknown Archivist action.")

        if spec.information_release:
            if (
                self._daily_usage(action_id)
                >= DAILY_INFORMATION_RELEASE_LIMIT
            ):
                raise ArchivistActionError(
                    "The daily information-release limit has been reached."
                )
        elif spec.daily_limit is not None:
            if self._daily_usage(action_id) >= spec.daily_limit:
                raise ArchivistActionError(
                    "This action has reached its daily limit."
                )

        if self.routine_remaining < spec.routine_cost:
            raise ArchivistActionError(
                "Not enough routine actions remain today."
            )

        if self.influence < spec.influence_cost:
            raise ArchivistActionError(
                "Not enough influence is available."
            )

        if target is not None and (
            not isinstance(target, str) or not target.strip()
        ):
            raise ArchivistActionError("Action target must be valid.")

        self.routine_remaining -= spec.routine_cost
        self.influence -= spec.influence_cost

        reservation_id = (
            f"arch-{len(self.reservations) + len(self.completed) + len(self.cancelled) + 1}"
        )

        while (
            reservation_id in self.reservations
            or reservation_id in self.completed
            or reservation_id in self.cancelled
        ):
            reservation_id += "-next"

        self.reservations[reservation_id] = {
            "reservation_id": reservation_id,
            "game_id": self.game_id,
            "day": self.current_day,
            "action_id": action_id,
            "target": target.strip() if target else None,
            "routine_cost": spec.routine_cost,
            "influence_cost": spec.influence_cost,
            "status": "reserved",
        }

        return deepcopy(self.reservations[reservation_id])

    def _take_reservation(self, reservation_id):
        reservation = self.reservations.get(reservation_id)
        if reservation is None:
            raise ArchivistActionError(
                "Unknown active reservation."
            )
        return reservation

    def complete(self, reservation_id):
        """Complete an action and consume its reserved resources."""

        reservation = self._take_reservation(reservation_id)
        completed = deepcopy(reservation)
        completed["status"] = "completed"

        self.completed[reservation_id] = completed
        del self.reservations[reservation_id]

        return deepcopy(completed)

    def strategic_failure(self, reservation_id, reason=None):
        """Record a strategic failure without refunding resources."""

        reservation = self._take_reservation(reservation_id)
        failed = deepcopy(reservation)
        failed["status"] = "strategic_failure"
        failed["failure_reason"] = reason

        self.completed[reservation_id] = failed
        del self.reservations[reservation_id]

        return deepcopy(failed)

    def _refund(self, reservation):
        """Refund influence and only restore routine actions in their day."""

        if reservation["day"] == self.current_day:
            self.routine_remaining = min(
                ROUTINE_ACTIONS_PER_DAY,
                self.routine_remaining + reservation["routine_cost"],
            )

        self.influence = min(
            MAX_INFLUENCE,
            self.influence + reservation["influence_cost"],
        )

    def cancel(self, reservation_id, reason=None):
        """Cancel a scheduled action and refund eligible resources."""

        reservation = self._take_reservation(reservation_id)
        self._refund(reservation)

        cancelled = deepcopy(reservation)
        cancelled["status"] = "cancelled"
        cancelled["cancellation_reason"] = reason

        self.cancelled[reservation_id] = cancelled
        del self.reservations[reservation_id]

        return deepcopy(cancelled)

    def technical_failure(self, reservation_id, reason=None):
        """Refund resources when execution fails technically."""

        reservation = self._take_reservation(reservation_id)
        self._refund(reservation)

        failed = deepcopy(reservation)
        failed["status"] = "technical_failure"
        failed["failure_reason"] = reason

        self.cancelled[reservation_id] = failed
        del self.reservations[reservation_id]

        return deepcopy(failed)

    def state(self):
        """Return a copy of the current resource and action state."""

        return {
            "game_id": self.game_id,
            "current_day": self.current_day,
            "routine_remaining": self.routine_remaining,
            "influence": self.influence,
            "reservations": deepcopy(self.reservations),
            "completed": deepcopy(self.completed),
            "cancelled": deepcopy(self.cancelled),
        }

    @staticmethod
    def catalogue():
        """Return the action catalogue as serialisable dictionaries."""

        return {
            action_id: asdict(spec)
            for action_id, spec in ACTION_CATALOGUE.items()
        }
