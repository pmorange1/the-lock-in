
"""Generate a structured, immutable mystery for The Lock-In v2.

This module creates the underlying story truth, guest knowledge,
misinformation, motive ballot and discoverable evidence.

It does not publish a game or write to persistent storage. The game
builder will call it after enrolments and role allocation are complete.
"""

from copy import deepcopy
import random

from lockin.roles import ROLES, MIN_GUESTS
from lockin.motive_catalogue import MOTIVES, ballot_options


GENERATOR_VERSION = 1

VICTIM_NAMES = (
    "Alexandra Vale",
    "Edward Whitmore",
    "Margot Ellis",
    "Julian Ashford",
    "Clara Bennett",
    "Sebastian Moore",
    "Isobel Grant",
    "Thomas Wren",
    "Eleanor Shaw",
    "Richard Hale",
)

FOUNDATION_TEMPLATES = {
    "country_estate": (
        {
            "key": "inheritance_dispute",
            "title": "The Inheritance Dispute",
            "setting": "A historic country estate",
            "incident": "A private dispute over the future of the estate",
            "motive": "inheritance",
            "alternatives": ("revenge", "exposure", "financial_gain"),
        },
        {
            "key": "family_secret",
            "title": "The Family Secret",
            "setting": "A country house with a complicated family history",
            "incident": "A long-hidden family matter was about to become public",
            "motive": "exposure",
            "alternatives": ("inheritance", "blackmail", "revenge"),
        },
        {
            "key": "old_loyalty",
            "title": "The Broken Loyalty",
            "setting": "A privately owned country estate",
            "incident": "An old promise between members of the household was broken",
            "motive": "betrayal",
            "alternatives": ("revenge", "humiliation", "inheritance"),
        },
    ),
    "private_celebration": (
        {
            "key": "celebration_betrayal",
            "title": "The Celebration Betrayal",
            "setting": "A private celebration attended by friends",
            "incident": "A personal betrayal threatened to disrupt the gathering",
            "motive": "betrayal",
            "alternatives": ("jealousy", "exposure", "revenge"),
        },
        {
            "key": "jealousy_and_status",
            "title": "The Jealousy Affair",
            "setting": "An exclusive private celebration",
            "incident": "A relationship and a question of status became public concerns",
            "motive": "jealousy",
            "alternatives": ("humiliation", "betrayal", "exposure"),
        },
        {
            "key": "the_announcement",
            "title": "The Unwelcome Announcement",
            "setting": "A celebration where an announcement was expected",
            "incident": "The victim intended to reveal information affecting several guests",
            "motive": "stop_plan",
            "alternatives": ("exposure", "humiliation", "blackmail"),
        },
    ),
    "corporate_retreat": (
        {
            "key": "stolen_credit",
            "title": "The Stolen Credit",
            "setting": "A private corporate retreat",
            "incident": "A professional achievement had been wrongly claimed",
            "motive": "ambition",
            "alternatives": ("exposure", "revenge", "financial_gain"),
        },
        {
            "key": "the_cover_up",
            "title": "The Cover-Up",
            "setting": "A company retreat away from the office",
            "incident": "The victim was preparing to expose professional misconduct",
            "motive": "exposure",
            "alternatives": ("blackmail", "ambition", "revenge"),
        },
        {
            "key": "the_business_deal",
            "title": "The Business Deal",
            "setting": "An exclusive business gathering",
            "incident": "A financial arrangement had placed several relationships under strain",
            "motive": "financial_gain",
            "alternatives": ("ambition", "betrayal", "blackmail"),
        },
    ),
    "winter_retreat": (
        {
            "key": "broken_promise",
            "title": "The Broken Promise",
            "setting": "An isolated winter retreat",
            "incident": "A long-standing promise had been broken",
            "motive": "revenge",
            "alternatives": ("betrayal", "exposure", "protect_another"),
        },
        {
            "key": "the_hidden_debt",
            "title": "The Hidden Debt",
            "setting": "A winter retreat shared by old acquaintances",
            "incident": "A private financial obligation threatened to come to light",
            "motive": "financial_gain",
            "alternatives": ("blackmail", "exposure", "revenge"),
        },
        {
            "key": "protective_silence",
            "title": "Protective Silence",
            "setting": "A secluded winter gathering",
            "incident": "The victim intended to reveal something that would affect another person",
            "motive": "protect_another",
            "alternatives": ("exposure", "revenge", "stop_plan"),
        },
    ),
    "exclusive_weekend": (
        {
            "key": "the_blackmail",
            "title": "The Blackmail Arrangement",
            "setting": "An exclusive weekend for invited guests",
            "incident": "A damaging secret was being used as leverage",
            "motive": "blackmail",
            "alternatives": ("exposure", "financial_gain", "revenge"),
        },
        {
            "key": "the_hidden_identity",
            "title": "The Hidden Identity",
            "setting": "A private weekend attended by influential guests",
            "incident": "The victim was preparing to expose a concealed identity",
            "motive": "exposure",
            "alternatives": ("blackmail", "humiliation", "revenge"),
        },
        {
            "key": "the_power_struggle",
            "title": "The Power Struggle",
            "setting": "An exclusive gathering built around influence and status",
            "incident": "The victim threatened another guest's position and influence",
            "motive": "ambition",
            "alternatives": ("financial_gain", "betrayal", "humiliation"),
        },
    ),
}


