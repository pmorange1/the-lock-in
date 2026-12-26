
"""Persistent, game-scoped storage for trusted gameplay events.

Only server-side gameplay handlers should call record_game_event().
The store records event metadata, never message or conversation contents.
"""

from copy import deepcopy
from datetime import datetime
from threading import RLock
from uuid import UUID

from game_store import read_game_json, write_game_json
from lockin.game_events import GameEventError, GameEventLedger


EVENTS_FILENAME = "game_events.json"
STORE_VERSION = 1

# Protects read-modify-write operations within this application process.
_STORE_LOCK = RLock()


class GameEventStoreError(ValueError):
    """Raised when persistent gameplay event storage is invalid."""


def _game_players(game_id):
    """Get the enrolled guest accounts from the saved game assignments."""

    manifest = read_game_json(game_id, "game_manifest.json")

    if (
        not isinstance(manifest, dict)
        or manifest.get("game_id") != str(game_id)
    ):
        raise GameEventStoreError("The game manifest is invalid.")

    if manifest.get("status") in {"cancelled", "closed", "void"}:
        raise GameEventStoreError("This game no longer accepts gameplay events.")

    assignments = read_game_json(game_id, "player_assignments.json")

    if not isinstance(assignments, list) or not assignments:
        raise GameEventStoreError("The game assignments are unavailable.")

    players = []
    archivist_count = 0

    for assignment in assignments:
        if not isinstance(assignment, dict):
            raise GameEventStoreError("A game assignment is invalid.")

        if assignment.get("is_archivist"):
            archivist_count += 1
            continue

        account_id = assignment.get("account_id")

        if not isinstance(account_id, str) or not account_id.strip():
            raise GameEventStoreError("A guest account assignment is invalid.")

        players.append(account_id.strip())

    if not players or len(players) != len(set(players)):
        raise GameEventStoreError(
            "Guest account assignments must be distinct."
        )

    if archivist_count != 1:
        raise GameEventStoreError(
            "The game must have exactly one Archivist assignment."
        )

    return players


def _new_ledger(game_id):
    """Create an empty ledger using the game's saved assignments."""

    try:
        return GameEventLedger(game_id, _game_players(game_id))
    except GameEventError as error:
        raise GameEventStoreError(str(error)) from error


def _restore_events(ledger, stored_events):
    """Validate and restore saved events without changing their identities."""

    if not isinstance(stored_events, list):
        raise GameEventStoreError("The saved event history is invalid.")

    seen_event_ids = set()

    for saved in stored_events:
        if not isinstance(saved, dict):
            raise GameEventStoreError("A saved gameplay event is invalid.")

        event_id = saved.get("event_id")

        try:
            normalized_event_id = str(UUID(str(event_id)))
        except (TypeError, ValueError, AttributeError) as error:
            raise GameEventStoreError(
                "A saved event ID is invalid."
            ) from error

        if normalized_event_id != event_id or event_id in seen_event_ids:
            raise GameEventStoreError(
                "Saved event IDs must be valid and unique."
            )

        if saved.get("game_id") != ledger.game_id:
            raise GameEventStoreError(
                "A saved event belongs to a different game."
            )

        occurred_at = saved.get("occurred_at")

        if not isinstance(occurred_at, str):
            raise GameEventStoreError("A saved event timestamp is invalid.")

        try:
            parsed_time = datetime.fromisoformat(
                occurred_at.replace("Z", "+00:00")
            )
        except ValueError as error:
            raise GameEventStoreError(
                "A saved event timestamp is invalid."
            ) from error

        if parsed_time.tzinfo is None:
            raise GameEventStoreError(
                "A saved event timestamp must include a timezone."
            )

        try:
            restored = ledger.record(
                actor_id=saved.get("actor_id"),
                event_type=saved.get("event_type"),
                source_type=saved.get("source_type"),
                source_id=saved.get("source_id"),
                metadata=saved.get("metadata"),
            )
        except GameEventError as error:
            raise GameEventStoreError(
                f"Saved gameplay event failed validation: {error}"
            ) from error

        # Keep the original event ID and timestamp after validation.
        ledger._events.pop(restored["event_id"])
        ledger._events[event_id] = deepcopy(saved)
        seen_event_ids.add(event_id)


def load_game_event_ledger(game_id):
    """Load and validate the persistent event history for one game."""

    with _STORE_LOCK:
        ledger = _new_ledger(game_id)
        stored = read_game_json(game_id, EVENTS_FILENAME)

        if stored is None:
            return ledger

        if not isinstance(stored, dict):
            raise GameEventStoreError("The event store is invalid.")

        if stored.get("version") != STORE_VERSION:
            raise GameEventStoreError(
                "The event store version is not supported."
            )

        if stored.get("game_id") != ledger.game_id:
            raise GameEventStoreError(
                "The event store belongs to a different game."
            )

        _restore_events(ledger, stored.get("events"))
        return ledger


def record_game_event(
    game_id,
    actor_id,
    event_type,
    source_type,
    source_id,
    metadata=None,
):
    """Validate, append and persist one successful gameplay event.

    actor_id must come from the authenticated server-side request context.
    source_id must refer to a successful server-side gameplay operation.
    Neither value should be trusted merely because a client supplied it.
    """

    with _STORE_LOCK:
        ledger = load_game_event_ledger(game_id)

        try:
            event = ledger.record(
                actor_id=actor_id,
                event_type=event_type,
                source_type=source_type,
                source_id=source_id,
                metadata=metadata,
            )
        except GameEventError as error:
            raise GameEventStoreError(str(error)) from error

        stored = {
            "version": STORE_VERSION,
            "game_id": ledger.game_id,
            "events": ledger.all_events(),
        }

        write_game_json(game_id, EVENTS_FILENAME, stored)
        return deepcopy(event)
