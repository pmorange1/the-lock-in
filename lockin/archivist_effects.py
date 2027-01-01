"""Gameplay effects of Archivist actions.

The action ledger (archivist_actions.py) only counts resources. This module
is what makes a completed action actually do something in the game:

* each reserved action has a *plan* (its parameters and an optional release
  time) that can be edited or cancelled until it becomes effective;
* executing a plan applies its effect exactly once, then marks the ledger
  reservation complete. After that it cannot be undone;
* if delivery to players fails for a technical reason, the reservation is
  recorded as a technical failure and its resources are refunded.

Safeguards (Game Bible / mission section 5):

* Evidence is only ever *referenced* by ID from the sealed mystery file. The
  House never writes evidence text; released content is copied unchanged.
* Solution records (truth_status "solution_fact") can never be released.
* Nothing here reads or writes ballots, scores or private messages.
* Every opportunity or complication names its counterplay, and guests resolve
  them through their own routes.

The state lives in one game-scoped file, ``archivist_effects.json``.
"""

from copy import deepcopy
from datetime import datetime, timedelta, timezone

from game_store import read_game_json
from lockin.archivist_actions import ACTION_CATALOGUE
from lockin.game_state_store import game_state


FILENAME = "archivist_effects.json"
VERSION = 1
EMPTY = dict(
    plans={},
    effects=[],
    published={},
    highlights=[],
    connections=[],
    opportunities={},
    insights=[],
)

# Fixed procedural wording: the House never improvises rule text.
PROCEDURAL_NOTICES = {
    "rules_reminder": (
        "A reminder from the House: every guest may challenge any record, "
        "and no guest is required to reveal what they know."
    ),
    "deadline_reminder": (
        "A reminder from the House: today's deadlines are listed on the "
        "Today screen. Late submissions are not accepted."
    ),
    "correction_notice": (
        "The House corrects a procedural error. No record, vote or score "
        "has been changed. Affected guests have had their access restored."
    ),
    "ballot_reminder": (
        "A reminder from the House: the final ballot asks for the Killer "
        "and the motive. Ballots stay sealed until the reveal."
    ),
}

# Optional opportunities. Taking part is always voluntary.
CHALLENGES = {
    "open_question": dict(
        special=False,
        text="The House opens a question to every guest. Reply in the app "
             "before it closes; replies are posted to the House.",
        counterplay="Any guest may decline without penalty.",
        hours=24,
    ),
    "evidence_review": dict(
        special=False,
        text="The House invites guests to review the published record "
             "together. Any guest may file a challenge against a record.",
        counterplay="Any guest may decline without penalty.",
        hours=24,
    ),
    "private_trial": dict(
        special=True,
        text="The House offers you a private trial. Accept it and you "
             "receive one prepared House record.",
        counterplay="The guest may decline; declining costs nothing.",
        hours=12,
    ),
    "formal_hearing": dict(
        special=True,
        text="The House opens a formal hearing. You may give a statement, "
             "or decline. The hearing closes either way.",
        counterplay="The guest may decline; no confession is ever required.",
        hours=24,
    ),
}

COMPLICATIONS = {
    "contested_record": dict(
        text="The House marks the record '{title}' as contested. It stays "
             "contested until a guest cites a second published record.",
        counterplay="Any guest can clear it by citing a second published record.",
        hours=24,
    ),
    "split_release": dict(
        text="The House has released one prepared record to two guests only.",
        counterplay="The two guests are free to share it with anyone.",
        hours=24,
    ),
}

INTERVENTIONS = {
    "restore_access": "Restore a guest's access to a record after a verified failure.",
    "extend_window": "Extend an open opportunity or complication by 12 hours.",
}


class ArchivistEffectError(ValueError):
    """Raised when an action's parameters or effect are not allowed."""


def _now():
    return datetime.now(timezone.utc)


def _iso(moment):
    return moment.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _parse(value):
    if value is None:
        return None
    if not isinstance(value, str):
        raise ArchivistEffectError("Times must be ISO 8601 text.")
    try:
        moment = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as error:
        raise ArchivistEffectError("Times must be ISO 8601 text.") from error
    if moment.tzinfo is None:
        raise ArchivistEffectError("Times must include a timezone.")
    return moment.astimezone(timezone.utc)


