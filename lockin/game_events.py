
"""Trusted, append-only gameplay event records for The Lock-In.

This is an internal server service. It records event metadata only:
never message contents, private conversation text or transcripts.

Only successful server-side gameplay handlers should call record().
There is deliberately no player-facing or Archivist-facing review workflow.
"""

from copy import deepcopy
from datetime import datetime, timezone
from math import isfinite
from uuid import UUID, uuid4


class GameEventError(ValueError):
    """Raised when a gameplay event is invalid."""


EVENT_TYPES = {
    "ability_used",
    "evidence_discovery",
    "evidence_challenge",
    "evidence_concealment",
    "disclosure",
    "commitment_proposed",
    "commitment_confirmed",
    "commitment_renegotiated",
    "commitment_breached",
    "accusation",
    "perk_used",
    "protection_action",
    "control_transfer",
    "proposal",
    "confrontation",
    "formal_grievance",
    "recovery_claim",
    "redress_claim",
    "alliance_proposal",
    "personal_commitment",
    "rumour_created",
    "observation_shared",
    "scheme_action",
    "promise_action",
    "pressure_event",
    "mediation_stage",
    "investigation_action",
    "item_action",
    "misdirection_created",
    "confidence_action",
}

FORBIDDEN_METADATA_KEYS = {
    "content",
    "text",
    "message",
    "messages",
    "body",
    "transcript",
    "conversation",
    "conversation_text",
    "private_message",
    "private_messages",
}


class GameEventLedger:
    """Record trusted gameplay events for one game."""

    def __init__(self, game_id, player_ids):
        try:
            self.game_id = str(UUID(str(game_id)))
        except (TypeError, ValueError, AttributeError) as error:
            raise GameEventError("A valid game ID is required.") from error

        try:
            players = list(player_ids)
        except TypeError as error:
            raise GameEventError("Game players are required.") from error

        if (
            not players
            or any(
                not isinstance(player, str) or not player.strip()
                for player in players
            )
            or len(set(players)) != len(players)
        ):
            raise GameEventError(
                "Game players must be valid, distinct account IDs."
            )

        self.players = frozenset(players)
        self._events = {}
        self._used_sources = set()

    @property
    def events(self):
        """Return a copy; callers cannot mutate the stored event history."""
        return deepcopy(self._events)

    @classmethod
    def _validate_metadata(cls, metadata):
        if metadata is None:
            return {}

        if not isinstance(metadata, dict):
            raise GameEventError("Event metadata must be a dictionary.")

        def validate_value(value, depth=0):
            if depth > 4:
                raise GameEventError("Event metadata is too deeply nested.")

            if value is None or isinstance(value, (bool, int)):
                return

            if isinstance(value, float):
                if not isfinite(value):
                    raise GameEventError("Invalid numeric metadata value.")
                return

            if isinstance(value, str):
                if len(value) > 256:
                    raise GameEventError("Event metadata value is too long.")
                return

            if isinstance(value, list):
                if len(value) > 20:
                    raise GameEventError("Event metadata list is too large.")
                for item in value:
                    validate_value(item, depth + 1)
                return

            if isinstance(value, dict):
                if len(value) > 20:
                    raise GameEventError("Event metadata object is too large.")

                for key, item in value.items():
                    if not isinstance(key, str) or not key.strip():
                        raise GameEventError("Invalid metadata field name.")

                    if key.strip().lower() in FORBIDDEN_METADATA_KEYS:
                        raise GameEventError(
                            "Private message or conversation content "
                            "cannot be recorded."
                        )

                    validate_value(item, depth + 1)
                return

            raise GameEventError("Event metadata must contain JSON values.")

        if len(metadata) > 20:
            raise GameEventError("Event metadata object is too large.")

        validate_value(metadata)
        return deepcopy(metadata)

    def record(
        self,
        actor_id,
        event_type,
        source_type,
        source_id,
        metadata=None,
    ):
        """Append one event after its gameplay operation has succeeded."""

        if not isinstance(actor_id, str) or actor_id not in self.players:
            raise GameEventError("The actor is not assigned to this game.")

        if not isinstance(event_type, str) or event_type not in EVENT_TYPES:
            raise GameEventError("Unknown gameplay event type.")

        if not isinstance(source_type, str) or not source_type.strip():
            raise GameEventError("A source type is required.")

        if not isinstance(source_id, str) or not source_id.strip():
            raise GameEventError("A source record ID is required.")

        source_key = (source_type.strip(), source_id.strip())
        if source_key in self._used_sources:
            raise GameEventError(
                "A gameplay source record cannot be registered twice."
            )

        clean_metadata = self._validate_metadata(metadata)

        event_id = str(uuid4())
        event = {
            "event_id": event_id,
            "game_id": self.game_id,
            "actor_id": actor_id,
            "event_type": event_type,
            "source_type": source_type.strip(),
            "source_id": source_id.strip(),
            "occurred_at": (
                datetime.now(timezone.utc)
                .isoformat(timespec="seconds")
                .replace("+00:00", "Z")
            ),
            "metadata": clean_metadata,
        }

        self._events[event_id] = event
        self._used_sources.add(source_key)
        return deepcopy(event)

    def get(self, event_id):
        """Return one event without exposing the stored mutable object."""
        event = self._events.get(event_id)
        return deepcopy(event) if event is not None else None

    def events_for(self, actor_id):
        """Return metadata-only events belonging to one assigned player."""
        if not isinstance(actor_id, str) or actor_id not in self.players:
            raise GameEventError("The player is not assigned to this game.")

        return [
            deepcopy(event)
            for event in self._events.values()
            if event["actor_id"] == actor_id
        ]

    def all_events(self):
        """Return a defensive copy of the complete event history."""
        return deepcopy(list(self._events.values()))

    def has_source(self, source_type, source_id):
        """Check whether a source record has already been registered."""
        return (source_type, source_id) in self._used_sources
