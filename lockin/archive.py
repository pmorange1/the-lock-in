"""Permanent participant Archive.

Built once, at game close, from official House material and records meant for the
shared story. Private messages, group conversations and personal notebooks are
never accepted. Private or participant-only records enter only when disclosed
to the House or explicitly designated for the shared story.

Once sealed, the Archive is immutable. Errors must be resolved before sealing.
Access can be revoked without changing the archived record.
"""
import copy

FORBIDDEN_SOURCES = {"private_message", "group_conversation", "notebook"}


class ArchiveError(ValueError):
    pass


def _shared(record):
    return record.get("visibility") == "house" or record.get("archive_designated") is True


def build_archive(truth, evidence_ledger, consequence_ledger, vote_result, outcomes,
                  participants, extra=()):
    """Collect the shared story. `extra` is any further item offered for the Archive.

    truth: dict with victim, killer, motive and chronology from the validated mystery.
    """
    for item in extra:
        if item.get("source_type") in FORBIDDEN_SOURCES:
            raise ArchiveError("Private messages, group conversations and notebooks never enter the Archive.")

    def strip(rec):
        rec = copy.deepcopy(rec)
        rec.pop("recipients", None)  # who privately held something is not shared story
        return rec

    sections = {
        "truth": copy.deepcopy(truth),
        "evidence": [strip(e) for e in evidence_ledger.evidence.values() if _shared(e)],
        "discoveries": [strip(d) for d in evidence_ledger.discoveries if _shared(d)],
        "challenges": [strip(c) for c in evidence_ledger.challenges if _shared(c)],
        "consequences": [strip(r) for r in consequence_ledger.records.values() if _shared(r)],
        "votes": copy.deepcopy(vote_result),
        "outcomes": copy.deepcopy(outcomes),
        "extra": [strip(x) for x in extra if _shared(x)],
    }
    return Archive(sections, participants)


class Archive:
    def __init__(self, sections, participants):
        self._sections = sections
        self._participants = set(participants)
        self._revoked = set()
        self.sealed = False

    def seal(self, checks):
        """checks: dict of the pre-seal checks (Bible 17) -> bool."""
        if self.sealed:
            raise ArchiveError("The Archive has already been sealed.")
        needed = {"completeness", "privacy", "safeguarding", "scoring"}
        missing = sorted(k for k in needed if not checks.get(k))
        if missing:
            raise ArchiveError("Can't seal until these checks pass: " + ", ".join(missing))
        self.sealed = True

    
    def read(self, viewer):
        if not self.sealed:
            raise ArchiveError("The Archive is not yet sealed.")

        if viewer not in self._participants or viewer in self._revoked:
            raise ArchiveError("Archive access is limited to participants.")

        return copy.deepcopy(self._sections)


    def revoke(self, participant):
        self._revoked.add(participant)  # the shared record itself is untouched

   
