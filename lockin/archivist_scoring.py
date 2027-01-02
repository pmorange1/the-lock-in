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


def _accepted_offers(game_id):
    """Formal offers a guest chose to accept (archivist_interactions.json)."""
    payload = read_game_json(game_id, "archivist_interactions.json", None) or {}
    return [o for o in payload.get("offers", []) if o.get("status") == "accepted"]


def _when(value):
    from datetime import datetime
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def _true_killer(game_id):
    mystery = read_game_json(game_id, "mystery.json", {}) or {}
    truth = mystery.get("truth") or {}
    return killer_account(game_id, truth.get("killer_id"))


def killer_account(game_id, killer_guest_id):
    """Ballots name guests by account ID; the mystery names them by guest ID."""
    assignments = read_game_json(game_id, "player_assignments.json", []) or []
    for item in assignments:
        if isinstance(item, dict) and item.get("guest_id") == killer_guest_id and item.get("account_id"):
            return str(item["account_id"])
    return killer_guest_id


def _types(events, kind):
    return [e for e in events if e.get("event_type") == kind]


def _point(earned, reason):
    return {"earned": bool(earned), "reason": reason}


# ---------------------------------------------------------------- agenda

def _agenda_points(agenda, eff, events, ballot, killer, closed, game_events, private,
                   offers=()):
    plans = eff["plans"]
    opps = list(eff["opportunities"].values())
    issues = list((eff.get("issues") or {}).values())
    guest_used = {
        e.get("metadata", {}).get("evidence_id")
        for e in game_events
        if e.get("event_type") in ("evidence_challenge", "evidence_discovery")
    }

    if agenda == "loyal":
        # Only failures the server recorded count, and only resolutions the
        # server carried out. A correction notice on its own earns nothing,
        # and a reference typed by the Archivist is never accepted.
        def verified(issue):
            r = issue.get("resolution") or {}
            return issue["status"] == "resolved" and r.get("outcome_unchanged")
        restored = [i for i in issues if i["kind"] == "access_failure" and verified(i)
                    and (i["resolution"] or {}).get("how") == "restore_access"]
        upheld = [i for i in issues if verified(i) and i["resolution"].get("in_time")
                  and i.get("acknowledged")
                  and _when(i["acknowledged"]["at"]) >= _when(i["resolution"]["at"])]
        return {
            "fair_access": _point(restored,
                "Restored access after a recorded access failure, with the outcome unchanged."
                if restored else "No recorded access failure has been restored yet."),
            "procedure_upheld": _point(upheld,
                "Resolved a recorded procedural problem in time, outcome unchanged, then posted the correction."
                if upheld else
                "Needs a recorded problem resolved within 24 hours, then a correction notice for it."),
        }

    if agenda == "corrupt":
        # Institutional authority used for advantage, judged on what guests
        # did with it, not on how busy the Archivist was.
        highlighted = {h["evidence_id"] for h in eff["highlights"]}
        own = {eid for eid, info in eff["published"].items()
               if info.get("action_id") in DISCRETIONARY_RELEASES}
        shaped = own & highlighted & guest_used
        secured = _types(events, "archivist_commitment_secured") or offers
        return {
            "preferred_prominence": _point(shaped,
                "A record the Archivist released and highlighted was then used by a guest."
                if shaped else "No record the Archivist released and highlighted has been used by a guest yet."),
            "institutional_advantage": _point(secured,
                "A guest chose to accept a formal House offer from the Archivist."
                if secured else "No formal offer has been accepted yet."),
        }

    if agenda == "chaotic":
        # Agreed rule: no majority of valid votes names the Killer, and at
        # least three different guests cast valid votes. A valid vote is the
        # same as in the collective outcome: not an abstention, and naming
        # a Killer and a listed motive. The accusations may all be the same.
        from lockin.motive_catalogue import canonical
        divided = False
        reason = "Waiting for the final ballot to be revealed."
        if ballot is not None:
            valid = {guest: b for guest, b in ballot.get("ballots", {}).items()
                     if not b.get("abstain") and b.get("killer") and canonical(b.get("motive"))}
            right = sum(1 for b in valid.values() if b["killer"] == killer)
            divided = len(valid) >= 3 and right * 2 <= len(valid)
            if divided:
                reason = f"No majority named the Killer ({right} of {len(valid)} valid votes)."
            elif len(valid) < 3:
                reason = f"Only {len(valid)} guests cast valid votes (3 needed)."
            else:
                reason = f"A majority named the Killer ({right} of {len(valid)} valid votes)."
        kinds = {
            o["key"] for o in opps
            if o.get("responses")
            or o.get("result") == "cleared_by_guest"
        }
        return {
            "divided_house": _point(divided, reason),
            "complications": _point(len(kinds) >= 2,
                f"{len(kinds)} different optional opportunities or complications took effect (2 needed)."),
        }

    if agenda == "self_interested":
        accepted = _types(events, "archivist_obligation_accepted") or offers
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
        opened_at = ballot.get("opened_at") if ballot else None
        hearings = [
            o for o in opps
            if opened_at
            and target
            and o["key"] == "formal_hearing"
            and o["status"] == "closed"
            and o.get("target") == target
            and o.get("result") in {"accepted", "declined", "expired"}
            and o.get("closed_at")
            and _when(o["closed_at"]) < _when(opened_at)
        ]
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
    """Reward meaningful guest use of the Archivist's decisions."""
    opps = list(eff["opportunities"].values())

    used = {
        e.get("metadata", {}).get("evidence_id")
        for e in events_game
        if e.get("event_type") in ("evidence_challenge", "evidence_discovery")
    }
    own = {
        eid for eid, info in eff["published"].items()
        if info.get("action_id") in DISCRETIONARY_RELEASES
    }
    relevant = own & used

    taken_up = [
        o for o in opps
        if o["kind"] == "challenge"
        and any(r.get("accepted") for r in o.get("responses", {}).values())
    ]

    judged = bool(taken_up)

    return {
        "relevant_release": _point(
            relevant,
            "A record the Archivist released was later used by a guest in a challenge or discovery."
            if relevant else
            "No Archivist-released record has been used by a guest yet."
        ),
        "opportunity_taken_up": _point(
            judged,
            "A guest chose to take up an opportunity the Archivist opened."
            if judged else
            "No guest has taken up an opportunity the Archivist opened yet."
        ),
    }

