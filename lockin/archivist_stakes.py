"""Archivist stakes and grievances, written before the game begins.

Role & Ability Specification 20.4: the Self-interested Archivist protects an
established personal interest, and "the scenario must establish the relevant
stake before the game begins". 20.5: the Vengeful Archivist seeks
accountability for established wrongdoing.

Both are drawn once, during case generation, from the game's seeded random
generator, and saved only in the Archivist's private file. Nothing here
changes the murder truth, the evidence or any guest's knowledge.

The Loyal Archivist gets a procedural issue instead: a filing error
written into the scenario (see create_procedural_issue).

How they are judged (docs/design/ARCHIVIST_ACHIEVEMENTS.md):
- A stake counts as disclosed when at least EXPOSURE_THRESHOLD guests pick it
  correctly on the optional final-ballot question and they are more than half
  of the guests who answered it (so lucky guesses among five options rarely
  count), or when a trusted `disclosure` game event cites its fact_id. No one
  ticks anything by hand.
- A grievance names one guest (never the Killer). A formal hearing for that
  guest that reaches any result, including a decline, completes the redress.
"""

EXPOSURE_THRESHOLD = 2
STAKE_FACT_ID = "archivist_stake"
GRIEVANCE_FACT_ID = "archivist_grievance"

# Five stakes per foundation: one is the Archivist's, the other four are the
# decoys on the guests' final-ballot question.
STAKES = {
    "country_estate": [
        ("estate_loan", "A private loan from the estate accounts", "You borrowed from the estate accounts and the loan is still unpaid."),
        ("altered_will", "A quiet change to the family will", "You witnessed a late change to the will and kept a copy for yourself."),
        ("sold_heirloom", "A missing family heirloom", "You sold an heirloom you were trusted to keep and replaced it with a copy."),
        ("forged_deeds", "Forged boundary deeds", "You forged the deeds that moved the estate boundary onto your own land."),
        ("gambling_debt", "A gambling debt", "You owe a gambling debt that only the estate's money could cover."),
    ],
    "private_celebration": [
        ("guest_list", "Who was left off the guest list", "You struck a name from the guest list to keep an old secret buried."),
        ("gift_fund", "The shared gift fund", "You took money from the shared gift fund and hoped no one would count it."),
        ("old_letter", "An old love letter", "You still hold a letter that would embarrass the hosts if it were read out."),
        ("broken_promise", "A broken promise to the hosts", "You promised to stand aside for the hosts and quietly went back on it."),
        ("sold_story", "A story sold to the papers", "You sold the story of this celebration to a gossip column."),
    ],
    "corporate_retreat": [
        ("expense_claims", "Inflated expense claims", "You signed off inflated expense claims, including your own."),
        ("stolen_pitch", "Credit for a winning pitch", "You presented a colleague's pitch as your own and won the promotion it earned."),
        ("leaked_figures", "Leaked quarterly figures", "You passed the quarterly figures to a rival firm before they were published."),
        ("side_contract", "A side contract", "You run a side business that bids against the company's own clients."),
        ("falsified_audit", "A falsified audit", "You signed an audit you knew to be false."),
    ],
    "winter_retreat": [
        ("cancelled_rescue", "A cancelled rescue call", "You cancelled an earlier rescue call to keep the group snowed in."),
        ("hidden_supplies", "A hidden store of supplies", "You kept a store of supplies back for yourself while others went short."),
        ("forged_booking", "A forged booking", "You forged the booking that brought everyone here."),
        ("damaged_radio", "The damaged radio", "You damaged the radio so that no one could call out."),
        ("old_accident", "An old accident", "You caused an accident on an earlier trip and let it be written off as bad luck."),
    ],
    "exclusive_weekend": [
        ("false_identity", "An assumed name", "You are here under a name that is not your own."),
        ("sold_invitations", "Sold invitations", "You sold invitations to this weekend to people who were never vetted."),
        ("private_recordings", "Private recordings", "You have been recording the guests' conversations for a buyer."),
        ("blackmail_file", "A blackmail file", "You keep a file of the other guests' secrets for leverage."),
        ("unpaid_host", "An unpaid host", "You owe the host a fortune and came to stall for time."),
    ],
}

