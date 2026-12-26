
"""Permanent participant Archive.

The Archive contains only approved House-visible story material.
Private messages, group conversations, notebooks, participant-only records,
individual ballots and personal objective scores are never included.

Additional material is rejected until an explicit shared-story schema exists.

Once sealed, the Archive is immutable. Errors must be resolved before sealing.
Access can be revoked without changing the archived record.
"""

import copy


class ArchiveError(ValueError):
    pass


def _shared(record):
    """Only House visibility authorises inclusion."""
    return record.get("visibility") == "house"


def build_archive(
    truth,
    evidence_ledger,
    consequence_ledger,
    vote_result,
    outcomes,
    participants,
    extra=(),
):
    """Build the shared story from approved House records.

    `vote_result` must be the collective result, not individual ballots.
    Individual personal and role outcomes are deliberately excluded.
    """

    try:
        extra_items = list(extra)
    except TypeError as exc:
        raise ArchiveError("Invalid additional Archive material.") from exc

    if extra_items:
        raise ArchiveError(
            "Additional material is not accepted until an approved "
            "shared-story format exists."
        )

    if not isinstance(vote_result, dict):
        raise ArchiveError("The collective voting result must be a record.")

    allowed_vote_fields = {
        "result",
        "valid",
        "correct",
        "killer_only",
        "killer_role_victory",
    }

    collective_vote = {
        key: copy.deepcopy(value)
        for key, value in vote_result.items()
        if key in allowed_vote_fields
    }

    def strip(record):
        record = copy.deepcopy(record)
        record.pop("recipients", None)
        return record

    sections = {
        "truth": copy.deepcopy(truth),
        "evidence": [
            strip(item)
            for item in evidence_ledger.evidence.values()
            if _shared(item)
        ],
        "discoveries": [
            strip(item)
            for item in evidence_ledger.discoveries
            if _shared(item)
        ],
        "challenges": [
            strip(item)
            for item in evidence_ledger.challenges
            if _shared(item)
        ],
        "consequences": [
            strip(item)
            for item in consequence_ledger.records.values()
            if _shared(item)
        ],
        "votes": collective_vote,
    }

    # `outcomes` is intentionally not copied: it contains individual
    # personal and role objective scores, not shared story material.
    return Archive(sections, participants)


class Archive:
    def __init__(self, sections, participants):
        self._sections = copy.deepcopy(sections)
        self._participants = set(participants)
        self._revoked = set()
        self.sealed = False

    def seal(self, checks):
        """Apply the required pre-seal checks."""
        if self.sealed:
            raise ArchiveError("The Archive has already been sealed.")

        needed = {
            "completeness",
            "privacy",
            "safeguarding",
            "scoring",
        }

        missing = sorted(
            key for key in needed if not checks.get(key)
        )

        if missing:
            raise ArchiveError(
                "Can't seal until these checks pass: "
                + ", ".join(missing)
            )

        self.sealed = True

    def read(self, viewer):
        if not self.sealed:
            raise ArchiveError("The Archive is not yet sealed.")

        if viewer not in self._participants or viewer in self._revoked:
            raise ArchiveError(
                "Archive access is limited to participants."
            )

        return copy.deepcopy(self._sections)

    def revoke(self, participant):
        self._revoked.add(participant)
