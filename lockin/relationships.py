"""Relationship states (Game Bible 10.1): Trust, Strained, Broken.

A state only changes on a recorded meaningful event; accusations, disagreements and
lies do not change it on their own. Each character holds their own view of a pair,
and history is never reset.
"""

STATES = ("trust", "strained", "broken")
# Events that may move a view, and the direction they push it.
WORSENING = {"formal_breach", "betrayal", "harmful_disclosure", "exposed_secret"}
RECOVERY = {"meaningful_amends"}
NEUTRAL = {"accusation", "disagreement", "lie", "casual_promise"}


class RelationshipBook:
    def __init__(self):
        self._view = {}     # (holder, other) -> state
        self.history = []   # append-only

    def state(self, holder, other):
        return self._view.get((holder, other), "trust")

    def set_initial(self, holder, other, state):
        assert state in STATES
        self._view[(holder, other)] = state
        self.history.append(dict(holder=holder, other=other, event="initial", state=state))

    def record(self, holder, other, event, ref=None, recognised_by_other=False):
        """Apply one event to holder's view of other. Returns the new state."""
        before = self.state(holder, other)
        after = before
        if event in WORSENING:
            after = STATES[min(STATES.index(before) + 1, 2)]
        elif event in RECOVERY:
            # Recovery needs action AND recognition by the other person; one step at a time.
            if recognised_by_other:
                after = STATES[max(STATES.index(before) - 1, 0)]
        elif event not in NEUTRAL:
            raise ValueError(f"Unknown relationship event: {event}")
        self._view[(holder, other)] = after
        self.history.append(dict(holder=holder, other=other, event=event, ref=ref, before=before, state=after))
        return after
