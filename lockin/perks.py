
"""Challenges and perks for The Lock-In v2.

Perks are single-use. Each guest may hold one unused perk.
Invalid actions never consume a perk. Temporary effects expire by day
or when the game ends. Counters cannot themselves be countered.
"""

PERKS = {
    "information": "challenge",
    "influence": "deflect",
    "discovery": "conceal",
    "protection": "expose",
}

COUNTERS = set(PERKS.values())

# Which perk each counter answers (Game Bible 11.3): Challenge answers
# Information, Deflect answers Influence, Conceal answers Discovery and
# Expose answers Protection.
COUNTER_EFFECTS = {counter: perk for perk, counter in PERKS.items()}

MAX_GAME_DAY = 5
MAX_DURATION_DAYS = 5


class PerkError(ValueError):
    pass


class PerkLedger:
    """Tracks grants, uses and temporary effects."""

    def __init__(self):
        self.held = {}
        self.used = []
        self.active = []

    @staticmethod
    def _valid_person(person):
        return isinstance(person, str) and bool(person.strip())

    @staticmethod
    def _valid_day(day):
        return (
            isinstance(day, int)
            and not isinstance(day, bool)
            and 1 <= day <= MAX_GAME_DAY
        )

    def grant(self, guest, perk):
        if not self._valid_person(guest):
            raise PerkError("A valid guest is required.")

        if perk not in PERKS and perk not in COUNTERS:
            raise PerkError("Unknown perk.")

        if guest in self.held:
            raise PerkError("This guest already holds an unused perk.")

        self.held[guest] = perk

    def use(
        self,
        guest,
        target=None,
        day=None,
        duration_days=1,
        against=None,
    ):
        perk = self.held.get(guest)

        if perk is None:
            raise PerkError("No unused perk to use.")

        if not self._valid_day(day):
            raise PerkError("A valid game day from 1 to 5 is required.")

        # Counter actions are handled before ordinary perk effects.
        if against is not None:
            if not isinstance(against, int) or isinstance(against, bool):
                raise PerkError("A counter must identify an active effect.")

            effect = next(
                (item for item in self.active if item["id"] == against),
                None,
            )

            if (
                effect is None
                or effect["guest"] == guest
                or effect["until_day"] <= day
                or effect["countered_by"] is not None
                or COUNTER_EFFECTS.get(perk) != effect["perk"]
            ):
                raise PerkError(
                    "This counter does not answer an active effect."
                )

            entry = {
                "id": len(self.used) + 1,
                "guest": guest,
                "perk": perk,
                "target": effect["target"],
                "day": day,
                "until_day": day,
                "countered_by": None,
                "against": against,
            }

            # Consume only after all counter checks pass.
            self.held.pop(guest)
            effect["countered_by"] = guest
            self.used.append(entry)
            return entry

        # Ordinary temporary perk effect.
        if perk not in PERKS:
            raise PerkError("This counter requires a matching active effect.")

        if not isinstance(target, str) or not target.strip():
            raise PerkError("A perk needs a valid target.")

        if (
            not isinstance(duration_days, int)
            or isinstance(duration_days, bool)
            or not 1 <= duration_days <= MAX_DURATION_DAYS
        ):
            raise PerkError("Duration must be between 1 and 5 days.")

        # Never let a temporary effect run beyond the five-day game.
        until_day = min(day + duration_days, MAX_GAME_DAY + 1)

        entry = {
            "id": len(self.used) + 1,
            "guest": guest,
            "perk": perk,
            "target": target,
            "day": day,
            "until_day": until_day,
            "countered_by": None,
        }

        self.held.pop(guest)
        self.used.append(entry)
        self.active.append(entry)
        return entry

    def expire(self, day, game_over=False):
        """Remove expired effects; all effects end when the game ends."""
        if game_over:
            self.active = []
            return

        if not self._valid_day(day):
            raise PerkError("A valid game day from 1 to 5 is required.")

        self.active = [
            effect
            for effect in self.active
            if effect["until_day"] > day
        ]
