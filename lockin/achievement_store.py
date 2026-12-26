
"""Persistent, game-isolated storage for achievement ledgers."""

from lockin.achievements import AchievementError, AchievementLedger
from game_store import read_game_json, write_game_json


FILENAME = "achievement_ledger.json"
FORMAT_VERSION = 1


def _game_assignments(game_id):
    manifest = read_game_json(game_id, "game_manifest.json")
    if (
        not isinstance(manifest, dict)
        or manifest.get("game_id") != str(game_id)
        or manifest.get("status") != "prepared"
    ):
        raise AchievementError("The game is not prepared.")

    assignments = read_game_json(game_id, "player_assignments.json")
    if not isinstance(assignments, list):
        raise AchievementError("Game assignments are unavailable.")

    guests = []
    archivists = []

    for assignment in assignments:
        if not isinstance(assignment, dict):
            raise AchievementError("A game assignment is invalid.")

        account_id = str(assignment.get("account_id") or "").strip()
        if not account_id:
            raise AchievementError("A game account assignment is missing.")

        if assignment.get("is_archivist"):
            archivists.append(account_id)
        else:
            guests.append(account_id)

    if (
        len(archivists) != 1
        or not guests
        or len(set(guests)) != len(guests)
        or archivists[0] in guests
    ):
        raise AchievementError("The game account assignments are invalid.")

    return guests, archivists[0]


def _ledger_payload(ledger):
    return {
        "format_version": FORMAT_VERSION,
        "game_id": ledger.game_id,
        "player_ids": sorted(ledger.players),
        "archivist_id": ledger.archivist_id,
        "objective_definitions": {
            category: {
                objective_id: list(criteria)
                for objective_id, criteria in objectives.items()
            }
            for category, objectives in ledger.objectives.items()
        },
        "events": [
            dict(event)
            for event in ledger.events.values()
        ],
    }


def save_achievement_ledger(ledger):
    """Persist one ledger in its own game's directory."""
    if not isinstance(ledger, AchievementLedger):
        raise AchievementError("A valid achievement ledger is required.")

    guests, archivist_id = _game_assignments(ledger.game_id)

    if set(guests) != ledger.players or archivist_id != ledger.archivist_id:
        raise AchievementError("The game assignments do not match the ledger.")

    write_game_json(
        ledger.game_id,
        FILENAME,
        _ledger_payload(ledger),
    )


def create_achievement_ledger(game_id, objective_definitions):
    """Create and persist the initial ledger for a prepared game."""
    existing = read_game_json(game_id, FILENAME)
    if existing is not None:
        raise AchievementError("An achievement ledger already exists.")

    guests, archivist_id = _game_assignments(game_id)

    ledger = AchievementLedger(
        str(game_id),
        guests,
        archivist_id,
        objective_definitions,
    )

    save_achievement_ledger(ledger)
    return ledger


def load_achievement_ledger(game_id):
    """Restore a ledger and verify it still matches the game's assignments."""
    payload = read_game_json(game_id, FILENAME)

    if not isinstance(payload, dict):
        raise AchievementError("The achievement ledger is unavailable.")

    if payload.get("format_version") != FORMAT_VERSION:
        raise AchievementError("Unsupported achievement ledger format.")

    if payload.get("game_id") != str(game_id):
        raise AchievementError("The achievement ledger belongs to another game.")

    guests, archivist_id = _game_assignments(game_id)

    if (
        set(payload.get("player_ids", [])) != set(guests)
        or payload.get("archivist_id") != archivist_id
    ):
        raise AchievementError("The saved ledger does not match game assignments.")

    ledger = AchievementLedger(
        str(game_id),
        guests,
        archivist_id,
        payload.get("objective_definitions"),
    )

    events = payload.get("events")
    if not isinstance(events, list):
        raise AchievementError("Saved achievement events are invalid.")

    for event in events:
        if not isinstance(event, dict) or event.get("game_id") != str(game_id):
            raise AchievementError("A saved achievement event is invalid.")

        try:
                restored = ledger.record(
                    event_id=event["event_id"],
                    player_id=event["player_id"],
                    category=event["category"],
                    objective_id=event["objective_id"],
                    criterion_id=event["criterion_id"],
                    source_type=event["source_type"],
                    source_id=event["source_id"],
                    occurred_at=event["occurred_at"],
                    source_metadata=event.get("source_metadata"),
                )
        except (KeyError, TypeError, ValueError) as error:
            raise AchievementError(
                "A saved achievement event could not be restored."
            ) from error

        status = event.get("status")
        verified_by = event.get("verified_by")

        if status == "verified":
            if verified_by != archivist_id:
                raise AchievementError("An event has an invalid verifier.")
            ledger.verify(restored["event_id"], archivist_id)
        elif status == "rejected":
            if verified_by != archivist_id:
                raise AchievementError("An event has an invalid reviewer.")
            ledger.reject(restored["event_id"], archivist_id)
        elif status == "pending":
            if verified_by is not None:
                raise AchievementError("A pending event has an invalid reviewer.")
        else:
            raise AchievementError("A saved event has an invalid status.")

    return ledger
