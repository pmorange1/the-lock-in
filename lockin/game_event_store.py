
"""Persistent, game-scoped storage for trusted gameplay events.

Only server-side gameplay handlers should call record_game_event().
The store records event metadata, never message or conversation contents.
"""

from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
import fcntl
from threading import RLock
from uuid import UUID

from game_store import game_file, read_game_json, write_game_json
from lockin.game_events import GameEventError, GameEventLedger


EVENTS_FILENAME = "game_events.json"
LOCK_FILENAME = "game_events.lock"
STORE_VERSION = 1

STORE_FIELDS = {"version", "game_id", "events"}
EVENT_FIELDS = {
    "event_id",
    "game_id",
    "actor_id",
    "event_type",
    "source_type",
    "source_id",
    "occurred_at",
    "metadata",
}
CLOSED_STATUSES = {"cancelled", "closed", "void"}

# Protects operations between threads in this process.
_STORE_LOCK = RLock()


class GameEventStoreError(ValueError):
    """Raised when persistent gameplay event storage is invalid."""


@contextmanager
def _game_file_lock(game_id):
    """Lock one game's event store across all application processes."""

    lock_path = game_file(game_id, LOCK_FILENAME)

    with lock_path.open("a", encoding="utf-8") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)

        try:
            yield
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def _game_manifest(game_id):
    manifest = read_game_json(game_id, "game_manifest.json")

    if (
        not isinstance(manifest, dict)
        or manifest.get("game_id") != str(game_id)
    ):
        raise GameEventStoreError("The game manifest is invalid.")

    return manifest


def _game_players(game_id):
    """Get enrolled guest accounts from the saved game assignments."""

    _game_manifest(game_id)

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
        if not isinstance(saved, dict) or set(saved) != EVENT_FIELDS:
            raise GameEventStoreError(
                "A saved gameplay event has an invalid schema."
            )

        event_id = saved["event_id"]

        try:
            normalized_event_id = str(UUID(str(event_id)))
        except (TypeError, ValueError, AttributeError) as error:
            raise GameEventStoreError(
                "A saved event ID is invalid."
            ) from error

        if (
            not isinstance(event_id, str)
            or normalized_event_id != event_id
            or event_id in seen_event_ids
        ):
            raise GameEventStoreError(
                "Saved event IDs must be valid and unique."
            )

        if saved["game_id"] != ledger.game_id:
            raise GameEventStoreError(
                "A saved event belongs to a different game."
            )

        occurred_at = saved["occurred_at"]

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

        if (
            parsed_time.tzinfo is None
            or parsed_time.utcoffset() != timezone.utc.utcoffset(parsed_time)
            or parsed_time.isoformat(timespec="seconds").replace(
                "+00:00", "Z"
            ) != occurred_at
        ):
            raise GameEventStoreError(
                "A saved event timestamp must use canonical UTC format."
            )

        try:
            restored = ledger.record(
                actor_id=saved["actor_id"],
                event_type=saved["event_type"],
                source_type=saved["source_type"],
                source_id=saved["source_id"],
                metadata=saved["metadata"],
            )
        except GameEventError as error:
            raise GameEventStoreError(
                f"Saved gameplay event failed validation: {error}"
            ) from error

        if (
            restored["source_type"] != saved["source_type"]
            or restored["source_id"] != saved["source_id"]
        ):
            raise GameEventStoreError(
                "A saved event contains non-canonical source values."
            )

        ledger._events.pop(restored["event_id"])
        ledger._events[event_id] = deepcopy(saved)
        seen_event_ids.add(event_id)


def _load_game_event_ledger_unlocked(game_id):
    """Load and validate history while the caller holds both locks."""

    ledger = _new_ledger(game_id)
    stored = read_game_json(game_id, EVENTS_FILENAME)

    if stored is None:
        return ledger

    if not isinstance(stored, dict) or set(stored) != STORE_FIELDS:
        raise GameEventStoreError(
            "The event store has an invalid schema."
        )

    if (
        type(stored["version"]) is not int
        or stored["version"] != STORE_VERSION
    ):
        raise GameEventStoreError(
            "The event store version is not supported."
        )

    if stored["game_id"] != ledger.game_id:
        raise GameEventStoreError(
            "The event store belongs to a different game."
        )

    _restore_events(ledger, stored["events"])
    return ledger


def load_game_event_ledger(game_id):
    """Load and validate event history, including for closed games."""

    with _STORE_LOCK:
        with _game_file_lock(game_id):
            return _load_game_event_ledger_unlocked(game_id)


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
        with _game_file_lock(game_id):
            manifest = _game_manifest(game_id)

            if manifest.get("status") in CLOSED_STATUSES:
                raise GameEventStoreError(
                    "This game no longer accepts gameplay events."
                )

            # Use the private loader: the file lock is already held.
            ledger = _load_game_event_ledger_unlocked(game_id)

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
