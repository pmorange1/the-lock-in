"""Persistent, game-isolated storage for Archivist agenda events."""
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
import fcntl
from threading import RLock
from uuid import UUID
from game_store import game_file, read_game_json, write_game_json
from lockin.archivist_agenda_events import (
    ArchivistAgendaEventError,
    ArchivistAgendaEventLedger,
)
FILENAME = "archivist_agenda_events.json"
LOCK_FILENAME = "archivist_agenda_events.lock"
FORMAT_VERSION = 1
STORE_FIELDS = {
    "format_version",
    "game_id",
    "opportunities",
    "events",
}
OPPORTUNITY_FIELDS = {
    "opportunity_id",
    "opportunity_type",
    "available_at",
    "deadline_at",
    "restriction_id",
    "resolved",
}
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
_STORE_LOCK = RLock()
class ArchivistAgendaEventStoreError(ValueError):
    """Raised when persistent Archivist agenda storage is invalid."""
@contextmanager
def _game_file_lock(game_id):
    """Lock one game's agenda event store across processes."""
    lock_path = game_file(game_id, LOCK_FILENAME)
    with lock_path.open("a", encoding="utf-8") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
def _game_assignments(game_id):
    manifest = read_game_json(game_id, "game_manifest.json")
    if (
        not isinstance(manifest, dict)
        or manifest.get("game_id") != str(game_id)
    ):
        raise ArchivistAgendaEventStoreError(
            "The game manifest is invalid."
        )
    assignments = read_game_json(
        game_id,
        "player_assignments.json",
    )
    if not isinstance(assignments, list) or not assignments:
        raise ArchivistAgendaEventStoreError(
            "Game assignments are unavailable."
        )
    archivists = []
    guests = []
    for assignment in assignments:
        if not isinstance(assignment, dict):
            raise ArchivistAgendaEventStoreError(
                "A game assignment is invalid."
            )
        account_id = assignment.get("account_id")
        if not isinstance(account_id, str) or not account_id.strip():
            raise ArchivistAgendaEventStoreError(
                "A game account assignment is invalid."
            )
        account_id = account_id.strip()
        if assignment.get("is_archivist") is True:
            archivists.append(account_id)
        else:
            guests.append(account_id)
    if len(archivists) != 1:
        raise ArchivistAgendaEventStoreError(
            "The game must have exactly one Archivist assignment."
        )
    if not guests or len(guests) != len(set(guests)):
        raise ArchivistAgendaEventStoreError(
            "Guest account assignments must be distinct."
        )
    if archivists[0] in guests:
        raise ArchivistAgendaEventStoreError(
            "The Archivist cannot also be a guest."
        )
    return manifest, archivists[0], guests
def _new_ledger(game_id):
    try:
        _, archivist_id, guest_ids = _game_assignments(game_id)
        return ArchivistAgendaEventLedger(
            game_id,
            archivist_id,
            guest_ids,
        )
    except ArchivistAgendaEventError as error:
        raise ArchivistAgendaEventStoreError(str(error)) from error
def _canonical_timestamp(value):
    if not isinstance(value, str):
        raise ArchivistAgendaEventStoreError(
            "A saved timestamp is invalid."
        )
    try:
        parsed = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )
    except ValueError as error:
        raise ArchivistAgendaEventStoreError(
            "A saved timestamp is invalid."
        ) from error
    if (
        parsed.tzinfo is None
        or parsed.utcoffset() != timezone.utc.utcoffset(parsed)
        or parsed.isoformat().replace("+00:00", "Z") != value
    ):
        raise ArchivistAgendaEventStoreError(
            "Saved timestamps must use canonical UTC format."
        )
    return value
def _payload(ledger):
    opportunities = []
    for opportunity in ledger._opportunities.values():
        opportunities.append({
            "opportunity_id": opportunity["opportunity_id"],
            "opportunity_type": opportunity["opportunity_type"],
            "available_at": (
                opportunity["available_at"]
                .isoformat()
                .replace("+00:00", "Z")
            ),
            "deadline_at": (
                opportunity["deadline_at"]
                .isoformat()
                .replace("+00:00", "Z")
            ),
            "restriction_id": opportunity["restriction_id"],
            "resolved": opportunity["resolved"],
        })
    return {
        "format_version": FORMAT_VERSION,
        "game_id": ledger.game_id,
        "opportunities": opportunities,
        "events": ledger.all_events(),
    }