def _state(game_id):
    return game_state(game_id, FILENAME, VERSION, EMPTY)


def _evidence(game_id):
    mystery = read_game_json(game_id, "mystery.json", {}) or {}
    items = mystery.get("evidence") if isinstance(mystery, dict) else None
    return {
        item["id"]: item
        for item in (items or [])
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    }


def _people(game_id):
    assignments = read_game_json(game_id, "player_assignments.json", []) or []
    guests = {
        str(a["account_id"]) for a in assignments
        if isinstance(a, dict) and not a.get("is_archivist") and a.get("account_id")
        and a.get("status", "active") == "active"
    }
    archivist = next(
        (str(a["account_id"]) for a in assignments
         if isinstance(a, dict) and a.get("is_archivist") and a.get("account_id")),
        None,
    )
    return guests, archivist


def _releasable(item):
    return (
        item.get("truth_status") != "solution_fact"
        and "house_release" in (item.get("discovery_routes") or [])
    )


# ---------------------------------------------------------------- validation

def _need(params, key):
    value = params.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ArchivistEffectError(f"This action needs '{key}'.")
    return value.strip()


def _validate(game_id, action_id, params, state):
    """Check parameters against the game's trusted records."""
    if action_id not in ACTION_CATALOGUE:
        raise ArchivistEffectError("Unknown Archivist action.")
    if not isinstance(params, dict):
        raise ArchivistEffectError("Action parameters must be an object.")
    params = {k: v for k, v in params.items() if v not in (None, "")}
    evidence = _evidence(game_id)
    guests, _ = _people(game_id)
    published = state["published"]

    def releasable_id():
        evidence_id = _need(params, "evidence_id")
        item = evidence.get(evidence_id)
        if item is None:
            raise ArchivistEffectError("That record is not in this case.")
        if not _releasable(item):
            raise ArchivistEffectError(
                "Sealed solution records and records without a House route "
                "can never be released."
            )
        return evidence_id

    def published_id(key="evidence_id"):
        evidence_id = _need(params, key)
        if evidence_id not in published:
            raise ArchivistEffectError("Only published records can be used here.")
        return evidence_id

    def guest(key="recipient_account_id"):
        account = _need(params, key)
        if account not in guests:
            raise ArchivistEffectError("That guest is not active in this game.")
        return account

    if action_id == "information_release":
        releasable_id()
        if "recipient_account_id" in params:
            guest()
    elif action_id in ("accelerated_information_release", "publish_evidence"):
        if releasable_id() in published:
            raise ArchivistEffectError("That record is already published.")
    elif action_id == "highlight_evidence":
        published_id()
    elif action_id == "connect_evidence":
        first, second = published_id("evidence_id"), published_id("second_evidence_id")
        pair = sorted((first, second))
        if first == second:
            raise ArchivistEffectError("Choose two different records.")
        if pair in [sorted(c["pair"]) for c in state["connections"]]:
            raise ArchivistEffectError("Those records are already connected.")
    elif action_id == "procedural_announcement":
        if _need(params, "notice") not in PROCEDURAL_NOTICES:
            raise ArchivistEffectError("Unknown procedural notice.")
    elif action_id == "information_announcement":
        published_id()
    elif action_id in ("standard_challenge", "special_challenge"):
        spec = CHALLENGES.get(_need(params, "challenge"))
        if spec is None:
            raise ArchivistEffectError("Unknown challenge.")
        if spec["special"] != (action_id == "special_challenge"):
            raise ArchivistEffectError(
                "Special challenges need the special-challenge action."
            )
        if spec["special"]:
            guest()
    elif action_id == "major_complication":
        kind = _need(params, "complication")
        if kind not in COMPLICATIONS:
            raise ArchivistEffectError("Unknown complication.")
        if kind == "contested_record":
            published_id()
        else:
            releasable_id()
            first, second = guest("recipient_account_id"), guest("second_recipient_account_id")
            if first == second:
                raise ArchivistEffectError("Choose two different guests.")
    elif action_id == "major_intervention":
        kind = _need(params, "intervention")
        if kind not in INTERVENTIONS:
            raise ArchivistEffectError("Unknown intervention.")
        if kind == "restore_access":
            releasable_id()
            guest()
            _need(params, "failure_reference")
        else:
            opp = state["opportunities"].get(_need(params, "opportunity_id"))
            if opp is None or opp["status"] != "open":
                raise ArchivistEffectError("Only an open opportunity can be extended.")
    elif action_id == "structured_interaction":
        guest()
        _need(params, "offer_type")
    # insight takes no parameters.
    return params


