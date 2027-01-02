
"""Persistent, game-isolated storage for Archivist action ledgers."""

from contextlib import contextmanager
from copy import deepcopy
import fcntl
from threading import RLock

from game_store import game_file, read_game_json, write_game_json
from lockin.archivist_actions import (
    ACTION_CATALOGUE,
    ArchivistActionError,
    ArchivistActionLedger,
    MAX_INFLUENCE,
    ROUTINE_ACTIONS_PER_DAY,
)


FILENAME = "archivist_actions.json"
LOCK_FILENAME = "archivist_actions.lock"
FORMAT_VERSION = 1

STORE_FIELDS = {
    "format_version",
    "game_id",
    "current_day",
    "routine_remaining",
    "influence",
    "reservations",
    "completed",
    "cancelled",
}

RECORD_FIELDS = {
    "reservation_id",
    "game_id",
    "day",
    "action_id",
    "target",
    "routine_cost",
    "influence_cost",
    "status",
}

_STORE_LOCK = RLock()


class ArchivistActionStoreError(ValueError):
    """Raised when persistent Archivist action storage is invalid."""


@contextmanager
def _game_file_lock(game_id):
    """Lock one game's action store across processes."""

    lock_path = game_file(game_id, LOCK_FILENAME)

    with lock_path.open("a", encoding="utf-8") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def _validate_game(game_id):
    manifest = read_game_json(game_id, "game_manifest.json")

    if (
        not isinstance(manifest, dict)
        or manifest.get("game_id") != str(game_id)
        or manifest.get("status") != "prepared"
    ):
        raise ArchivistActionStoreError(
            "The game must have a valid prepared manifest."
        )

    assignments = read_game_json(
        game_id,
        "player_assignments.json",
    )

    if not isinstance(assignments, list) or not assignments:
        raise ArchivistActionStoreError(
            "Game assignments are unavailable."
        )

    archivists = [
        item for item in assignments
        if isinstance(item, dict) and item.get("is_archivist") is True
    ]

    if len(archivists) != 1:
        raise ArchivistActionStoreError(
            "The game must have exactly one Archivist assignment."
        )

    return manifest


def _payload(ledger):
    state = ledger.state()

    return {
        "format_version": FORMAT_VERSION,
        "game_id": ledger.game_id,
        "current_day": state["current_day"],
        "routine_remaining": state["routine_remaining"],
        "influence": state["influence"],
        "reservations": list(state["reservations"].values()),
        "completed": list(state["completed"].values()),
        "cancelled": list(state["cancelled"].values()),
    }


def _valid_integer(value, minimum, maximum):
    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and minimum <= value <= maximum
    )


def _restore_records(
    ledger,
    payload,
    collection,
    allowed_statuses,
    seen_ids,
):
    records = payload[collection]

    if not isinstance(records, list):
        raise ArchivistActionStoreError(
            f"Saved {collection} history is invalid."
        )

    destination = getattr(ledger, collection)

    for record in records:
        if not isinstance(record, dict):
            raise ArchivistActionStoreError(
                "A saved Archivist action is invalid."
            )

        status = record.get("status")

        if status not in allowed_statuses:
            raise ArchivistActionStoreError(
                "A saved Archivist action status is invalid."
            )

        expected_fields = set(RECORD_FIELDS)

        if status in ("strategic_failure", "technical_failure"):
            expected_fields.add("failure_reason")
        elif status == "cancelled":
            expected_fields.add("cancellation_reason")

        if set(record) != expected_fields:
            raise ArchivistActionStoreError(
                "A saved Archivist action has an invalid schema."
            )

        reservation_id = record["reservation_id"]
        action_id = record["action_id"]
        day = record["day"]

        if (
            not isinstance(reservation_id, str)
            or not reservation_id.startswith("arch-")
            or reservation_id in seen_ids
        ):
            raise ArchivistActionStoreError(
                "Saved reservation IDs must be valid and unique."
            )

        if record["game_id"] != ledger.game_id:
            raise ArchivistActionStoreError(
                "A saved action belongs to another game."
            )

        if (
            not isinstance(action_id, str)
            or action_id not in ACTION_CATALOGUE
        ):
            raise ArchivistActionStoreError(
                "A saved action type is invalid."
            )

        if not _valid_integer(day, 1, ledger.current_day):
            raise ArchivistActionStoreError(
                "A saved action day is invalid."
            )

        spec = ACTION_CATALOGUE[action_id]

        if (
            type(record["routine_cost"]) is not int
            or type(record["influence_cost"]) is not int
            or record["routine_cost"] != spec.routine_cost
            or record["influence_cost"] != spec.influence_cost
        ):
            raise ArchivistActionStoreError(
                "A saved action has incorrect resource costs."
            )

        target = record["target"]

        if target is not None and (
            not isinstance(target, str) or not target.strip()
        ):
            raise ArchivistActionStoreError(
                "A saved action target is invalid."
            )

        reason_field = (
            "cancellation_reason"
            if status == "cancelled"
            else "failure_reason"
            if status in ("strategic_failure", "technical_failure")
            else None
        )

        if reason_field is not None:
            reason = record[reason_field]
            if reason is not None and not isinstance(reason, str):
                raise ArchivistActionStoreError(
                    "A saved action reason is invalid."
                )

        destination[reservation_id] = deepcopy(record)
        seen_ids.add(reservation_id)


