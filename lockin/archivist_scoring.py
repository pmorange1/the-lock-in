"""Server-side Archivist achievements: six one-point checks.

Every achievement is worked out only from trusted records the server wrote
itself: the action ledger, the effects file, the agenda event ledger, the
final ballot (after it is unsealed) and the game manifest. Nothing here is
entered by hand, reads a private message, or can change a vote.

Layout (SCORING_SPECIFICATION.md section on the Archivist):
    agenda 2  +  strategic judgement 2  +  consequence management 2  = 6

Each entry says whether it is earned, and a plain reason. Technical
failures are ignored: they never count for or against the Archivist.

The criteria marked PROVISIONAL in docs/design/ARCHIVIST_ACHIEVEMENTS.md are
proposals waiting for the owner's decision.
"""

from game_store import read_game_json
from lockin.archivist_stakes import EXPOSURE_THRESHOLD, stake_disclosed
from lockin.game_state_store import game_state


DISCRETIONARY_RELEASES = {
    "information_release",
    "accelerated_information_release",
    "publish_evidence",
}


def _effects(game_id):
    from lockin.archivist_effects import EMPTY, FILENAME, VERSION
    with game_state(game_id, FILENAME, VERSION, EMPTY) as state:
        return dict(state)


def _agenda_events(game_id):
    try:
        from lockin.archivist_agenda_event_store import (
            load_archivist_agenda_event_ledger,
        )
        return load_archivist_agenda_event_ledger(game_id).all_events()
    except Exception:
        return []


def _action_state(game_id):
    payload = read_game_json(game_id, "archivist_actions.json", None) or {}
    return payload


def _ballot(game_id):
    ballot = read_game_json(game_id, "final_ballot.json", None) or {}
    if ballot.get("sealed", True):
        return None
    return ballot


def _true_killer(game_id):
    mystery = read_game_json(game_id, "mystery.json", {}) or {}
    truth = mystery.get("truth") or {}
    return truth.get("killer_id")


def _types(events, kind):
    return [e for e in events if e.get("event_type") == kind]


def _point(earned, reason):
    return {"earned": bool(earned), "reason": reason}


# ---------------------------------------------------------------- agenda

def _agenda_points(agenda, eff, events, ballot, killer, closed, game_events, private):
    plans = eff["plans"]
    effective = [p for p in plans.values() if p["status"] == "effective"]
    opps = list(eff["opportunities"].values())

    if agenda == "loyal":
        restored = _types(events, "fair_access_restoration")
        timely = _types(events, "timely_intervention")
        corrections = [p for p in effective
                       if p["action_id"] == "procedural_announcement"
                       and p["params"].get("notice") == "correction_notice"]
        return {
            "fair_access": _point(restored, "Restored a guest's fair access to a legitimate opportunity."
                                  if restored else "No fair-access restoration recorded yet."),
            "procedure_upheld": _point(timely or corrections,
                                       "Resolved a procedural problem in time without changing the outcome."
                                       if (timely or corrections) else
                                       "No timely intervention or correction recorded yet."),
        }

    if agenda == "corrupt":
        highlighted = {h["evidence_id"] for h in eff["highlights"]}
        connected = {i for c in eff["connections"] for i in c["pair"]}
        own = {eid for eid, info in eff["published"].items()
               if info.get("action_id") in DISCRETIONARY_RELEASES}
        prominent = own & highlighted & connected
        secured = _types(events, "archivist_commitment_secured")
        return {
            "preferred_prominence": _point(prominent,
                "A record the Archivist chose to release was both highlighted and connected."
                if prominent else "No Archivist-released record has been both highlighted and connected."),
            "institutional_advantage": _point(secured,
                "A guest voluntarily honoured a formal offer they had accepted."
                if secured else "No accepted offer has been followed by a commitment yet."),
        }

    if agenda == "chaotic":
        divided = False
        reason = "Waiting for the final ballot to be revealed."
        if ballot is not None:
            valid = [b for b in ballot.get("ballots", {}).values()
                     if not b.get("abstain") and b.get("killer") and b.get("motive")]
            choices = {b["killer"] for b in valid}
            right = sum(1 for b in valid if b["killer"] == killer)
            divided = len(valid) >= 3 and len(choices) >= 3 and right * 2 <= len(valid)
            reason = ("No majority named the Killer, with at least three different accusations."
                      if divided else "The final vote was not divided enough.")
        kinds = {o["key"] for o in opps}
        return {
            "divided_house": _point(divided, reason),
            "complications": _point(len(kinds) >= 2,
                f"{len(kinds)} different optional opportunities or complications took effect (2 needed)."),
        }

    if agenda == "self_interested":
        accepted = _types(events, "archivist_obligation_accepted")
        if not private.get("stake"):
            protected = _point(False, "This game was generated without a stake, so it cannot be judged.")
        elif not (closed and ballot is not None):
            protected = _point(False, "Judged when the game closes and the final ballot is revealed.")
        else:
            disclosed, correct, answered = stake_disclosed(
                private, ballot.get("stake_guesses"), game_events)
            protected = _point(not disclosed,
                f"The stake stayed hidden: {correct} of {answered} guests who answered guessed it."
                if not disclosed else
                f"The stake was disclosed: {correct} of {answered} guests who answered guessed it"
                f" (most of them, and at least {EXPOSURE_THRESHOLD}), or a recorded disclosure named it.")
        return {
            "stake_protected": protected,
            "measurable_advantage": _point(accepted,
                "A guest voluntarily accepted a formal offer."
                if accepted else "No formal offer has been accepted yet."),
        }

    if agenda == "vengeful":
        solved = ballot is not None and (ballot.get("result") or {}).get("result") == "solved"
        grievance = private.get("grievance") or {}
        target = grievance.get("target_account_id")
        hearings = [o for o in opps if o["key"] == "formal_hearing" and o["status"] == "closed"
                    and (target is None or o.get("target") == target)]
        return {
            "accountability": _point(solved,
                "The House correctly named the Killer and motive."
                if solved else "The House has not (yet) solved the case."),
            "redress_process": _point(hearings,
                "A formal hearing for the guest named in the grievance reached a result."
                if hearings else
                "No formal hearing for the guest named in the grievance has reached a result."),
        }

    return {}