# ---------------------------------------------------------------- planning

def plan_action(game_id, reservation, params=None, release_at=None, actor=None):
    """Store the plan for a freshly reserved action."""
    with _state(game_id) as state:
        rid = reservation["reservation_id"]
        if rid in state["plans"]:
            raise ArchivistEffectError("This reservation already has a plan.")
        clean = _validate(game_id, reservation["action_id"], params or {}, state)
        release = _parse(release_at)
        state["plans"][rid] = dict(
            reservation_id=rid,
            action_id=reservation["action_id"],
            day=reservation["day"],
            params=clean,
            release_at=_iso(release) if release else None,
            actor=actor,
            status="scheduled",
        )
        return deepcopy(state["plans"][rid])


def validate_plan(game_id, action_id, params=None, release_at=None):
    """Check a plan before any resources are reserved."""
    with _state(game_id) as state:
        _validate(game_id, action_id, params or {}, state)
    _parse(release_at)


def update_plan(game_id, reservation_id, params=None, release_at=None):
    """Change a scheduled action before it becomes effective."""
    with _state(game_id) as state:
        plan = state["plans"].get(reservation_id)
        if plan is None or plan["status"] != "scheduled":
            raise ArchivistEffectError(
                "Only a scheduled action can be changed; effective actions are final."
            )
        if params is not None:
            plan["params"] = _validate(game_id, plan["action_id"], params, state)
        if release_at is not None:
            release = _parse(release_at) if release_at else None
            plan["release_at"] = _iso(release) if release else None
        return deepcopy(plan)


def has_plan(game_id, reservation_id):
    with _state(game_id) as state:
        return reservation_id in state["plans"]


def drop_plan(game_id, reservation_id, status):
    """Mark a plan cancelled (or technically failed) before it took effect."""
    with _state(game_id) as state:
        plan = state["plans"].get(reservation_id)
        if plan is not None and plan["status"] == "scheduled":
            plan["status"] = status


# ---------------------------------------------------------------- delivery

def _default_deliver(game_id, kind, message, account_id=None, ref=None):
    import account_store
    if kind == "announcement":
        return account_store.publish_game_announcement(game_id, message)
    return account_store.record_game_scheduled_release(
        game_id=game_id,
        schedule_id=ref,
        send_at=_iso(_now()),
        target_type="dm" if account_id else "group",
        payload={"message": message, "source": "archivist"},
        account_id=account_id,
        release_source="manual",
    )


def _record_text(item):
    # Verbatim copy of the prepared record: title, content and source.
    return f"{item['title']}\n\n{item['content']}\n\nSource: {item['source']}"


def _open(state, opp_id, kind, key, text, counterplay, hours, now, **extra):
    state["opportunities"][opp_id] = dict(
        opportunity_id=opp_id, kind=kind, key=key, text=text,
        counterplay=counterplay, opened_at=_iso(now),
        closes_at=_iso(now + timedelta(hours=hours)),
        status="open", result=None, responses={}, **extra,
    )