# The wrongdoing the Vengeful Archivist wants answered. "{guest}" is filled
# with the opaque guest ID of the guest it concerns.
GRIEVANCES = {
    "country_estate": "Guest {guest} once had you dismissed from the family's service on a false accusation of theft.",
    "private_celebration": "Guest {guest} spread the rumour that ended your engagement and never took it back.",
    "corporate_retreat": "Guest {guest} reported you for their own misconduct and let you take the blame.",
    "winter_retreat": "Guest {guest} left you behind on the mountain years ago and told everyone you had turned back.",
    "exclusive_weekend": "Guest {guest} ruined your reputation with a story they knew to be false.",
}


def create_stake(foundation_key, rng):
    """The Self-interested Archivist's stake, plus the four decoy options."""
    pool = STAKES[foundation_key]
    key, label, summary = rng.choice(pool)
    options = [{"key": k, "label": l} for k, l, _ in pool]
    rng.shuffle(options)
    return {
        "fact_id": STAKE_FACT_ID,
        "key": key,
        "label": label,
        "summary": summary,
        "options": options,
    }


def create_grievance(foundation_key, guest_ids, killer_id, account_for, rng):
    """The Vengeful Archivist's grievance against one guest who is not the Killer."""
    candidates = sorted(g for g in guest_ids if g != killer_id)
    target = rng.choice(candidates)
    return {
        "fact_id": GRIEVANCE_FACT_ID,
        "target_guest_id": target,
        "target_account_id": account_for[target],
        "summary": GRIEVANCES[foundation_key].format(guest=target),
    }


def create_procedural_issue(guest_ids, account_for, evidence, rng):
    """The Loyal Archivist's pre-game procedural problem: a filing error that
    keeps one guest from receiving one House record on Day 2 or 3. It becomes
    a server-recorded access failure when that day's House opens, and the
    Archivist can restore the guest's access. Restoring needs nothing from
    the guest, so no one has to cooperate."""
    records = sorted(
        (item for item in evidence or []
         if isinstance(item, dict) and item.get("truth_status") != "solution_fact"
         and "house_release" in (item.get("discovery_routes") or [])),
        key=lambda item: item["id"])
    if not records:
        return None
    item = rng.choice(records)
    guest = rng.choice(sorted(guest_ids))
    day = rng.choice([2, 3])
    return {
        "issue_id": "scenario-filing-error",
        "day": day,
        "guest_id": guest,
        "account_id": account_for[guest],
        "evidence_id": item["id"],
        "summary": (f"A filing error: guest {guest}'s copy of the House record "
                    f"'{item.get('title', item['id'])}' was never delivered on Day {day}."),
    }


def create_for_agenda(agenda_key, foundation_key, guest_ids, killer_id, account_for, rng,
                      evidence=None):
    """Whatever the assigned agenda needs before the game begins (or nothing)."""
    if agenda_key == "loyal":
        issue = create_procedural_issue(guest_ids, account_for, evidence, rng)
        return {"procedural_issues": [issue]} if issue else {}
    if agenda_key == "self_interested":
        return {"stake": create_stake(foundation_key, rng)}
    if agenda_key == "vengeful":
        return {"grievance": create_grievance(foundation_key, guest_ids, killer_id, account_for, rng)}
    return {}


def public_stake_question(private):
    """Options for the optional final-ballot question, never the answer."""
    stake = (private or {}).get("stake")
    if not stake:
        return None
    return {
        "question": "What was the Archivist protecting? (optional)",
        "options": [dict(o) for o in stake["options"]],
    }


def stake_disclosed(private, guesses, game_events=()):
    """(disclosed, correct, answered) for the Archivist's stake."""
    stake = (private or {}).get("stake")
    if not stake:
        return False, 0, 0
    answers = [g for g in (guesses or {}).values() if g]
    correct = sum(1 for g in answers if g == stake["key"])
    by_ballot = correct >= EXPOSURE_THRESHOLD and correct * 2 > len(answers)
    by_event = any(
        e.get("event_type") == "disclosure"
        and (e.get("metadata") or {}).get("fact_id") == stake["fact_id"]
        for e in game_events
    )
    return by_ballot or by_event, correct, len(answers)
