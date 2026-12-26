
"""Achievement event ledger for The Lock-In.

Stores objective-scoring evidence as metadata and source references only.
It never stores private message contents or subjective assessments.
"""

from copy import deepcopy

from lockin.achievement_events import (
    AchievementEventError,
    validate_personal_event,
)


class AchievementError(ValueError):
    """Raised when an achievement event is invalid."""


class AchievementLedger:
    """Record and verify distinct events against predefined criteria."""

    CATEGORIES = {"role", "personal"}
    STATUSES = {"pending", "verified", "rejected"}

    def __init__(
        self, game_id, player_ids, archivist_id, objective_definitions
    ):
        if not isinstance(game_id, str) or not game_id.strip():
            raise AchievementError("A valid game ID is required.")

        if not isinstance(archivist_id, str) or not archivist_id.strip():
            raise AchievementError("A valid Archivist ID is required.")

        try:
            players = list(player_ids)
            self.players = set(players)
        except (TypeError, ValueError):
            raise AchievementError("Valid game player IDs are required.")

        if (
            not self.players
            or any(
                not isinstance(player, str) or not player.strip()
                for player in players
            )
            or len(self.players) != len(players)
        ):
            raise AchievementError(
                "Valid, distinct game player IDs are required."
            )

        if archivist_id in self.players:
            raise AchievementError("The Archivist cannot also be a guest.")

        self.game_id = game_id
        self.archivist_id = archivist_id
        self.objectives = self._validate_definitions(objective_definitions)
        self.events = {}
        self._used_source_events = set()

    @classmethod
    def _validate_definitions(cls, definitions):
        if not isinstance(definitions, dict):
            raise AchievementError("Objective definitions are required.")

        clean = {}
        for category, objectives in definitions.items():
            if category not in cls.CATEGORIES:
                raise AchievementError("Unknown objective category.")
            if not isinstance(objectives, dict):
                raise AchievementError(
                    "Objective definitions must be a dictionary."
                )

            clean[category] = {}
            for objective_id, criteria in objectives.items():
                if (
                    not isinstance(objective_id, str)
                    or not objective_id.strip()
                ):
                    raise AchievementError("Invalid objective ID.")

                if not isinstance(criteria, (tuple, list)) or not criteria:
                    raise AchievementError(
                        "Every objective needs defined criteria."
                    )

                if len(criteria) > 2:
                    raise AchievementError(
                        "An objective can have at most two criteria."
                    )

                if any(
                    not isinstance(item, str) or not item.strip()
                    for item in criteria
                ):
                    raise AchievementError("Invalid objective criterion.")

                if len(set(criteria)) != len(criteria):
                    raise AchievementError(
                        "Objective criteria must be distinct."
                    )

                clean[category][objective_id] = tuple(criteria)

        return clean

    def record(
        self,
        event_id,
        player_id,
        category,
        objective_id,
        criterion_id,
        source_type,
        source_id,
        occurred_at,
        source_metadata=None,
    ):
        """Record one pending achievement event using metadata only."""
        if not isinstance(event_id, str) or not event_id.strip():
            raise AchievementError("A unique event ID is required.")

        if event_id in self.events:
            raise AchievementError("This achievement event already exists.")

        if player_id not in self.players:
            raise AchievementError("Player is not part of this game.")

        if category not in self.CATEGORIES:
            raise AchievementError("Unknown objective category.")

        objective = self.objectives.get(category, {}).get(objective_id)
        if objective is None or criterion_id not in objective:
            raise AchievementError(
                "Criterion is not defined for this objective."
            )

        if not isinstance(source_type, str) or not source_type.strip():
            raise AchievementError("A source record type is required.")

        if not isinstance(source_id, str) or not source_id.strip():
            raise AchievementError("A source record ID is required.")

        if not isinstance(occurred_at, str) or not occurred_at.strip():
            raise AchievementError("An event timestamp is required.")

        if category == "personal":
            try:
                validate_personal_event(
                    objective_id,
                    criterion_id,
                    source_type,
                    source_metadata,
                )
            except AchievementEventError as error:
                raise AchievementError(str(error)) from error
        elif source_metadata is not None:
            if not isinstance(source_metadata, dict):
                raise AchievementError(
                    "Source metadata must be a dictionary."
                )

        source_key = (source_type, source_id)
        if source_key in self._used_source_events:
            raise AchievementError(
                "A source event cannot be counted more than once."
            )

        record = {
            "event_id": event_id,
            "game_id": self.game_id,
            "player_id": player_id,
            "category": category,
            "objective_id": objective_id,
            "criterion_id": criterion_id,
            "source_type": source_type,
            "source_id": source_id,
            "source_metadata": deepcopy(source_metadata),
            "occurred_at": occurred_at,
            "status": "pending",
            "verified_by": None,
        }

        self.events[event_id] = record
        self._used_source_events.add(source_key)
        return deepcopy(record)

    def _check_archivist(self, archivist_id):
        if archivist_id != self.archivist_id:
            raise AchievementError(
                "Only this game's assigned Archivist can verify events."
            )

    def verify(self, event_id, archivist_id):
        """Verify a pending event as the assigned Archivist."""
        self._check_archivist(archivist_id)

        record = self.events.get(event_id)
        if record is None:
            raise AchievementError("Unknown achievement event.")

        if record["status"] != "pending":
            raise AchievementError("Only pending events can be verified.")

        record["status"] = "verified"
        record["verified_by"] = archivist_id
        return deepcopy(record)

    def reject(self, event_id, archivist_id):
        """Reject a pending event without deleting its audit record."""
        self._check_archivist(archivist_id)

        record = self.events.get(event_id)
        if record is None:
            raise AchievementError("Unknown achievement event.")

        if record["status"] != "pending":
            raise AchievementError("Only pending events can be rejected.")

        record["status"] = "rejected"
        record["verified_by"] = archivist_id
        return deepcopy(record)

    def objective_points(self, player_id, category, objective_id):
        """Return 0, 1 or 2 based on distinct verified criteria."""
        if player_id not in self.players:
            raise AchievementError("Player is not part of this game.")

        if category not in self.CATEGORIES:
            raise AchievementError("Unknown objective category.")

        criteria = self.objectives.get(category, {}).get(objective_id)
        if criteria is None:
            raise AchievementError("Unknown objective.")

        achieved = {
            event["criterion_id"]
            for event in self.events.values()
            if event["player_id"] == player_id
            and event["category"] == category
            and event["objective_id"] == objective_id
            and event["status"] == "verified"
        }

        return min(len(achieved), 2)

    def player_records(self, player_id):
        """Return metadata records for one guest, without private content."""
        if player_id not in self.players:
            raise AchievementError("Player is not part of this game.")

        return [
            deepcopy(record)
            for record in self.events.values()
            if record["player_id"] == player_id
        ]
