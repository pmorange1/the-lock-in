"""Final vote and outcomes (Game Bible 12; Implementation Plan 10).

Three independent dimensions, no leaderboard: personal objective, role objective
and the collective mystery outcome. Killer role victory is assessed separately.
"""

FULL, PARTIAL, FAILED = 2, 1, 0
QUORUM = 3  # minimum valid votes for a meaningful collective result


class BallotError(ValueError):
    pass


class BallotBox:
    """One locked ballot per guest: a Killer-and-motive pair, or an abstention. Sealed until reveal."""

    def __init__(self, guest_ids):
        self._guests = set(guest_ids)
        self._ballots = {}
        self.sealed = True

    def lock(self, guest_id, killer=None, motive=None, abstain=False, at=None):
        if guest_id not in self._guests:
            raise BallotError("Only guests in this game can vote.")
        if guest_id in self._ballots:
            raise BallotError("Your vote is locked and cannot be changed.")
        if abstain:
            if killer or motive:
                raise BallotError("An abstention names no one.")
        elif not (killer and motive):
            raise BallotError("Choose both a Killer and a motive, or abstain.")
        elif killer not in self._guests:
            raise BallotError("The Killer must be one of the guests.")
        self._ballots[guest_id] = dict(killer=killer, motive=motive, abstain=bool(abstain), at=at)

    def has_voted(self, guest_id):
        return guest_id in self._ballots  # safe to show the voter; contents stay sealed

    def unseal(self):
        self.sealed = False
        return dict(self._ballots)


def collective_outcome(ballots, true_killer, true_motive):
    """Result over valid votes only. Abstentions and missing ballots are excluded.

    Returns dict(result, valid, correct, killer_only, killer_role_victory) where result is
    'solved', 'partial' (majority names the Killer but not the motive), 'unsolved' or 'inconclusive'.
    """
    valid = [b for b in ballots.values() if not b.get("abstain") and b.get("killer") and b.get("motive")]
    n = len(valid)
    correct = sum(1 for b in valid if b["killer"] == true_killer and b["motive"] == true_motive)
    killer_only = sum(1 for b in valid if b["killer"] == true_killer and b["motive"] != true_motive)
    if n < QUORUM:
        result = "inconclusive"
    elif correct * 2 > n:  # strict majority of valid votes
        result = "solved"
    elif (correct + killer_only) * 2 > n:
        result = "partial"  # recognition, not victory
    else:
        result = "unsolved"  # includes ties
    return dict(result=result, valid=n, correct=correct, killer_only=killer_only,
                killer_role_victory=result != "solved")


def objective_score(objective, achieved):
    """Score one personal or role objective at 2/1/0.

    objective: dict(full=..., partial=... or None, failed=...) written before publication.
    achieved: 'full', 'partial' or 'failed', judged against those written conditions.
    No discretionary points: partial only counts if it was defined in advance.
    """
    if achieved == "full":
        return FULL
    if achieved == "partial":
        if not objective.get("partial"):
            raise ValueError("This objective has no predefined partial condition.")
        return PARTIAL
    if achieved == "failed":
        return FAILED
    raise ValueError("Outcome must be full, partial or failed.")


def guest_outcomes(objectives, achieved):
    """objectives/achieved: {guest: {'personal': ..., 'role': ...}}. Kept separate; never summed."""
    return {g: {dim: objective_score(objectives[g][dim], achieved[g][dim]) for dim in ("personal", "role")}
            for g in objectives}
