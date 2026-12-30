
"""Persistent sealed final ballot for one game (Game Bible 12.2).

One locked Killer-and-motive ballot (or abstention) per active guest. While
sealed, nobody (including the Archivist) can read another guest's ballot; the
Archivist sees only how many ballots are locked. Unsealing is the Archivist's,
happens once, and closes voting for good.
"""

from copy import deepcopy
from datetime import datetime, timezone

from lockin import membership
from lockin.game_state_store import game_state
from lockin.motive_catalogue import CATALOGUE_VERSION, ballot_options
from lockin.outcomes import BallotBox, BallotError, collective_outcome

FILENAME = "final_ballot.json"
VERSION = 1
EMPTY = dict(opened=False, sealed=True, catalogue_version=None,
             motive_options=[], ballots={}, result=None)


def _box(game_id, state):
    box = BallotBox(membership.guest_accounts(game_id), state["motive_options"])
    box._ballots = deepcopy(state["ballots"])
    box.sealed = state["sealed"]
    return box


def _state(game_id):
    return game_state(game_id, FILENAME, VERSION, EMPTY)


def open_final_ballot(game_id, account_id, motive_keys):
    membership.archivist(game_id, account_id)
    try:
        options = ballot_options(motive_keys)
    except ValueError as error:
        raise BallotError(str(error)) from error
    with _state(game_id) as state:
        if state["opened"]:
            raise BallotError("The final ballot is already open.")
        state.update(opened=True, catalogue_version=CATALOGUE_VERSION,
                     motive_options=[option["key"] for option in options])
    return options


def lock_final_ballot(game_id, account_id, killer=None, motive=None, abstain=False):
    membership.guest_writer(game_id, account_id)
    with _state(game_id) as state:
        if not state["opened"]:
            raise BallotError("The final ballot is not open yet.")
        box = _box(game_id, state)
        box.lock(account_id, killer=killer, motive=motive, abstain=abstain,
                 at=datetime.now(timezone.utc).isoformat())
        state["ballots"][account_id] = box._ballots[account_id]
    return {"locked": True}


def final_ballot_status(game_id, account_id):
    found = membership.reader(game_id, account_id)
    with _state(game_id) as state:
        status = dict(
            open=state["opened"] and state["sealed"],
            sealed=state["sealed"],
            options=ballot_options(state["motive_options"]) if state["opened"] else [],
        )
        if found.is_archivist:
            status["locked_count"] = len(state["ballots"])
        else:
            status["my_ballot"] = deepcopy(state["ballots"].get(account_id))
        if not state["sealed"]:
            status["result"] = deepcopy(state["result"])
            status["ballots"] = deepcopy(state["ballots"])
    return status


def unseal_final_ballot(game_id, account_id, true_killer, true_motive):
    membership.archivist(game_id, account_id, allowed_lifecycles=("active", "closed"))
    with _state(game_id) as state:
        if not state["opened"] or not state["sealed"]:
            raise BallotError("There is no sealed ballot to reveal.")
        result = collective_outcome(state["ballots"], true_killer, true_motive)
        state.update(sealed=False, result=result)
    return deepcopy(result)