def _apply(game_id, plan, state, deliver, now):
    """Apply one plan's effect. Returns a short effect summary."""
    action, p, rid = plan["action_id"], plan["params"], plan["reservation_id"]
    evidence = _evidence(game_id)
    ref = f"archivist-{rid}"
    day = plan["day"]

    def publish(evidence_id, account_id=None, note=None):
        item = evidence[evidence_id]
        deliver(game_id, "release", _record_text(item), account_id=account_id,
                ref=ref if not note else f"{ref}-{note}")
        if account_id is None:
            state["published"].setdefault(evidence_id, dict(
                day=day, reservation_id=rid, action_id=action))

    if action == "information_release":
        publish(p["evidence_id"], p.get("recipient_account_id"))
        return "Released '%s' %s." % (
            evidence[p["evidence_id"]]["title"],
            "privately to one guest" if p.get("recipient_account_id") else "to the House")
    if action in ("accelerated_information_release", "publish_evidence"):
        publish(p["evidence_id"])
        return "Published '%s' to the House." % evidence[p["evidence_id"]]["title"]
    if action == "highlight_evidence":
        title = evidence[p["evidence_id"]]["title"]
        deliver(game_id, "announcement",
                f"The House draws every guest's attention to the record '{title}'.")
        state["highlights"].append(dict(evidence_id=p["evidence_id"], day=day, reservation_id=rid))
        return f"Highlighted '{title}'."
    if action == "connect_evidence":
        a, b = evidence[p["evidence_id"]]["title"], evidence[p["second_evidence_id"]]["title"]
        deliver(game_id, "announcement",
                f"The House places two records side by side: '{a}' and '{b}'. "
                "It makes no claim about what links them.")
        state["connections"].append(dict(
            pair=[p["evidence_id"], p["second_evidence_id"]], day=day, reservation_id=rid))
        return f"Connected '{a}' and '{b}'."
    if action == "procedural_announcement":
        deliver(game_id, "announcement", PROCEDURAL_NOTICES[p["notice"]])
        return "Posted the '%s' notice." % p["notice"].replace("_", " ")
    if action == "information_announcement":
        item = evidence[p["evidence_id"]]
        deliver(game_id, "announcement",
                f"The House restates the published record '{item['title']}': {item['content']}")
        return f"Restated '{item['title']}' to the House."
    if action in ("standard_challenge", "special_challenge"):
        spec = CHALLENGES[p["challenge"]]
        target = p.get("recipient_account_id")
        deliver(game_id, "release", spec["text"], account_id=target, ref=ref)
        _open(state, rid, "challenge", p["challenge"], spec["text"],
              spec["counterplay"], spec["hours"], now, target=target,
              reward_evidence_id=p.get("evidence_id"))
        return "Opened the '%s' challenge." % p["challenge"].replace("_", " ")
    if action == "major_complication":
        spec = COMPLICATIONS[p["complication"]]
        if p["complication"] == "contested_record":
            text = spec["text"].format(title=evidence[p["evidence_id"]]["title"])
            deliver(game_id, "announcement", text)
        else:
            text = spec["text"]
            publish(p["evidence_id"], p["recipient_account_id"], "a")
            publish(p["evidence_id"], p["second_recipient_account_id"], "b")
        _open(state, rid, "complication", p["complication"], text,
              spec["counterplay"], spec["hours"], now, evidence_id=p["evidence_id"])
        return "Started the '%s' complication." % p["complication"].replace("_", " ")
    if action == "major_intervention":
        if p["intervention"] == "restore_access":
            publish(p["evidence_id"], p["recipient_account_id"])
            return "Restored one guest's access to '%s'." % evidence[p["evidence_id"]]["title"]
        opp = state["opportunities"][p["opportunity_id"]]
        if opp["status"] != "open":
            raise ArchivistEffectError("That opportunity has already closed.")
        opp["closes_at"] = _iso(_parse(opp["closes_at"]) + timedelta(hours=12))
        deliver(game_id, "announcement", "The House extends an open opportunity by 12 hours.")
        return "Extended an open opportunity by 12 hours."
    if action == "structured_interaction":
        from lockin.archivist_interaction_store import create_archivist_offer
        offer = create_archivist_offer(
            game_id, plan["actor"] or _people(game_id)[1],
            p["recipient_account_id"], p["offer_type"])
        plan["offer_id"] = offer["offer_id"]
        return "Sent a formal offer to one guest."
    if action == "insight":
        open_items = [o for o in state["opportunities"].values() if o["status"] == "open"]
        highlighted = {h["evidence_id"] for h in state["highlights"]}
        insight = dict(
            day=day, reservation_id=rid,
            published=len(state["published"]),
            never_highlighted=sorted(set(state["published"]) - highlighted),
            open_opportunities=len(open_items),
            unreleased=sorted(i for i, e in evidence.items()
                              if _releasable(e) and i not in state["published"]),
        )
        state["insights"].append(insight)
        return "Insight recorded for the Archivist only."
    raise ArchivistEffectError("This action has no effect defined.")