def _restore_opportunities(ledger, opportunities):
    if not isinstance(opportunities, list):
        raise ArchivistAgendaEventStoreError(
            "Saved opportunities are invalid."
        )
    for saved in opportunities:
        if (
            not isinstance(saved, dict)
            or set(saved) != OPPORTUNITY_FIELDS
        ):
            raise ArchivistAgendaEventStoreError(
                "A saved opportunity has an invalid schema."
            )
        if type(saved["resolved"]) is not bool:
            raise ArchivistAgendaEventStoreError(
                "A saved opportunity resolution flag is invalid."
            )
        _canonical_timestamp(saved["available_at"])
        _canonical_timestamp(saved["deadline_at"])
        try:
            ledger.register_opportunity(
                opportunity_id=saved["opportunity_id"],
                opportunity_type=saved["opportunity_type"],
                available_at=saved["available_at"],
                deadline_at=saved["deadline_at"],
                restriction_id=saved["restriction_id"],
            )
        except ArchivistAgendaEventError as error:
            raise ArchivistAgendaEventStoreError(
                f"Saved opportunity failed validation: {error}"
            ) from error
def _restore_event(ledger, saved, seen_event_ids):
    if not isinstance(saved, dict) or set(saved) != EVENT_FIELDS:
        raise ArchivistAgendaEventStoreError(
            "A saved Archivist agenda event has an invalid schema."
        )
    event_id = saved["event_id"]
    try:
        normalized_id = str(UUID(str(event_id)))
    except (TypeError, ValueError, AttributeError) as error:
        raise ArchivistAgendaEventStoreError(
            "A saved event ID is invalid."
        ) from error
    if (
        not isinstance(event_id, str)
        or normalized_id != event_id
        or event_id in seen_event_ids
    ):
        raise ArchivistAgendaEventStoreError(
            "Saved event IDs must be valid and unique."
        )
    if saved["game_id"] != ledger.game_id:
        raise ArchivistAgendaEventStoreError(
            "A saved event belongs to another game."
        )
    if saved["actor_id"] != ledger.archivist_id:
        raise ArchivistAgendaEventStoreError(
            "A saved event has an invalid Archivist actor."
        )
    occurred_at = _canonical_timestamp(saved["occurred_at"])
    metadata = saved["metadata"]
    if not isinstance(metadata, dict):
        raise ArchivistAgendaEventStoreError(
            "Saved event metadata is invalid."
        )
    event_type = saved["event_type"]
    try:
        if event_type in {
            "timely_intervention",
            "fair_access_restoration",
        }:
            expected = (
                {"opportunity_id", "restriction_id"}
                if event_type == "fair_access_restoration"
                else {"opportunity_id"}
            )
            if set(metadata) != expected:
                raise ArchivistAgendaEventStoreError(
                    "Saved opportunity event metadata is invalid."
                )
            restored = ledger.record_opportunity_resolved(
                opportunity_id=metadata["opportunity_id"],
                resolved_at=occurred_at,
                source_type=saved["source_type"],
                source_id=saved["source_id"],
                restriction_id=metadata.get("restriction_id"),
            )
        elif event_type == "archivist_obligation_accepted":
            if set(metadata) != {
                "obligation_id",
                "guest_id",
                "voluntary",
            } or metadata["voluntary"] is not True:
                raise ArchivistAgendaEventStoreError(
                    "Saved obligation event metadata is invalid."
                )
            restored = ledger.record_obligation_accepted(
                obligation_id=metadata["obligation_id"],
                guest_id=metadata["guest_id"],
                accepted_at=occurred_at,
                source_type=saved["source_type"],
                source_id=saved["source_id"],
            )
        elif event_type == "archivist_commitment_secured":
            if set(metadata) != {
                "commitment_id",
                "obligation_id",
                "guest_id",
                "voluntary",
            } or metadata["voluntary"] is not True:
                raise ArchivistAgendaEventStoreError(
                    "Saved commitment event metadata is invalid."
                )
            restored = ledger.record_commitment_secured(
                commitment_id=metadata["commitment_id"],
                obligation_id=metadata["obligation_id"],
                guest_id=metadata["guest_id"],
                committed_at=occurred_at,
                source_type=saved["source_type"],
                source_id=saved["source_id"],
            )
        else:
            raise ArchivistAgendaEventStoreError(
                "A saved Archivist agenda event type is unknown."
            )
    except ArchivistAgendaEventError as error:
        raise ArchivistAgendaEventStoreError(
            f"Saved agenda event failed validation: {error}"
        ) from error
    generated_id = restored["event_id"]
    ledger._events.pop(generated_id)
    ledger._events[event_id] = deepcopy(saved)
    seen_event_ids.add(event_id)
