
"""Connect perk use to approved gameplay actions."""

from .perks import PerkError
from .evidence import EvidenceError


class PerkActionService:
    def __init__(self, perk_ledger, evidence_ledger, consequences_ledger=None):
        self.perks = perk_ledger
        self.evidence = evidence_ledger
        self.consequences = consequences_ledger

    def challenge(
        self,
        guest,
        evidence_id,
        challenge_type,
        claim,
        day,
        visibility="private",
        recipients=(),
    ):
        if self.perks.held.get(guest) != "information":
            raise PerkError("Information perk required.")

        if not self.perks._valid_day(day):
            raise PerkError("A valid game day from 1 to 5 is required.")

        challenge = self.evidence.challenge(
            evidence_id,
            guest,
            challenge_type,
            claim,
            visibility=visibility,
            recipients=recipients,
            day=day,
        )

        self.perks.use(
            guest,
            target=evidence_id,
            day=day,
            duration_days=1,
        )

        self.perks.active = [
            effect for effect in self.perks.active
            if not (
                effect["perk"] == "information"
                and effect["guest"] == guest
            )
        ]

        return challenge

    def conceal(self, guest, discovery_id, day, duration_days=1):
        """Use Discovery to conceal a discovery record temporarily."""

        if self.perks.held.get(guest) != "discovery":
            raise PerkError("Discovery perk required.")

        if not self.perks._valid_day(day):
            raise PerkError("A valid game day from 1 to 5 is required.")

        if (
            not isinstance(duration_days, int)
            or isinstance(duration_days, bool)
            or not 1 <= duration_days <= 5
        ):
            raise PerkError("Duration must be between 1 and 5 days.")

        discovery = next(
            (
                item for item in self.evidence.discoveries
                if item["id"] == discovery_id
            ),
            None,
        )

        if discovery is None:
            raise PerkError("Unknown discovery.")

        if discovery["discoverer"] != guest:
            raise PerkError("Only the discoverer can conceal this record.")

        if any(
            item["discovery_id"] == discovery_id
            and item["status"] == "active"
            and item["until_day"] > day
            for item in self.evidence.concealments
        ):
            raise PerkError("This discovery is already concealed.")

        # All conditions are checked before either ledger is changed.
        # The same validated values are accepted by both ledgers.
        try:
            concealment = self.evidence.conceal_discovery(
                discovery_id,
                guest,
                day,
                duration_days,
            )
        except EvidenceError as exc:
            raise PerkError(str(exc)) from exc

        self.perks.use(
            guest,
            target=f"discovery:{discovery_id}",
            day=day,
            duration_days=duration_days,
        )

        return concealment

    def deflect(self, guest, accusation_id, day, duration_days=1):
        if self.consequences is None:
            raise PerkError("A consequence ledger is required.")

        if self.perks.held.get(guest) != "influence":
            raise PerkError("Influence perk required.")

        if not self.perks._valid_day(day):
            raise PerkError("A valid game day is required.")

        if (
            not isinstance(duration_days, int)
            or isinstance(duration_days, bool)
            or not 1 <= duration_days <= 5
        ):
            raise PerkError("Duration must be between 1 and 5 days.")

        record = self.consequences.records.get(accusation_id)

        if (
            record is None
            or record.get("type") != "accusation"
            or record.get("accused") != guest
        ):
            raise PerkError(
                "Only the accused can deflect an existing accusation."
            )

        current = record.get("deflection")
        if current and current.get("status") == "active":
            raise PerkError("This accusation is already deflected.")

        target = f"accusation:{accusation_id}"
        until_day = min(day + duration_days, 6)

        effect = self.perks.use(
            guest,
            target=target,
            day=day,
            duration_days=duration_days,
        )

        self.consequences.deflect_accusation(
            accusation_id,
            guest,
            effect["id"],
            until_day,
        )

        return record

    def expose(self, guest, accusation_id, effect_id, day):
        if self.consequences is None:
            raise PerkError("A consequence ledger is required.")

        if self.perks.held.get(guest) != "protection":
            raise PerkError("Protection perk required.")

        if not self.perks._valid_day(day):
            raise PerkError("A valid game day is required.")

        target = f"accusation:{accusation_id}"

        effect = next(
            (item for item in self.perks.active if item["id"] == effect_id),
            None,
        )

        record = self.consequences.records.get(accusation_id)
        deflection = record.get("deflection") if record else None

        if (
            effect is None
            or effect["perk"] != "influence"
            or effect["target"] != target
            or effect["until_day"] <= day
            or effect["countered_by"] is not None
            or deflection is None
            or deflection.get("status") != "active"
            or deflection.get("effect_id") != effect_id
        ):
            raise PerkError("No matching active deflection to expose.")

        self.perks.use(
            guest,
            target=target,
            day=day,
            against=effect_id,
        )

        self.consequences.end_deflection(
            accusation_id,
            effect_id,
            guest,
            reason="countered",
        )

        self.perks.active = [
            item for item in self.perks.active
            if item["id"] != effect_id
        ]

        return record

    def expire(self, day, game_over=False):
        self.perks.expire(day, game_over=game_over)

        if game_over:
            for concealment in self.evidence.concealments:
                if concealment["status"] == "active":
                    self.evidence.end_concealment(
                        concealment["id"],
                        "system",
                        reason="expired",
                    )
        else:
            self.evidence.expire_concealments(day)

        if self.consequences is not None:
            if game_over:
                for aid, record in self.consequences.records.items():
                    deflection = record.get("deflection")
                    if deflection and deflection["status"] == "active":
                        self.consequences.end_deflection(
                            aid,
                            deflection["effect_id"],
                            "system",
                            reason="expired",
                        )
            else:
                self.consequences.expire_deflections(day)
