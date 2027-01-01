
"""Persistent, game-scoped Archivist offers and guest responses.

Only structured offer metadata is stored. No messages, conversation content,
or free-text commitment terms are recorded.
"""

from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
import fcntl
import json
from threading import RLock
from uuid import UUID, uuid4

from game_store import game_file, read_game_json, write_game_json


FILENAME = "archivist_interactions.json"
LOCK_FILENAME = "archivist_interactions.lock"
FORMAT_VERSION = 1

OFFER_TYPES = frozenset({
    "procedural_clarification",
    "existing_release_enquiry",
    "procedural_challenge",
    "gameplay_opportunity",
})

STORE_FIELDS = {
    "format_version",
    "game_id",
    "offers",
}

OFFER_FIELDS = {
    "offer_id",
    "game_id",
    "archivist_account_id",
    "recipient_account_id",
    "offer_type",
    "status",
    "created_at",
    "responded_at",
}

_STORE_LOCK = RLock()


class ArchivistInteractionStoreError(ValueError):
    """Raised when an Archivist interaction is invalid."""


def _now():
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


@contextmanager
def _game_file_lock(game_id):
    lock_path = game_file(game_id, LOCK_FILENAME)

    with lock_path.open("a", encoding="utf-8") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def _assignments(game_id):
    try:
        canonical_id = str(UUID(str(game_id)))
    except (TypeError, ValueError, AttributeError) as error:
        raise ArchivistInteractionStoreError(
            "A valid game ID is required."
        ) from error

    manifest = read_game_json(
        canonical_id,
        "game_manifest.json",
    )
    assignments = read_game_json(
        canonical_id,
        "player_assignments.json",
    )

    if (
        not isinstance(manifest, dict)
        or manifest.get("game_id") != canonical_id
    ):
        raise ArchivistInteractionStoreError(
            "The game manifest is invalid."
        )

    if not isinstance(assignments, list) or not assignments:
        raise ArchivistInteractionStoreError(
            "Game assignments are unavailable."
        )

    archivists = []
    guests = set()

    for item in assignments:
        if not isinstance(item, dict):
            raise ArchivistInteractionStoreError(
                "A game assignment is invalid."
            )

        account_id = item.get("account_id")

        if not isinstance(account_id, str) or not account_id.strip():
            raise ArchivistInteractionStoreError(
                "A game account assignment is invalid."
            )

        account_id = account_id.strip()

        if item.get("is_archivist") is True:
            archivists.append(account_id)
        elif item.get("is_archivist") is False:
            guests.add(account_id)
        else:
            raise ArchivistInteractionStoreError(
                "A game assignment has an invalid role."
            )

    if len(archivists) != 1:
        raise ArchivistInteractionStoreError(
            "The game must have exactly one Archivist."
        )

    if not guests or archivists[0] in guests:
        raise ArchivistInteractionStoreError(
            "The game guest assignments are invalid."
        )

    return canonical_id, archivists[0], guests


def _empty_store(game_id):
    return {
        "format_version": FORMAT_VERSION,
        "game_id": game_id,
        "offers": [],
    }


def _restore(game_id, payload):
    if not isinstance(payload, dict) or set(payload) != STORE_FIELDS:
        raise ArchivistInteractionStoreError(
            "The interaction store has an invalid schema."
        )

    if (
        type(payload["format_version"]) is not int
        or payload["format_version"] != FORMAT_VERSION
    ):
        raise ArchivistInteractionStoreError(
            "The interaction store version is unsupported."
        )

    if payload["game_id"] != game_id:
        raise ArchivistInteractionStoreError(
            "The interaction store belongs to another game."
        )

    offers = payload["offers"]

    if not isinstance(offers, list):
        raise ArchivistInteractionStoreError(
            "Saved offers are invalid."
        )

    _, archivist_id, guest_ids = _assignments(game_id)
    seen_ids = set()

    for offer in offers:
        if not isinstance(offer, dict) or set(offer) != OFFER_FIELDS:
            raise ArchivistInteractionStoreError(
                "A saved offer has an invalid schema."
            )

        offer_id = offer["offer_id"]

        if (
            not isinstance(offer_id, str)
            or not offer_id
            or offer_id in seen_ids
        ):
            raise ArchivistInteractionStoreError(
                "Saved offer IDs must be valid and unique."
            )

        if offer["game_id"] != game_id:
            raise ArchivistInteractionStoreError(
                "A saved offer belongs to another game."
            )

        if offer["archivist_account_id"] != archivist_id:
            raise ArchivistInteractionStoreError(
                "A saved offer has an invalid Archivist."
            )

        if offer["recipient_account_id"] not in guest_ids:
            raise ArchivistInteractionStoreError(
                "A saved offer has an invalid recipient."
            )

        if offer["offer_type"] not in OFFER_TYPES:
            raise ArchivistInteractionStoreError(
                "A saved offer type is invalid."
            )

        status = offer["status"]

        if status not in {"pending", "accepted", "declined"}:
            raise ArchivistInteractionStoreError(
                "A saved offer status is invalid."
            )

        created_at = offer["created_at"]
        responded_at = offer["responded_at"]

        if not isinstance(created_at, str) or not created_at:
            raise ArchivistInteractionStoreError(
                "A saved offer timestamp is invalid."
            )

        try:
            parsed_created_at = datetime.fromisoformat(
                created_at.replace("Z", "+00:00")
            )
            if parsed_created_at.tzinfo is None:
                raise ValueError("Timestamp must include a timezone.")
        except ValueError as error:
            raise ArchivistInteractionStoreError(
                "A saved offer timestamp is invalid."
            ) from error
        except ValueError as error:
            raise ArchivistInteractionStoreError(
                "A saved offer timestamp is invalid."
            ) from error

        if status == "pending" and responded_at is not None:
            raise ArchivistInteractionStoreError(
                "A pending offer cannot have a response timestamp."
            )

        if status in {"accepted", "declined"}:
            if not isinstance(responded_at, str) or not responded_at:
                raise ArchivistInteractionStoreError(
                    "A responded offer needs a response timestamp."
                )

                    try:
                parsed_responded_at = datetime.fromisoformat(
                    responded_at.replace("Z", "+00:00")
                )
                if parsed_responded_at.tzinfo is None:
                    raise ValueError("Timestamp must include a timezone.")
            except ValueError as error:
                raise ArchivistInteractionStoreError(
                    "A response timestamp is invalid."
                ) from error    

        seen_ids.add(offer_id)

    return deepcopy(payload)


