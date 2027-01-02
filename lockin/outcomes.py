
"""Voting and individual scoring for The Lock-In."""

from .motive_catalogue import (
    CATALOGUE_VERSION,
    MotiveError,
    ballot_options,
    canonical,
    match_answer,
)

FULL, PARTIAL, FAILED = 2, 1, 0
QUORUM = 3

MAX_ROLE_POINTS = 2
MAX_PERSONAL_POINTS = 2
MAX_MYSTERY_POINTS = 2
MAX_INDIVIDUAL_POINTS = 6


class BallotError(ValueError):
    pass


class BallotBox:
    """One locked ballot per guest: a Killer-and-motive pair, or an abstention."""

    def __init__(self, guest_ids, motive_options):
        self._guests = set(guest_ids)
        try:
            self.motive_options = [
                option["key"] for option in ballot_options(motive_options)
            ]
        except MotiveError as error:
            raise BallotError(str(error)) from error
        self.catalogue_version = CATALOGUE_VERSION
        self._ballots = {}
        self.sealed = True

    def lock(self, guest_id, killer=None, motive=None, abstain=False, at=None):
        if not self.sealed:
            raise BallotError("Voting has closed. The ballot has been unsealed.")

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

        motive_key = None
        if not abstain:
            motive_key = match_answer(motive, self.motive_options)
            if motive_key is None:
                raise BallotError(
                    "That motive doesn't match any of the listed motives."
                )

        self._ballots[guest_id] = dict(
            killer=killer,
            motive=motive_key,
            answer=None if abstain else motive,
            abstain=bool(abstain),
            at=at,
        )

    def has_voted(self, guest_id):
        return guest_id in self._ballots

    def unseal(self):
        """Close voting and reveal a copy of the submitted ballots."""
        self.sealed = False
        return dict(self._ballots)


def collective_outcome(ballots, true_killer, true_motive):
    """Determine the collective result using valid votes only.

    A strict majority is required.
    Fewer than three valid votes produces an inconclusive result.
    """
    true_motive = canonical(true_motive)
    if true_motive is None:
        raise ValueError("The true motive must come from the motive catalogue.")

    valid = [
        dict(ballot, motive=canonical(ballot.get("motive")))
        for ballot in ballots.values()
        if not ballot.get("abstain")
        and ballot.get("killer")
        and canonical(ballot.get("motive"))
    ]
    count = len(valid)

    correct = sum(
        1 for ballot in valid
        if ballot["killer"] == true_killer
        and ballot["motive"] == true_motive
    )
    killer_only = sum(
        1 for ballot in valid
        if ballot["killer"] == true_killer
        and ballot["motive"] != true_motive
    )

    if count < QUORUM:
        result = "inconclusive"
    elif correct * 2 > count:
        result = "solved"
    elif (correct + killer_only) * 2 > count:
        result = "partial"
    else:
        result = "unsolved"

    killer_role_victory = result in ("partial", "unsolved")

    per_voter = {}
    for voter, ballot in ballots.items():
        motive = canonical(ballot.get("motive"))
        if ballot.get("abstain"):
            per_voter[voter] = "abstained"
        elif not (ballot.get("killer") and motive):
            per_voter[voter] = "invalid"
        elif ballot["killer"] == true_killer and motive == true_motive:
            per_voter[voter] = "correct"
        elif ballot["killer"] == true_killer:
            per_voter[voter] = "killer_only"
        else:
            per_voter[voter] = "incorrect"

    return dict(
        result=result,
        valid=count,
        correct=correct,
        killer_only=killer_only,
        killer_role_victory=killer_role_victory,
        per_voter=per_voter,
    )


def objective_score(objective, achieved):
    """Score one predefined personal or role objective at 2, 1 or 0."""
    if achieved == "full":
        return FULL

    if achieved == "partial":
        if not objective.get("partial"):
            raise ValueError(
                "This objective has no predefined partial condition."
            )
        return PARTIAL

    if achieved == "failed":
        return FAILED

    raise ValueError("Outcome must be full, partial or failed.")


def mystery_score(result, is_killer):
    """Award the mystery-outcome points for the guest's side."""
    scores = {
        "solved": (2, 0),
        "partial": (1, 1),
        "unsolved": (0, 2),
        "inconclusive": (0, 0),
    }

    if result not in scores:
        raise ValueError("Unknown collective outcome.")

    guest_points, killer_points = scores[result]
    return killer_points if is_killer else guest_points


def guest_outcomes(objectives, achieved, collective=None, killer_id=None):
    """Return personal, role, mystery and combined individual scores.

    objectives:
        {guest: {"personal": objective_dict, "role": objective_dict}}

    achieved:
        {guest: {"personal": "full|partial|failed",
                 "role": "full|partial|failed"}}

    collective:
        The result returned by collective_outcome().
        If omitted, mystery points are zero.

    killer_id:
        The guest ID assigned the Killer role.
    """
    if set(objectives) != set(achieved):
        raise ValueError("Objectives and achievements must cover the same guests.")

    result = collective.get("result") if collective else None
    if collective is not None and result not in (
        "solved", "partial", "unsolved", "inconclusive"
    ):
        raise ValueError("Invalid collective outcome.")

    scores = {}

    for guest in objectives:
        personal = objective_score(
            objectives[guest]["personal"],
            achieved[guest]["personal"],
        )
        role = objective_score(
            objectives[guest]["role"],
            achieved[guest]["role"],
        )
        mystery = mystery_score(
            result, guest == killer_id
        ) if result else 0

        total = personal + role + mystery

        scores[guest] = {
            "personal": personal,
            "role": role,
            "mystery": mystery,
            "total": total,
            "maximum": MAX_INDIVIDUAL_POINTS,
        }

    return scores