def execute_plan(game_id, reservation_id, deliver=None, now=None):
    """Make one scheduled action effective. Returns (status, summary).

    status is "completed" or "technical_failure". Rule errors (for example
    a record that is now contested) are raised so nothing is consumed.
    """
    from lockin.archivist_action_store import update_archivist_action_ledger

    deliver = deliver or _default_deliver
    now = now or _now()
    with _state(game_id) as state:
        plan = state["plans"].get(reservation_id)
        if plan is None or plan["status"] != "scheduled":
            raise ArchivistEffectError("This action is not waiting to take effect.")
        # Re-check against the records as they are now.
        plan["params"] = _validate(game_id, plan["action_id"], plan["params"], state)
        try:
            summary = _apply(game_id, plan, state, deliver, now)
        except ArchivistEffectError:
            raise
        except Exception as error:  # delivery or storage outside the Archivist's control
            plan["status"] = "technical_failure"
            plan["failure"] = str(error)[:200]
            failed = True
        else:
            failed = False
            plan["status"] = "effective"
            plan["effective_at"] = _iso(now)
            plan["summary"] = summary
            state["effects"].append(dict(
                reservation_id=reservation_id, action_id=plan["action_id"],
                day=plan["day"], at=_iso(now), summary=summary))
    if failed:
        update_archivist_action_ledger(
            game_id, "technical_failure", reservation_id,
            "Delivery failed; resources refunded.")
        return "technical_failure", plan["failure"]
    update_archivist_action_ledger(game_id, "complete", reservation_id)
    return "completed", summary


def run_due_actions(game_id, now=None, deliver=None):
    """Execute every scheduled action whose release time has passed.

    Called by the background worker, so scheduled actions happen without the
    Archivist being online.
    """
    now = now or _now()
    with _state(game_id) as state:
        due = [
            rid for rid, plan in state["plans"].items()
            if plan["status"] == "scheduled" and plan["release_at"]
            and _parse(plan["release_at"]) <= now
        ]
        for opp in state["opportunities"].values():
            if opp["status"] == "open" and _parse(opp["closes_at"]) <= now:
                opp["status"] = "closed"
                opp["result"] = opp["result"] or "expired"
    results = []
    for rid in sorted(due):
        try:
            results.append((rid,) + execute_plan(game_id, rid, deliver, now))
        except ArchivistEffectError as error:
            results.append((rid, "blocked", str(error)))
    return results


def process_all_games(now=None):
    """Worker entry point: run due Archivist actions for every started game."""
    from account_store import list_started_game_ids
    total = 0
    for game_id in list_started_game_ids():
        try:
            total += sum(1 for r in run_due_actions(game_id, now) if r[1] == "completed")
        except Exception as error:
            print(f"Archivist action worker error for {game_id}: {error}")
    return total


# ---------------------------------------------------------------- guest responses

