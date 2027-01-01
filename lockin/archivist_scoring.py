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

def _agenda_points(agenda, eff, events, ballot, killer, closed, game_events):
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
        disclosed = any(
            e.get("event_type") == "disclosure"
            and (e.get("metadata") or {}).get("subject") == "archivist_stake"
            for e in game_events
        )
        return {
            "stake_protected": _point(closed and not disclosed,
                "The Archivist's stake stayed undisclosed to the end."
                if closed and not disclosed else "Judged when the game closes."),
            "measurable_advantage": _point(accepted,
                "A guest voluntarily accepted a formal offer."
                if accepted else "No formal offer has been accepted yet."),
        }

    if agenda == "vengeful":
        solved = ballot is not None and (ballot.get("result") or {}).get("result") == "solved"
        hearings = [o for o in opps if o["key"] == "formal_hearing" and o["status"] == "closed"]
        return {
            "accountability": _point(solved,
                "The House correctly named the Killer and motive."
                if solved else "The House has not (yet) solved the case."),
            "redress_process": _point(hearings,
                "A formal hearing was opened and completed."
                if hearings else "No formal hearing has been completed."),
        }

    return {}


# ---------------------------------------------------------------- judgement

def _judgement_points(eff, actions, events_game):
    plans = list(eff["plans"].values())
    effective = [p for p in plans if p["status"] == "effective"]
    def records(value):
        return value.values() if isinstance(value, dict) else (value or [])

    strategic_failures = [
        r for key in ("completed", "cancelled", "reservations")
        for r in records(actions.get(key))
        if isinstance(r, dict) and r.get("status") == "strategic_failure"
    ]
    strategic_failures += [p for p in plans if p["status"] == "strategic_failure"]
    days = {p["day"] for p in effective}

    used = {
        e.get("metadata", {}).get("evidence_id")
        for e in events_game
        if e.get("event_type") in ("evidence_challenge", "evidence_discovery")
    }
    own = {eid for eid, info in eff["published"].items()
           if info.get("action_id") in DISCRETIONARY_RELEASES}
    relevant = own & used

    return {
        "relevant_release": _point(relevant,
            "A record the Archivist released was later used by a guest in a challenge or discovery."
            if relevant else "No Archivist-released record has been used by a guest yet."),
        "disciplined_play": _point(
            not strategic_failures and len(effective) >= 3 and len(days) >= 2,
            f"{len(effective)} effective actions over {len(days)} days, "
            f"{len(strategic_failures)} strategic failures (need 3+, 2+ days, none failed)."),
    }


def _consequence_points(eff, ballot_opened):
    opps = list(eff["opportunities"].values())
    complications = [o for o in opps if o["kind"] == "complication"]
    challenges = [o for o in opps if o["kind"] == "challenge" and o.get("target")]

    def settled(items):
        return items and all(o["status"] == "closed" for o in items)

    return {
        "complications_settled": _point(ballot_opened and settled(complications),
            "Every complication was settled before the final ballot opened."
            if ballot_opened and settled(complications)
            else "Needs at least one complication, all settled before the ballot."),
        "offers_concluded": _point(ballot_opened and settled(challenges),
            "Every personal challenge or hearing reached a result before the ballot."
            if ballot_opened and settled(challenges)
            else "Needs at least one personal challenge, all concluded before the ballot."),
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
        "agenda": _agenda_points(agenda, eff, events, ballot, _true_killer(game_id), closed, game_events),
        "strategic_judgement": _judgement_points(eff, _action_state(game_id), game_events),
        "consequence_management": _consequence_points(eff, bool(ballot_file.get("opened"))),
    }
    total = sum(1 for part in parts.values() for p in part.values() if p["earned"])
    return {"agenda": agenda, "total": min(total, 6), "maximum": 6, "components": parts}
