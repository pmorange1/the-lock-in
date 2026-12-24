"""Challenges and perks (Game Bible 11). Optional, social-first, no points.

Each perk is single-use, a guest holds at most one unused perk, every temporary
effect has a duration, and a counter can't be countered (no endless cycle).
"""

PERKS = {"information": "challenge", "influence": "deflect", "discovery": "conceal", "protection": "expose"}
COUNTERS = set(PERKS.values())


class PerkError(ValueError):
    pass


class PerkLedger:
    """Hidden from other guests; the Archivist sees the full ledger."""

    def __init__(self):
        self.held = {}      # guest -> unused perk
        self.used = []      # history
        self.active = []    # temporary effects

    def grant(self, guest, perk):
        if perk not in PERKS and perk not in COUNTERS:
            raise PerkError("Unknown perk.")
        if guest in self.held:
            raise PerkError("This guest already holds an unused perk.")
        self.held[guest] = perk

    def use(self, guest, target=None, day=None, duration_days=1, against=None):
        perk = self.held.pop(guest, None)
        if not perk:
            raise PerkError("No unused perk to use.")
        if perk in COUNTERS:
            effect = next((e for e in self.active if e["id"] == against), None)
            if not effect or PERKS.get(effect["perk"]) != perk:
                self.held[guest] = perk
                raise PerkError("This counter does not answer that effect.")
            effect["countered_by"] = guest  # counters limit or redirect; nothing counters them
        entry = dict(id=len(self.used) + 1, guest=guest, perk=perk, target=target, day=day,
                     until_day=(day or 0) + duration_days, countered_by=None)
        self.used.append(entry)
        if perk in PERKS:
            self.active.append(entry)
        return entry

    def expire(self, day, game_over=False):
        """Drop effects whose duration has passed. Everything expires at game end."""
        self.active = [] if game_over else [e for e in self.active if e["until_day"] > day]
