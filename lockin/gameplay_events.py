
"""Trusted adapter layer between gameplay records and the event ledger.

Gameplay handlers must not submit arbitrary scoring events. Instead, this
service resolves an existing server-side source record through a registered
adapter and records only the safe metadata returned by that adapter.

Adapters must read authoritative server-side records. They must never use
player-submitted event metadata or copy private message/disclosure contents.
"""

from copy import deepcopy
from dataclasses import dataclass, field

from lockin.game_event_store import record_game_event


class GameplayEventServiceError(ValueError):
    """Raised when a gameplay source cannot be safely recorded."""


@dataclass(frozen=True)
class GameplayEventSource:
    """A normalized event derived from an authoritative gameplay record."""

    game_id: str
    source_type: str
    source_id: str
    actor_id: str
    event_type: str
    metadata: dict = field(default_factory=dict)

    def __post_init__(self):
        if not isinstance(self.metadata, dict):
            raise GameplayEventServiceError(
                "Gameplay source metadata must be a dictionary."
            )

        object.__setattr__(
            self,
            "metadata",
            deepcopy(self.metadata),
        )


class GameplayEventService:
    """Resolve trusted gameplay records and append their event metadata.

    Each adapter is a server-side callable with this signature:

        adapter(game_id, source_id) -> GameplayEventSource | None

    The adapter must look up the source record itself. It must derive the
    actor, event type and safe metadata from that record, not from client
    supplied values.

    No adapter is registered automatically. Gameplay cannot generate
    scoring events until its source records have a suitable trusted adapter.
    """

    def __init__(self, adapters=None, record_event=None):
        adapters = adapters or {}

        if not isinstance(adapters, dict):
            raise GameplayEventServiceError(
                "Gameplay event adapters must be a dictionary."
            )

        for source_type, adapter in adapters.items():
            if (
                not isinstance(source_type, str)
                or not source_type.strip()
                or not callable(adapter)
            ):
                raise GameplayEventServiceError(
                    "Every gameplay source adapter must be valid."
                )

        self._adapters = dict(adapters)
        self._record_event = record_event or record_game_event

        if not callable(self._record_event):
            raise GameplayEventServiceError(
                "A valid event recorder is required."
            )

    def record_source_event(self, game_id, source_type, source_id):
        """Resolve and record one successful server-side gameplay source.

        The caller supplies only the game and source reference. The adapter
        supplies the trusted actor, event type and safe metadata.
        """

        if not isinstance(game_id, str) or not game_id.strip():
            raise GameplayEventServiceError("A game ID is required.")

        if not isinstance(source_type, str) or not source_type.strip():
            raise GameplayEventServiceError("A source type is required.")

        if not isinstance(source_id, str) or not source_id.strip():
            raise GameplayEventServiceError("A source record ID is required.")

        source_type = source_type.strip()
        source_id = source_id.strip()

        adapter = self._adapters.get(source_type)

        if adapter is None:
            raise GameplayEventServiceError(
                "No trusted adapter is registered for this source type."
            )

        source = adapter(game_id, source_id)

        if source is None:
            raise GameplayEventServiceError(
                "The successful gameplay source record could not be found."
            )

        if not isinstance(source, GameplayEventSource):
            raise GameplayEventServiceError(
                "The source adapter returned an invalid record."
            )

        if source.game_id != game_id:
            raise GameplayEventServiceError(
                "The source record belongs to a different game."
            )

        if source.source_type != source_type:
            raise GameplayEventServiceError(
                "The source record type does not match its adapter."
            )

        if source.source_id != source_id:
            raise GameplayEventServiceError(
                "The source record ID does not match the requested record."
            )

        if not isinstance(source.actor_id, str) or not source.actor_id.strip():
            raise GameplayEventServiceError(
                "The source record has no valid acting player."
            )

        if not isinstance(source.event_type, str) or not source.event_type:
            raise GameplayEventServiceError(
                "The source record has no valid event type."
            )

        # The persistent store performs the final game-membership,
        # event-type, metadata and duplicate-source validation.
        return self._record_event(
            game_id=game_id,
            actor_id=source.actor_id,
            event_type=source.event_type,
            source_type=source.source_type,
            source_id=source.source_id,
            metadata=deepcopy(source.metadata),
        )
