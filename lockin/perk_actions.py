
"""Connect perk use to approved gameplay actions."""

from .perks import PerkError, PerkLedger


class PerkActionService:
    def __init__(self, perk_ledger, evidence_ledger):
        self.perks = perk_ledger
        self.evidence = evidence_ledger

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

        # The evidence ledger validates access, challenge type,
        # claim and sharing permissions before the perk is consumed.
        challenge = self.evidence.challenge(
            evidence_id,
            guest,
            challenge_type,
            claim,
            visibility=visibility,
            recipients=recipients,
        )

        # All use parameters have already been validated.
        # The successful challenge is the action the perk enables.
        self.perks.use(
            guest,
            target=evidence_id,
            day=day,
            duration_days=1,
        )

        # Information is an immediate action, not a lingering effect.
        self.perks.active = [
            effect for effect in self.perks.active
            if effect["perk"] != "information"
            or effect["guest"] != guest
        ]

        return challenge
