
"""Social Consequence Engine (Game Bible 10.2-10.3).

Records consequential events only: formal commitments, accusations and disclosures.
The Archivist may inspect these records, but never private messages or notebooks.
"""
import itertools
from .access import AccessPolicy

VISIBILITY = ("private", "participants", "house")
_ids = itertools.count(1)


class ConsequenceError(ValueError):
    pass


class Ledger:
    def __init__(self, archivist=None):
        self.archivist = archivist
        self.access = AccessPolicy(archivist)
        self.records = {}

    def _add(self, **rec):
        if rec.get("visibility") not in VISIBILITY:
            raise ConsequenceError("Visibility must be private, participants or house.")
        rec["id"] = next(_ids)
        rec.setdefault("log", [])
        self.records[rec["id"]] = rec
        return rec

    # ---- formal commitments ----
    def propose_commitment(self, proposer, parties, terms, visibility="participants"):
        parties = set(parties) | {proposer}
        if len(parties) < 2:
            raise ConsequenceError("A commitment needs at least two people.")
        return self._add(
            type="commitment",
            parties=parties,
            terms=terms,
            visibility=visibility,
            confirmed={proposer},
            status="proposed",
        )

    def confirm(self, cid, who):
        c = self.records[cid]
        if who not in c["parties"]:
            raise ConsequenceError("Only a party to the commitment can confirm it.")
        c["confirmed"].add(who)
        if c["confirmed"] == c["parties"] and c["status"] == "proposed":
            c["status"] = "formal"
        return c["status"]

    def renegotiate(self, cid, who, new_terms):
        c = self.records[cid]
        if c["status"] != "formal" or who not in c["parties"]:
            raise ConsequenceError("Only a party to a formal commitment can renegotiate it.")
        c["log"].append(dict(event="renegotiated", by=who, old_terms=c["terms"]))
        c["terms"], c["confirmed"], c["status"] = new_terms, {who}, "proposed"
        return c

    def breach(self, cid, who):
        c = self.records[cid]
        if c["status"] != "formal":
            raise ConsequenceError("A breach can only be recorded against a formal commitment.")
        if who not in c["parties"]:
            raise ConsequenceError("Only a party can breach a commitment.")
        c["status"] = "breached"
        c["log"].append(dict(event="breached", by=who))
        return c

    # ---- accusations ----
    def accuse(self, accuser, accused, allegation, support, visibility="house"):
        if accuser == accused:
            raise ConsequenceError("You cannot accuse yourself.")
        for r in self.records.values():
            if (
                r["type"] == "accusation"
                and r["accuser"] == accuser
                and r["accused"] == accused
                and r["allegation"] == allegation
                and r["support"] == support
            ):
                raise ConsequenceError("Repeating an accusation needs a new claim or discovery.")
        return self._add(
            type="accusation",
            accuser=accuser,
            accused=accused,
            allegation=allegation,
            support=support,
            visibility=visibility,
            reply=None,
        )

    def reply(self, aid, who, text):
        a = self.records[aid]
        if a["type"] != "accusation" or who != a["accused"]:
            raise ConsequenceError("Only the accused can reply.")
        a["log"].append(dict(event="reply", text=text))
        a["reply"] = text
        return a

    # ---- disclosures ----
    def disclose(self, who, subject, scope, content, visibility):
        if scope not in ("full", "partial", "public"):
            raise ConsequenceError("Scope must be full, partial or public.")
        return self._add(
            type="disclosure",
            by=who,
            subject=subject,
            scope=scope,
            content=content,
            visibility=visibility,
        )

    def correct(self, did, who, note, kind="correction"):
        d = self.records[did]
        if d["type"] != "disclosure" or who != d["by"]:
            raise ConsequenceError("Only the person who disclosed can correct it.")
        if kind not in ("correction", "retraction", "explanation"):
            raise ConsequenceError("Use correction, retraction or explanation.")
        d["log"].append(dict(event=kind, note=note))
        return d

    def visible_to(self, viewer, house_record_only=False):
        """Return only records authorised by the shared access policy."""
        out = []

        for record in self.records.values():
            people = (
                record.get("parties")
                or {
                    record.get("accuser"),
                    record.get("accused"),
                    record.get("by"),
                } - {None}
            )

            if self.access.can_view_consequence(
                viewer,
                record.get("visibility"),
                participants=people,
                house_record_only=house_record_only,
            ):
                out.append(record)

        return out
