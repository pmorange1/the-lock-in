
"""Social Consequence Engine (Game Bible 10.2-10.3).

Records consequential events only: formal commitments, accusations and disclosures.
The Archivist may inspect these records, but never private messages or notebooks.
"""
from .access import AccessPolicy

VISIBILITY = ("private", "participants", "house")


class ConsequenceError(ValueError):
    pass


class Ledger:
    def __init__(self, archivist=None):
        self.archivist = archivist
        self.access = AccessPolicy(archivist)
        self.records = {}
        self.next_id = 1

    def _add(self, **rec):
        if rec.get("visibility") not in VISIBILITY:
            raise ConsequenceError("Visibility must be private, participants or house.")
        rec["id"] = self.next_id
        self.next_id += 1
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
    
    def deflect_accusation(self, aid, accused, effect_id, until_day):
        record = self.records.get(aid)

        if record is None or record.get("type") != "accusation":
            raise ConsequenceError("Unknown accusation.")

        if record["accused"] != accused:
            raise ConsequenceError("Only the accused can deflect this accusation.")

        if not isinstance(until_day, int) or isinstance(until_day, bool) or not 2 <= until_day <= 10:
            raise ConsequenceError("Invalid deflection expiry.")

        current = record.get("deflection")
        if current and current["status"] == "active":
            raise ConsequenceError("This accusation is already deflected.")

        record["deflection"] = {
            "effect_id": effect_id,
            "until_day": until_day,
            "status": "active",
        }
        record["log"].append({
            "event": "deflected",
            "by": accused,
            "until_day": until_day,
        })
        return record

    def end_deflection(self, aid, effect_id, by, reason="countered"):
        record = self.records.get(aid)
        if record is None or record.get("type") != "accusation":
            raise ConsequenceError("Unknown accusation.")

        deflection = record.get("deflection")
        if (
            not deflection
            or deflection["status"] != "active"
            or deflection["effect_id"] != effect_id
        ):
            raise ConsequenceError("No matching active deflection.")

        if reason not in ("countered", "expired"):
            raise ConsequenceError("Invalid deflection end reason.")

        deflection["status"] = reason
        record["log"].append({
            "event": "deflection_ended",
            "by": by,
            "reason": reason,
        })
        return record

    def expire_deflections(self, day):
        if not isinstance(day, int) or isinstance(day, bool) or not 1 <= day <= 5:
            raise ConsequenceError("A valid game day is required.")

        expired = []
        for aid, record in self.records.items():
            deflection = record.get("deflection")
            if (
                deflection
                and deflection["status"] == "active"
                and deflection["until_day"] <= day
            ):
                self.end_deflection(
                    aid,
                    deflection["effect_id"],
                    "system",
                    reason="expired",
                )
                expired.append(aid)

        return expired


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

    def visible_to(self, viewer, house_record_only=False, day=None):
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
                deflection = record.get("deflection")
                if deflection and deflection["status"] == "active":
                    still_active = (
                        day is None or day < deflection["until_day"]
                    )
                    protected = {
                        record.get("accuser"),
                        record.get("accused"),
                    }
                    if (
                        still_active
                        and viewer not in protected
                        and not self.access.is_archivist(viewer)
                    ):
                        continue
                out.append(record)

        return out