def _require_rng(rng):
    if not isinstance(rng, random.Random):
        raise ValueError("A random.Random instance is required.")


def _validate_guests(guest_ids, allocation):
    if not isinstance(guest_ids, (list, tuple)):
        raise ValueError("Guest IDs must be supplied as a list.")

    if len(guest_ids) < MIN_GUESTS:
        raise ValueError(
            f"A game requires at least {MIN_GUESTS} guests."
        )

    if any(
        not isinstance(person, str) or not person.strip()
        for person in guest_ids
    ):
        raise ValueError("Every guest must have a valid account ID.")

    if len(set(guest_ids)) != len(guest_ids):
        raise ValueError("Guest IDs must be unique.")

    if not isinstance(allocation, dict):
        raise ValueError("A valid role allocation is required.")

    if set(allocation) != set(guest_ids):
        raise ValueError(
            "Role allocation must contain every guest exactly once."
        )

    roles = list(allocation.values())

    if any(role not in ROLES for role in roles):
        raise ValueError("The allocation contains an unknown role.")

    if roles.count("killer") != 1:
        raise ValueError("Exactly one guest must be the Killer.")


def _make_relationships(guest_ids, killer_id, rng):
    others = [person for person in guest_ids if person != killer_id]
    rng.shuffle(others)

    relationships = []

    for index, person in enumerate(others):
        relationships.append({
            "guest_id": person,
            "category": (
                "established_connection"
                if index % 2 == 0
                else "strained_connection"
            ),
            "description": (
                "This guest had an established connection to the victim."
                if index % 2 == 0
                else "This guest had a strained connection to the victim."
            ),
        })

    return relationships


def _make_evidence(killer_id, victim_name, motive, foundation):
    """Create fixed evidence originals with independent discovery routes."""

    return [
        {
            "id": "evidence_timeline",
            "title": "The Final Movements",
            "content": (
                f"The established timeline records the victim, {victim_name}, "
                "at the gathering before the murder."
            ),
            "source": "Prepared event record",
            "truth_status": "established_fact",
            "discovery_routes": [
                "role_knowledge",
                "house_release",
                "independent_guest_discovery",
            ],
        },
        {
            "id": "evidence_relationship",
            "title": "A Complicated Relationship",
            "content": (
                "The victim had a significant unresolved relationship "
                "with at least one person in the gathering."
            ),
            "source": "Prepared relationship record",
            "truth_status": "established_fact",
            "discovery_routes": [
                "role_knowledge",
                "private_disclosure",
                "house_release",
            ],
        },
        {
            "id": "evidence_incident",
            "title": "The Dispute",
            "content": foundation["incident"] + ".",
            "source": "Prepared background record",
            "truth_status": "established_fact",
            "discovery_routes": [
                "role_knowledge",
                "independent_guest_discovery",
                "house_release",
            ],
        },
        {
            "id": "evidence_motive",
            "title": "The Underlying Motive",
            "content": (
                "The established motive category is "
                f"{motive.replace('_', ' ')}."
            ),
            "source": "Sealed solution record",
            "truth_status": "solution_fact",
            "discovery_routes": [
                "independent_evidence",
                "final_solution",
            ],
        },
        {
            "id": "evidence_responsibility",
            "title": "Responsibility",
            "content": (
                "The sealed solution identifies one guest as responsible "
                "for the murder."
            ),
            "source": "Sealed solution record",
            "truth_status": "solution_fact",
            "discovery_routes": [
                "independent_evidence",
                "final_solution",
            ],
        },
    ]