def _load_unlocked(game_id):
    payload = read_game_json(game_id, FILENAME)

    if payload is None:
        return _empty_store(game_id)

    return _restore(game_id, payload)


def _save_unlocked(game_id, payload):
    write_game_json(game_id, FILENAME, payload)


def create_archivist_offer(
    game_id,
    archivist_account_id,
    recipient_account_id,
    offer_type,
):
    """Create a structured offer for one assigned guest."""

    with _STORE_LOCK:
        with _game_file_lock(game_id):
            canonical_id, expected_archivist, guest_ids = (
                _assignments(game_id)
            )

            if archivist_account_id != expected_archivist:
                raise ArchivistInteractionStoreError(
                    "Only this game's Archivist can create an offer."
                )

            if recipient_account_id not in guest_ids:
                raise ArchivistInteractionStoreError(
                    "The recipient is not a guest in this game."
                )

            if offer_type not in OFFER_TYPES:
                raise ArchivistInteractionStoreError(
                    "This offer type is not supported."
                )

            payload = _load_unlocked(canonical_id)

            offer = {
                "offer_id": str(uuid4()),
                "game_id": canonical_id,
                "archivist_account_id": expected_archivist,
                "recipient_account_id": recipient_account_id,
                "offer_type": offer_type,
                "status": "pending",
                "created_at": _now(),
                "responded_at": None,
            }

            payload["offers"].append(offer)
            _save_unlocked(canonical_id, payload)

            return deepcopy(offer)


def respond_to_archivist_offer(
    game_id,
    offer_id,
    guest_account_id,
    accepted,
):
    """Allow the addressed guest to accept or decline once."""

    if type(accepted) is not bool:
        raise ArchivistInteractionStoreError(
            "A response must be accepted or declined."
        )

    with _STORE_LOCK:
        with _game_file_lock(game_id):
            canonical_id, _, guest_ids = _assignments(game_id)

            if guest_account_id not in guest_ids:
                raise ArchivistInteractionStoreError(
                    "This account is not a guest in this game."
                )

            payload = _load_unlocked(canonical_id)

            matches = [
                offer for offer in payload["offers"]
                if offer["offer_id"] == offer_id
            ]

            if len(matches) != 1:
                raise ArchivistInteractionStoreError(
                    "This offer could not be found."
                )

            offer = matches[0]

            if offer["recipient_account_id"] != guest_account_id:
                raise ArchivistInteractionStoreError(
                    "This offer was not addressed to this account."
                )

            if offer["status"] != "pending":
                raise ArchivistInteractionStoreError(
                    "This offer has already received a response."
                )

            offer["status"] = "accepted" if accepted else "declined"
            offer["responded_at"] = _now()

            _save_unlocked(canonical_id, payload)

            return deepcopy(offer)


def list_archivist_offers(game_id, archivist_account_id):
    """List offers for the authorised Archivist of this game."""

    with _STORE_LOCK:
        with _game_file_lock(game_id):
            canonical_id, expected_archivist, _ = _assignments(game_id)

            if archivist_account_id != expected_archivist:
                raise ArchivistInteractionStoreError(
                    "Only this game's Archivist can view its offers."
                )

            payload = _load_unlocked(canonical_id)
            return deepcopy(payload["offers"])


def list_guest_offers(game_id, guest_account_id):
    """List only offers addressed to the authenticated guest."""

    with _STORE_LOCK:
        with _game_file_lock(game_id):
            canonical_id, _, guest_ids = _assignments(game_id)

            if guest_account_id not in guest_ids:
                raise ArchivistInteractionStoreError(
                    "This account is not a guest in this game."
                )

            payload = _load_unlocked(canonical_id)

            return [
                deepcopy(offer)
                for offer in payload["offers"]
                if offer["recipient_account_id"] == guest_account_id
            ]