def _restore_ledger(game_id, payload):
    if not isinstance(payload, dict) or set(payload) != STORE_FIELDS:
        raise ArchivistActionStoreError(
            "The Archivist action store has an invalid schema."
        )

    if (
        type(payload["format_version"]) is not int
        or payload["format_version"] != FORMAT_VERSION
    ):
        raise ArchivistActionStoreError(
            "The Archivist action store version is unsupported."
        )

    if payload["game_id"] != str(game_id):
        raise ArchivistActionStoreError(
            "The Archivist action store belongs to another game."
        )

    day = payload["current_day"]
    routine = payload["routine_remaining"]
    influence = payload["influence"]

    if not _valid_integer(day, 0, 10):
        raise ArchivistActionStoreError(
            "The saved game day is invalid."
        )

    if not _valid_integer(routine, 0, 2):
        raise ArchivistActionStoreError(
            "The saved routine-action balance is invalid."
        )

    if not _valid_integer(influence, 0, MAX_INFLUENCE):
        raise ArchivistActionStoreError(
            "The saved influence balance is invalid."
        )

    if day == 0 and (routine != 0 or influence != 0):
        raise ArchivistActionStoreError(
            "An unstarted game cannot have active resources."
        )

    ledger = ArchivistActionLedger(str(game_id))
    ledger.current_day = day
    ledger.routine_remaining = routine
    ledger.influence = influence

    seen_ids = set()

    _restore_records(
        ledger,
        payload,
        "reservations",
        {"reserved"},
        seen_ids,
    )

    _restore_records(
        ledger,
        payload,
        "completed",
        {"completed", "strategic_failure"},
        seen_ids,
    )

    _restore_records(
        ledger,
        payload,
        "cancelled",
        {"cancelled", "technical_failure"},
        seen_ids,
    )

    return ledger


def _save_unlocked(ledger):
    _validate_game(ledger.game_id)

    write_game_json(
        ledger.game_id,
        FILENAME,
        _payload(ledger),
    )


def create_archivist_action_ledger(game_id):
    """Create and persist a fresh action ledger for a prepared game."""

    with _STORE_LOCK:
        with _game_file_lock(game_id):
            _validate_game(game_id)

            if read_game_json(game_id, FILENAME) is not None:
                raise ArchivistActionStoreError(
                    "An Archivist action ledger already exists."
                )

            ledger = ArchivistActionLedger(str(game_id))
            _save_unlocked(ledger)
            return ledger


def load_archivist_action_ledger(game_id):
    """Load and validate one game's persistent action ledger."""

    with _STORE_LOCK:
        with _game_file_lock(game_id):
            _validate_game(game_id)
            payload = read_game_json(game_id, FILENAME)

            if payload is None:
                raise ArchivistActionStoreError(
                    "The Archivist action ledger is unavailable."
                )

            return _restore_ledger(game_id, payload)


def update_archivist_action_ledger(game_id, operation, *args, **kwargs):
    """Apply and persist one operation as a single locked update."""

    allowed_operations = {
        "start_day",
        "schedule",
        "complete",
        "strategic_failure",
        "cancel",
        "technical_failure",
    }

    if not isinstance(operation, str) or operation not in allowed_operations:
        raise ArchivistActionStoreError(
            "Unsupported Archivist ledger operation."
        )

    with _STORE_LOCK:
        with _game_file_lock(game_id):
            _validate_game(game_id)
            payload = read_game_json(game_id, FILENAME)

            if payload is None:
                raise ArchivistActionStoreError(
                    "The Archivist action ledger is unavailable."
                )

            ledger = _restore_ledger(game_id, payload)

            try:
                result = getattr(ledger, operation)(*args, **kwargs)
            except ArchivistActionError:
                raise

            _save_unlocked(ledger)

            return {
                "result": deepcopy(result),
                "state": ledger.state(),
            }