def _make_role_knowledge(guest_ids, allocation, killer_id, victim_name,
                         foundation, relationships, rng):
    knowledge = {}

    for guest_id in guest_ids:
        role = allocation[guest_id]

        if role == "killer":
            knowledge[guest_id] = {
                "category": "murder_truth",
                "facts": [
                    {
                        "fact_id": "killer_responsibility",
                        "content": (
                            "You are responsible for the murder of "
                            f"{victim_name}."
                        ),
                        "truth_status": "true",
                    },
                    {
                        "fact_id": "killer_motive",
                        "content": (
                            "You know the real reason behind the murder."
                        ),
                        "truth_status": "true",
                    },
                ],
            }
            continue

        relationship = next(
            item for item in relationships
            if item["guest_id"] == guest_id
        )

        knowledge[guest_id] = {
            "category": role,
            "facts": [
                {
                    "fact_id": f"{role}_background",
                    "content": relationship["description"],
                    "truth_status": "true",
                },
                {
                    "fact_id": f"{role}_incident",
                    "content": foundation["incident"] + ".",
                    "truth_status": "true",
                },
            ],
        }

    return knowledge


def _apply_misinformed_condition(guest_ids, allocation, knowledge, rng):
    """Give one non-Killer a plausible but explicitly false private fact."""

    eligible = [
        person for person in guest_ids
        if allocation[person] != "killer"
    ]

    if not eligible:
        raise ValueError("Misinformation requires a non-Killer guest.")

    selected = rng.choice(eligible)
    facts = knowledge[selected]["facts"]

    facts.append({
        "fact_id": "misinformed_false_claim",
        "content": (
            "You believe the victim was seen having a private meeting "
            "with a guest shortly before the gathering."
        ),
        "truth_status": "false_but_plausible",
    })

    return selected


def generate_mystery(
    guest_ids,
    allocation,
    rng,
    foundation_key=None,
):
    """Generate one complete, structured mystery.

    Returns a dictionary containing:
      - fixed truth
      - scenario foundation
      - guest relationships
      - role-specific knowledge
      - one hidden Misinformed condition
      - motive ballot options
      - evidence originals and discovery routes

    The returned data is not a player-facing packet. The caller must
    control which fields are visible to each account.
    """

    _require_rng(rng)
    _validate_guests(guest_ids, allocation)

    if foundation_key is None:
        foundation_key = rng.choice(list(FOUNDATION_TEMPLATES))

    if foundation_key not in FOUNDATION_TEMPLATES:
        raise ValueError("Unknown scenario foundation.")

    foundation = rng.choice(FOUNDATION_TEMPLATES[foundation_key])
    killer_id = next(
        person for person, role in allocation.items()
        if role == "killer"
    )

    victim_name = rng.choice(VICTIM_NAMES)
    motive = foundation["motive"]

    offered_motives = [motive]
    alternatives = list(foundation["alternatives"])
    rng.shuffle(alternatives)
    offered_motives.extend(alternatives[:3])

    options = ballot_options(offered_motives)

    relationships = _make_relationships(
        guest_ids,
        killer_id,
        rng,
    )

    knowledge = _make_role_knowledge(
        guest_ids,
        allocation,
        killer_id,
        victim_name,
        foundation,
        relationships,
        rng,
    )

    misinformed_id = _apply_misinformed_condition(
        guest_ids,
        allocation,
        knowledge,
        rng,
    )

    evidence = _make_evidence(
        killer_id,
        victim_name,
        motive,
        foundation,
    )

    mystery = {
        "generator_version": GENERATOR_VERSION,
        "foundation": {
            "key": foundation_key,
            "name": FOUNDATION_TEMPLATES[foundation_key][0]["title"],
            "mystery_key": foundation["key"],
            "title": foundation["title"],
            "setting": foundation["setting"],
            "incident": foundation["incident"],
        },
        "truth": {
            "victim": victim_name,
            "killer_id": killer_id,
            "motive": motive,
            "responsibility": killer_id,
        },
        "relationships": relationships,
        "role_knowledge": knowledge,
        "hidden_conditions": {
            "misinformed_guest_id": misinformed_id,
            "condition": "misinformed",
        },
        "motive_options": options,
        "evidence": evidence,
        "guest_roles": deepcopy(allocation),
    }

    errors = validate_mystery(mystery)

    if errors:
        raise ValueError(
            "Generated mystery failed validation: "
            + "; ".join(errors)
        )

    return mystery