# ---------------------------------------------------------------- judgement

def _judgement_points(eff, actions, events_game):
    """PROVISIONAL. No action counts: each point needs a guest to have done
    something with what the Archivist put in front of them."""
    plans = list(eff["plans"].values())
    opps = list(eff["opportunities"].values())

    def records(value):
        return value.values() if isinstance(value, dict) else (value or [])

    strategic_failures = [
        r for key in ("completed", "cancelled", "reservations")
        for r in records(actions.get(key))
        if isinstance(r, dict) and r.get("status") == "strategic_failure"
    ]
    strategic_failures += [p for p in plans if p["status"] == "strategic_failure"]

    used = {
        e.get("metadata", {}).get("evidence_id")
        for e in events_game
        if e.get("event_type") in ("evidence_challenge", "evidence_discovery")
    }
    own = {eid for eid, info in eff["published"].items()
           if info.get("action_id") in DISCRETIONARY_RELEASES}
    relevant = own & used

    taken_up = [o for o in opps if o["kind"] == "challenge"
                and any(r.get("accepted") for r in o.get("responses", {}).values())]
    judged = bool(taken_up) and not strategic_failures

    if judged:
        taken_reason = "A guest chose to take up an opportunity the Archivist opened, and no action misfired."
    elif strategic_failures:
        taken_reason = "An Archivist action ended as a strategic failure."
    else:
        taken_reason = "No guest has taken up an opportunity the Archivist opened yet."

    return {
        "relevant_release": _point(relevant,
            "A record the Archivist released was later used by a guest in a challenge or discovery."
            if relevant else "No Archivist-released record has been used by a guest yet."),
        "opportunity_taken_up": _point(judged, taken_reason),
    }


def _consequence_points(eff, ballot_opened):
    """PROVISIONAL. Judged on what happened to the consequences the Archivist
    created, never on how many there were."""
    opps = list(eff["opportunities"].values())
    complications = [o for o in opps if o["kind"] == "complication"]
    personal = [o for o in opps if o["kind"] == "challenge" and o.get("target")]

    engaged = [o for o in complications if o.get("responses")]
    all_closed = all(o["status"] == "closed" for o in complications)
    answered = [o for o in personal if o.get("result") in ("accepted", "declined")]
    none_open = all(o["status"] == "closed" for o in personal)

    settled = ballot_opened and bool(engaged) and all_closed
    concluded = ballot_opened and bool(answered) and none_open

    return {
        "complications_settled": _point(settled,
            "Guests engaged with a complication the Archivist created, and none was left open at the ballot."
            if settled else
            "Needs a complication that guests engaged with, and none still open when the ballot opens."),
        "offers_concluded": _point(concluded,
            "A guest gave an answer to a personal challenge or hearing, and none was left open at the ballot."
            if concluded else
            "Needs a personal challenge or hearing that its guest answered, and none still open when the ballot opens."),
    }


def archivist_score(game_id):
    """The Archivist's six-point record, worked out fresh each time."""
    private = read_game_json(game_id, "archivist_private.json", {}) or {}
    agenda = (private.get("agenda") or {}).get("key")
    manifest = read_game_json(game_id, "game_manifest.json", {}) or {}
    closed = manifest.get("lifecycle") == "closed"
    eff = _effects(game_id)
    events = _agenda_events(game_id)
    ballot = _ballot(game_id)
    ballot_file = read_game_json(game_id, "final_ballot.json", None) or {}
    try:
        from lockin.game_event_store import load_game_event_ledger
        game_events = load_game_event_ledger(game_id).all_events()
    except Exception:
        game_events = []

    parts = {
        "agenda": _agenda_points(agenda, eff, events, ballot, _true_killer(game_id), closed,
                                 game_events, private),
        "strategic_judgement": _judgement_points(eff, _action_state(game_id), game_events),
        "consequence_management": _consequence_points(eff, bool(ballot_file.get("opened"))),
    }
    total = sum(1 for part in parts.values() for p in part.values() if p["earned"])
    return {"agenda": agenda, "total": min(total, 6), "maximum": 6, "components": parts}
