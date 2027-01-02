
"""Persistent, game-scoped storage for evidence and its provenance."""

from copy import deepcopy
from pathlib import Path

from game_store import read_game_json, write_game_json
from lockin.evidence import EvidenceError, EvidenceLedger


EVIDENCE_FILENAME = "evidence_records.json"
STORE_VERSION = 1

STORE_FIELDS = {
    "version",
    "game_id",
    "evidence",
    "discoveries",
    "challenges",
    "concealments",
    "next_discovery_id",
    "next_challenge_id",
    "next_concealment_id",
}


class EvidenceStoreError(ValueError):
    """Raised when persistent evidence storage is invalid."""


def _valid_game(game_id):
    if not isinstance(game_id, str) or not game_id.strip():
        raise EvidenceStoreError("A valid game ID is required.")

    manifest = read_game_json(game_id, "game_manifest.json")

    if (
        not isinstance(manifest, dict)
        or manifest.get("game_id") != game_id
    ):
        raise EvidenceStoreError("The game manifest is invalid.")


def _serialise_evidence(evidence):
    result = {}

    for evidence_id, item in evidence.items():
        if not isinstance(item, dict):
            raise EvidenceStoreError("An evidence record is invalid.")

        saved = deepcopy(item)
        recipients = saved.get("recipients")

        if not isinstance(recipients, (set, list, tuple)):
            raise EvidenceStoreError(
                "Evidence recipients are invalid."
            )

        saved["recipients"] = sorted(recipients)
        result[evidence_id] = saved

    return result


def _serialise_records(records, recipient_field=None):
    result = []

    for record in records:
        if not isinstance(record, dict):
            raise EvidenceStoreError("An evidence history record is invalid.")

        saved = deepcopy(record)

        if recipient_field is not None:
            recipients = saved.get(recipient_field)

            if not isinstance(recipients, (set, list, tuple)):
                raise EvidenceStoreError(
                    "Evidence history recipients are invalid."
                )

            saved[recipient_field] = sorted(recipients)

        result.append(saved)

    return result


def save_evidence_ledger(game_id, ledger):
    """Persist the complete evidence record and provenance history."""

    _valid_game(game_id)

    if not isinstance(ledger, EvidenceLedger):
        raise EvidenceStoreError("A valid evidence ledger is required.")

    stored = {
        "version": STORE_VERSION,
        "game_id": game_id,
        "evidence": _serialise_evidence(ledger.evidence),
        "discoveries": _serialise_records(
            ledger.discoveries,
            "recipients",
        ),
        "challenges": _serialise_records(
            ledger.challenges,
            "recipients",
        ),
        "concealments": _serialise_records(
            ledger.concealments,
        ),
        "next_discovery_id": ledger._next_discovery_id,
        "next_challenge_id": ledger._next_challenge_id,
        "next_concealment_id": ledger._next_concealment_id,
    }

    try:
        write_game_json(game_id, EVIDENCE_FILENAME, stored)
    except (TypeError, ValueError, OSError) as error:
        raise EvidenceStoreError(
            "The evidence history could not be saved."
        ) from error

    return deepcopy(stored)


def _restore_records(records, recipient_field=None):
    if not isinstance(records, list):
        raise EvidenceStoreError("The evidence history is invalid.")

    restored = []

    for record in records:
        if not isinstance(record, dict):
            raise EvidenceStoreError(
                "An evidence history record is invalid."
            )

        item = deepcopy(record)

        if recipient_field is not None:
            recipients = item.get(recipient_field)

            if (
                not isinstance(recipients, list)
                or any(
                    not isinstance(person, str) or not person.strip()
                    for person in recipients
                )
                or len(recipients) != len(set(recipients))
            ):
                raise EvidenceStoreError(
                    "Evidence history recipients are invalid."
                )

            item[recipient_field] = set(recipients)

        restored.append(item)

    return restored


def _restore_evidence(evidence):
    if not isinstance(evidence, dict):
        raise EvidenceStoreError("The evidence collection is invalid.")

    restored = {}

    for evidence_id, item in evidence.items():
        if (
            not isinstance(evidence_id, str)
            or not evidence_id.strip()
            or not isinstance(item, dict)
            or item.get("id") != evidence_id
        ):
            raise EvidenceStoreError("An evidence record is invalid.")

        recipients = item.get("recipients")

        if (
            not isinstance(recipients, list)
            or any(
                not isinstance(person, str) or not person.strip()
                for person in recipients
            )
            or len(recipients) != len(set(recipients))
        ):
            raise EvidenceStoreError(
                "Evidence recipients are invalid."
            )

        saved = deepcopy(item)
        saved["recipients"] = set(recipients)

        if not isinstance(saved.get("provenance"), list):
            raise EvidenceStoreError(
                "Evidence provenance is invalid."
            )

        restored[evidence_id] = saved

    return restored


def _valid_next_id(value, minimum):
    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and value >= minimum
    )


def load_evidence_ledger(game_id, archivist=None):
    """Load and validate one game's evidence and provenance history."""

    _valid_game(game_id)

    stored = read_game_json(game_id, EVIDENCE_FILENAME)

    ledger = EvidenceLedger(archivist=archivist)

    if stored is None:
        return ledger

    if not isinstance(stored, dict) or set(stored) != STORE_FIELDS:
        raise EvidenceStoreError(
            "The evidence store has an invalid schema."
        )

    if (
        type(stored["version"]) is not int
        or stored["version"] != STORE_VERSION
    ):
        raise EvidenceStoreError(
            "The evidence store version is not supported."
        )

    if stored["game_id"] != game_id:
        raise EvidenceStoreError(
            "The evidence store belongs to another game."
        )

    try:
        ledger.evidence = _restore_evidence(stored["evidence"])
        ledger.discoveries = _restore_records(
            stored["discoveries"],
            "recipients",
        )
        ledger.challenges = _restore_records(
            stored["challenges"],
            "recipients",
        )
        ledger.concealments = _restore_records(
            stored["concealments"],
        )

        next_discovery = stored["next_discovery_id"]
        next_challenge = stored["next_challenge_id"]
        next_concealment = stored["next_concealment_id"]

        if not _valid_next_id(
            next_discovery,
            max(
                (item["id"] for item in ledger.discoveries),
                default=0,
            ) + 1,
        ):
            raise EvidenceStoreError(
                "The next discovery ID is invalid."
            )

        if not _valid_next_id(
            next_challenge,
            max(
                (item["id"] for item in ledger.challenges),
                default=0,
            ) + 1,
        ):
            raise EvidenceStoreError(
                "The next challenge ID is invalid."
            )

        if not _valid_next_id(
            next_concealment,
            max(
                (item["id"] for item in ledger.concealments),
                default=0,
            ) + 1,
        ):
            raise EvidenceStoreError(
                "The next concealment ID is invalid."
            )

        ledger._next_discovery_id = next_discovery
        ledger._next_challenge_id = next_challenge
        ledger._next_concealment_id = next_concealment

    except (KeyError, TypeError, ValueError, EvidenceError) as error:
        if isinstance(error, EvidenceStoreError):
            raise

        raise EvidenceStoreError(
            "The saved evidence history failed validation."
        ) from error

    return ledger