def _consequence_points(eff, ballot_opened, opened_at=None):
    """Judge how the Archivist's opportunities were concluded."""
    opps = list(eff["opportunities"].values())
    complications = [
        o for o in opps
        if o["kind"] == "complication"
        and o.get("key") == "contested_record"
    ]
    personal = [
        o for o in opps
        if o["kind"] == "challenge" and o.get("target")
    ]

    def closed_by_ballot(o):
        if not opened_at:
            return o["status"] == "closed"

        cutoff = _when(opened_at)

        if o["status"] == "closed":
            ended = o.get("closed_at")
            return bool(ended) and _when(ended) < cutoff

        if o["status"] == "open":
            deadline = o.get("closes_at")
            return bool(deadline) and _when(deadline) < cutoff

        return False

    engaged = [
        o for o in complications
        if o.get("result") == "cleared_by_guest"
    ]
    all_closed = all(closed_by_ballot(o) for o in complications)
    terminal_results = {"accepted", "declined", "expired"}
    none_open = all(
        o.get("result") in terminal_results and closed_by_ballot(o)
        for o in personal
    )

    settled = ballot_opened and bool(engaged) and all_closed
    concluded = ballot_opened and bool(personal) and none_open

    return {
        "complications_settled": _point(
            settled,
            "Guests engaged with a complication the Archivist created, and none was left open at the ballot."
            if settled else
            "Needs a complication guests engaged with, and none still open when the ballot opens."
        ),
        "offers_concluded": _point(
            concluded,
            "Every personal challenge or hearing reached a terminal outcome before the ballot opened."
            if concluded else
            "Needs at least one personal challenge or hearing, with none still open when the ballot opens."
        ),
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
                                 game_events, private, _accepted_offers(game_id)),
        "strategic_judgement": _judgement_points(eff, _action_state(game_id), game_events),
        "consequence_management": _consequence_points(eff, bool(ballot_file.get("opened")),
                                                      ballot_file.get("opened_at")),
    }
    total = sum(1 for part in parts.values() for p in part.values() if p["earned"])
    return {"agenda": agenda, "total": min(total, 6), "maximum": 6, "components": parts}