def _restore_ledger(game_id, stored):
    if not isinstance(stored, dict) or set(stored) != STORE_FIELDS:
        raise ArchivistAgendaEventStoreError(
            "The Archivist agenda event store has an invalid schema."
        )
    if (
        type(stored["format_version"]) is not int
        or stored["format_version"] != FORMAT_VERSION
    ):
        raise ArchivistAgendaEventStoreError(
            "The Archivist agenda event store version is unsupported."
        )
    ledger = _new_ledger(game_id)
    if stored["game_id"] != ledger.game_id:
        raise ArchivistAgendaEventStoreError(
            "The agenda event store belongs to another game."
        )
    _restore_opportunities(ledger, stored["opportunities"])
    if not isinstance(stored["events"], list):
        raise ArchivistAgendaEventStoreError(
            "Saved agenda event history is invalid."
        )
    seen_event_ids = set()
    for saved_event in stored["events"]:
        _restore_event(ledger, saved_event, seen_event_ids)
    for saved, restored in zip(
        stored["opportunities"],
        ledger._opportunities.values(),
    ):
        if saved["resolved"] != restored["resolved"]:
            raise ArchivistAgendaEventStoreError(
                "An opportunity resolution state does not match its events."
            )
    return ledger
def _load_unlocked(game_id):
    ledger = _new_ledger(game_id)
    stored = read_game_json(game_id, FILENAME)
    if stored is None:
        return ledger
    return _restore_ledger(game_id, stored)
def _save_unlocked(ledger):
    write_game_json(
        ledger.game_id,
        FILENAME,
        _payload(ledger),
    )
def create_archivist_agenda_event_ledger(game_id):
    """Create and persist a fresh agenda event ledger for one game."""
    with _STORE_LOCK:
        with _game_file_lock(game_id):
            _new_ledger(game_id)
            if read_game_json(game_id, FILENAME) is not None:
                raise ArchivistAgendaEventStoreError(
                    "An Archivist agenda event ledger already exists."
                )
            ledger = _new_ledger(game_id)
            _save_unlocked(ledger)
            return ledger
def load_archivist_agenda_event_ledger(game_id):
    """Load and validate one game's persistent agenda event history."""
    with _STORE_LOCK:
        with _game_file_lock(game_id):
            return _load_unlocked(game_id)
def update_archivist_agenda_event_ledger(
    game_id,
    operation,
    *args,
    **kwargs,
):
    """Apply and persist one validated agenda ledger operation."""
    allowed_operations = {
        "register_opportunity",
        "record_opportunity_resolved",
        "record_obligation_accepted",
        "record_commitment_secured",
    }
    if (
        not isinstance(operation, str)
        or operation not in allowed_operations
    ):
        raise ArchivistAgendaEventStoreError(
            "Unsupported Archivist agenda event operation."
        )
    with _STORE_LOCK:
        with _game_file_lock(game_id):
            manifest, _, _ = _game_assignments(game_id)
            if manifest.get("status") in CLOSED_STATUSES:
                raise ArchivistAgendaEventStoreError(
                    "This game no longer accepts agenda events."
                )
            stored = read_game_json(game_id, FILENAME)
            if stored is None:
                raise ArchivistAgendaEventStoreError(
                    "The Archivist agenda event ledger is unavailable."
                )
            ledger = _restore_ledger(game_id, stored)
            try:
                result = getattr(ledger, operation)(
                    *args,
                    **kwargs,
                )
            except ArchivistAgendaEventError as error:
                raise ArchivistAgendaEventStoreError(
                    str(error)
                ) from error
            _save_unlocked(ledger)
            return {
                "result": deepcopy(result),
                "events": ledger.all_events(),
            }