def respond_to_opportunity(game_id, opportunity_id, account_id, accept,
                           second_evidence_id=None, deliver=None, now=None):
    """A guest takes part in (or declines) an opportunity or complication."""
    deliver = deliver or _default_deliver
    now = now or _now()
    guests, _ = _people(game_id)
    if account_id not in guests:
        raise ArchivistEffectError("Only active guests can respond.")
    with _state(game_id) as state:
        opp = state["opportunities"].get(opportunity_id)
        if opp is None or opp["status"] != "open":
            raise ArchivistEffectError("This opportunity is not open.")
        if _parse(opp["closes_at"]) <= now:
            opp.update(status="closed", result=opp["result"] or "expired")
            raise ArchivistEffectError("This opportunity has closed.")
        if opp.get("target") and opp["target"] != account_id:
            raise ArchivistEffectError("This opportunity was offered to another guest.")
        if account_id in opp["responses"]:
            raise ArchivistEffectError("You have already responded.")
        opp["responses"][account_id] = dict(accepted=bool(accept), at=_iso(now))
        if opp["key"] == "contested_record":
            if accept:
                if second_evidence_id not in state["published"] or \
                        second_evidence_id == opp["evidence_id"]:
                    raise ArchivistEffectError("Cite a different published record.")
                opp.update(status="closed", result="cleared_by_guest", cleared_by=account_id)
                deliver(game_id, "announcement",
                        "A guest has cited a second record. The contested mark is removed.")
        elif opp.get("target"):
            opp.update(status="closed", result="accepted" if accept else "declined")
            reward = opp.get("reward_evidence_id")
            if accept and opp["key"] == "private_trial" and reward:
                item = _evidence(game_id).get(reward)
                if item and _releasable(item):
                    deliver(game_id, "release", _record_text(item), account_id=account_id,
                            ref=f"archivist-{opportunity_id}-reward")
        return deepcopy(opp)


def effects_view(game_id, for_archivist=True):
    """What the GM screen (or, without private parts, a guest) sees."""
    with _state(game_id) as state:
        view = deepcopy(state)
    if not for_archivist:
        view = dict(
            opportunities={k: dict(v, responses={}) for k, v in view["opportunities"].items()
                           if not v.get("target")},
            highlights=view["highlights"], connections=view["connections"],
        )
    return view


def planning_options(game_id):
    """Records and guests the GM form can choose from (Archivist only)."""
    with _state(game_id) as state:
        published = set(state["published"])
        opportunities = [
            dict(opportunity_id=k, key=v["key"], closes_at=v["closes_at"])
            for k, v in state["opportunities"].items() if v["status"] == "open"
        ]
    assignments = read_game_json(game_id, "player_assignments.json", []) or []
    return dict(
        evidence=[
            dict(id=i, title=e.get("title", i), releasable=_releasable(e),
                 published=i in published)
            for i, e in _evidence(game_id).items()
            if e.get("truth_status") != "solution_fact"
        ],
        guests=[
            dict(account_id=str(a["account_id"]), name=a.get("player_name") or "Guest")
            for a in assignments
            if isinstance(a, dict) and not a.get("is_archivist") and a.get("account_id")
            and a.get("status", "active") == "active"
        ],
        open_opportunities=opportunities,
    )


# Which form fields each action needs (the GM screen builds its form from this).
ACTION_FIELDS = {
    "information_release": ["evidence_release", "recipient_optional"],
    "accelerated_information_release": ["evidence_release"],
    "publish_evidence": ["evidence_release"],
    "highlight_evidence": ["evidence_published"],
    "connect_evidence": ["evidence_published", "second_evidence_published"],
    "procedural_announcement": ["notice"],
    "information_announcement": ["evidence_published"],
    "standard_challenge": ["challenge_public"],
    "special_challenge": ["challenge_special", "recipient", "reward_optional"],
    "major_complication": ["complication", "evidence_any", "recipient_optional",
                           "second_recipient_optional"],
    "major_intervention": ["intervention", "evidence_release_optional", "recipient_optional",
                           "failure_reference_optional", "opportunity_optional"],
    "structured_interaction": ["recipient", "offer_type"],
    "insight": [],
}


def catalogue_help():
    """Plain-language parameters for the GM form."""
    return dict(
        procedural_notices=PROCEDURAL_NOTICES,
        challenges={k: dict(special=v["special"], text=v["text"], counterplay=v["counterplay"])
                    for k, v in CHALLENGES.items()},
        complications={k: dict(counterplay=v["counterplay"]) for k, v in COMPLICATIONS.items()},
        interventions=INTERVENTIONS,
        fields=ACTION_FIELDS,
        offer_types=sorted(__import__(
            "lockin.archivist_interaction_store", fromlist=["OFFER_TYPES"]).OFFER_TYPES),
    )