def validate_mystery(mystery):
    """Validate the generated structure before it can be used."""

    errors = []

    if not isinstance(mystery, dict):
        return ["Mystery must be a dictionary."]

    required = {
        "generator_version",
        "foundation",
        "truth",
        "relationships",
        "role_knowledge",
        "hidden_conditions",
        "motive_options",
        "evidence",
        "guest_roles",
    }

    missing = required - set(mystery)

    if missing:
        return ["Missing fields: " + ", ".join(sorted(missing))]

    truth = mystery["truth"]
    roles = mystery["guest_roles"]

    if not isinstance(roles, dict):
        return ["Guest roles must be a dictionary."]

    if len(roles) < MIN_GUESTS:
        errors.append("The mystery has fewer than five guests.")

    if list(roles.values()).count("killer") != 1:
        errors.append("The mystery must have exactly one Killer.")

    killer_id = truth.get("killer_id")

    if roles.get(killer_id) != "killer":
        errors.append("The truth does not identify the allocated Killer.")

    if truth.get("responsibility") != killer_id:
        errors.append("The responsibility record conflicts with the Killer.")

    if not truth.get("victim"):
        errors.append("The victim is missing.")

    if truth.get("motive") not in MOTIVES:
        errors.append("The true motive is not in the motive catalogue.")

    knowledge = mystery["role_knowledge"]

    if set(knowledge) != set(roles):
        errors.append("Role knowledge does not cover every guest.")

    for guest_id, record in knowledge.items():
        if not isinstance(record, dict) or not isinstance(
            record.get("facts"), list
        ):
            errors.append(
                f"Invalid knowledge record for guest {guest_id}."
            )
            continue

        if not record["facts"]:
            errors.append(
                f"Guest {guest_id} has no assigned knowledge."
            )

        for fact in record["facts"]:
            if (
                not isinstance(fact, dict)
                or not fact.get("fact_id")
                or not fact.get("content")
                or fact.get("truth_status") not in {
                    "true",
                    "false_but_plausible",
                }
            ):
                errors.append(
                    f"Guest {guest_id} has an invalid knowledge fact."
                )

    condition = mystery["hidden_conditions"]

    misinformed_id = condition.get("misinformed_guest_id")

    if (
        condition.get("condition") != "misinformed"
        or misinformed_id not in roles
        or roles.get(misinformed_id) == "killer"
    ):
        errors.append("The Misinformed condition is invalid.")

    if misinformed_id in knowledge:
        false_facts = [
            fact for fact in knowledge[misinformed_id]["facts"]
            if fact.get("truth_status") == "false_but_plausible"
        ]
        if not false_facts:
            errors.append(
                "The Misinformed guest has no false private information."
            )

    options = mystery["motive_options"]

    try:
        option_keys = [item["key"] for item in options]
        ballot_options(option_keys)
        if truth.get("motive") not in option_keys:
            errors.append("The true motive is missing from the ballot.")
    except (KeyError, TypeError, ValueError):
        errors.append("The motive ballot options are invalid.")

    evidence = mystery["evidence"]

    if not isinstance(evidence, list) or not evidence:
        errors.append("The mystery has no evidence.")
    else:
        evidence_ids = []

        for item in evidence:
            if not isinstance(item, dict):
                errors.append("An evidence item is invalid.")
                continue

            evidence_ids.append(item.get("id"))

            if not all(item.get(field) for field in (
                "id", "title", "content", "source"
            )):
                errors.append("An evidence item is missing required fields.")

            if not item.get("discovery_routes"):
                errors.append(
                    f"Evidence {item.get('id')} has no discovery route."
                )

        if len(evidence_ids) != len(set(evidence_ids)):
            errors.append("Evidence IDs must be unique.")

    return errors
