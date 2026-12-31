"""Structured mystery generation for The Lock-In v2.

The generated truth is authoritative. Guest knowledge is a controlled,
role-specific view of that truth. False beliefs always have an explicit
contradicting fact in the sealed truth record.
"""

from copy import deepcopy
import random

from lockin.roles import ROLES, MIN_GUESTS
from lockin.motive_catalogue import MOTIVES, ballot_options
from lockin.personal_objectives import ambition_options
from lockin.ability_catalogue import ABILITIES


GENERATOR_VERSION = 2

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
        raise ValueError(f"A game requires at least {MIN_GUESTS} guests.")

    if any(not isinstance(person, str) or not person.strip()
           for person in guest_ids):
        raise ValueError("Every guest must have a valid account ID.")

    if len(set(guest_ids)) != len(guest_ids):
        raise ValueError("Guest IDs must be unique.")

    if not isinstance(allocation, dict) or set(allocation) != set(guest_ids):
        raise ValueError("Allocation must contain every guest exactly once.")

    if any(role not in ROLES for role in allocation.values()):
        raise ValueError("The allocation contains an unknown role.")

    if list(allocation.values()).count("killer") != 1:
        raise ValueError("Exactly one guest must be the Killer.")


def _make_truth(guest_ids, killer_id, victim_name, foundation, rng):
    """Create the complete sealed truth before any guest knowledge."""
    non_killers = [person for person in guest_ids if person != killer_id]
    rng.shuffle(non_killers)

    corroborator_id = non_killers[0]
    misinformed_candidate_id = non_killers[1]

    return {
        "victim": victim_name,
        "killer_id": killer_id,
        "responsibility": killer_id,
        "motive": foundation["motive"],
        "incident": foundation["incident"],
        "established_facts": {
            "victim_last_confirmed_with": {
                "guest_id": corroborator_id,
                "fact": (
                    "The victim was last independently confirmed "
                    f"speaking with guest {corroborator_id}."
                ),
            },
            "misinformation_counterfact": {
                "guest_id": misinformed_candidate_id,
                "fact": (
                    f"Guest {misinformed_candidate_id} was elsewhere "
                    "during the alleged private meeting and did not "
                    "meet the victim at that time."
                ),
            },
            "murder_responsibility": {
                "guest_id": killer_id,
                "fact": "This guest was responsible for the murder.",
            },
            "motive": {
                "key": foundation["motive"],
                "fact": (
                    "The true motive is "
                    f"{foundation['motive'].replace('_', ' ')}."
                ),
            },
        },
    }


def _make_relationships(guest_ids, killer_id, truth, rng):
    others = list(guest_ids)
    rng.shuffle(others)
    relationships = []

    for index, person in enumerate(others):
        category = (
            "established_connection"
            if index % 2 == 0
            else "strained_connection"
        )

        relationships.append({
            "guest_id": person,
            "category": category,
            "description": (
                "This guest had an established connection to the victim."
                if category == "established_connection"
                else "This guest had a strained connection to the victim."
            ),
        })

    return relationships


def _fact(fact_id, content, truth_status="true", **extra):
    result = {
        "fact_id": fact_id,
        "content": content,
        "truth_status": truth_status,
    }
    result.update(extra)
    return result

def _make_role_profiles(guest_ids, allocation, knowledge, rng):
    """Give every guest a distinct personal objective and ability profile."""
    abilities_by_role = {
        ability["role_key"]: ability
        for ability in ABILITIES
    }

    holders_by_role = {}
    for guest_id in guest_ids:
        role = allocation[guest_id]
        holders_by_role.setdefault(role, []).append(guest_id)

    profiles = {}

    for role, holders in holders_by_role.items():
        options = ambition_options(role)
        rng.shuffle(options)

        if len(options) < len(holders):
            raise ValueError(
                f"Not enough distinct personal objectives for {role}."
            )

        ability = abilities_by_role.get(role)
        if ability is None:
            raise ValueError(
                f"No ability catalogue entry exists for {role}."
            )

        for index, guest_id in enumerate(holders):
            objective = options[index]

            supporting_facts = [
                fact["fact_id"]
                for fact in knowledge[guest_id]["facts"]
                if isinstance(fact, dict)
                and isinstance(fact.get("fact_id"), str)
            ]

            profiles[guest_id] = {
                "profile_id": f"{role}:{index + 1}",
                "role_key": role,
                "role_holder_index": index + 1,
                "role_holder_count": len(holders),
                "personal_objective": {
                    "ambition_id": objective["ambition_id"],
                    "variation_id": objective["variation_id"],
                    "ambition_name": objective["ambition_name"],
                    "title": objective["title"],
                    "wording": objective["wording"],
                    "criteria": deepcopy(objective["criteria"]),
                    "separation_rule": objective["separation_rule"],
                },
                "ability_opportunity": {
                    "ability_key": ability["key"],
                    "opportunity_id": (
                        f"{role}:{index + 1}:opportunity"
                    ),
                    "supporting_fact_ids": supporting_facts,
                    "use_limit": ability["limit"],
                },
            }

    return profiles


def _make_role_knowledge(
    guest_ids, allocation, truth, foundation, relationships, rng
):
    """Give each role information relevant to its identity and purpose."""
    knowledge = {}
    victim = truth["victim"]
    corroborator = truth["established_facts"][
        "victim_last_confirmed_with"
    ]["guest_id"]

    for guest_id in guest_ids:
        role = allocation[guest_id]

        relationship = next(
            item for item in relationships
            if item["guest_id"] == guest_id
        )

        if role == "killer":
            facts = [
                _fact(
                    "killer_responsibility",
                    f"You are responsible for the murder of {victim}.",
                ),
                _fact(
                    "killer_motive",
                    "You know the true motive: "
                    f"{truth['motive'].replace('_', ' ')}.",
                ),
                _fact(
                    "killer_incident",
                    foundation["incident"] + ".",
                ),
            ]

        elif role == "witness":
            facts = [
                _fact(
                    "witness_last_movement",
                    f"You saw the victim speaking with guest {corroborator}.",
                ),
                _fact(
                    "witness_incomplete_account",
                    "Your view of what happened afterwards was incomplete.",
                ),
            ]

        elif role == "investigator":
            facts = [
                _fact(
                    "investigator_timeline",
                    "You have access to a partial timeline of the victim's "
                    "final movements.",
                    evidence_ids=["evidence_timeline"],
                ),
                _fact(
                    "investigator_relationship",
                    "You have access to a separate record of a strained "
                    "relationship involving the victim.",
                    evidence_ids=["evidence_relationship"],
                ),
            ]

        elif role == "blackmailer":
            target = rng.choice([
                person for person in guest_ids if person != guest_id
            ])
            facts = [
                _fact(
                    "blackmailer_secret",
                    f"You know an established damaging secret held by guest {target}.",
                    target_id=target,
                ),
                _fact(
                    "blackmailer_leverage",
                    "The secret could create pressure, but does not guarantee "
                    "the target will comply.",
                ),
            ]

        elif role == "protector":
            target = rng.choice([
                person for person in guest_ids if person != guest_id
            ])
            facts = [
                _fact(
                    "protector_target",
                    f"You have a reason to protect guest {target} from a "
                    "prepared personal disclosure.",
                    target_id=target,
                ),
                _fact(
                    "protector_uncertainty",
                    "Your information does not establish whether this guest "
                    "is innocent or responsible.",
                ),
            ]

        elif role == "rumourmonger":
            facts = [
                _fact(
                    "rumourmonger_rumour",
                    "A story-grounded rumour claims that the victim was "
                    "preparing to confront someone at the gathering.",
                    "unverified",
                ),
                _fact(
                    "rumourmonger_detail",
                    "The underlying dispute concerned: "
                    f"{foundation['incident']}.",
                ),
            ]

        elif role == "frame_artist":
            facts = [
                _fact(
                    "frame_artist_opportunity",
                    "You have a prepared misleading artefact that can be "
                    "planted once. It is not a House original.",
                ),
                _fact(
                    "frame_artist_limit",
                    "Planting the artefact cannot change the sealed truth "
                    "or the provenance of genuine evidence.",
                ),
            ]

        elif role == "lookout":
            observed = rng.choice([
                person for person in guest_ids if person != guest_id
            ])
            facts = [
                _fact(
                    "lookout_observation",
                    f"You noticed guest {observed} leaving a conversation "
                    "shortly before the gathering changed.",
                    observed_guest_id=observed,
                ),
                _fact(
                    "lookout_limit",
                    "The observation does not establish what that guest "
                    "was thinking or doing elsewhere.",
                ),
            ]

        elif role == "confidant":
            facts = [
                _fact(
                    "confidant_confidence",
                    "The victim privately expressed concern about a "
                    "relationship that had become difficult.",
                ),
                _fact(
                    "confidant_detail",
                    f"The concern related to: {foundation['incident']}.",
                ),
            ]

        elif role == "insider":
            facts = [
                _fact(
                    "insider_social_circle",
                    "You know that the victim's dispute affected more than "
                    "one established relationship in the gathering.",
                ),
                _fact(
                    "insider_background",
                    relationship["description"],
                ),
            ]

        elif role == "kitty_thief":
            facts = [
                _fact(
                    "kitty_thief_item",
                    "You took a small personal item belonging to a guest. "
                    "The theft is unrelated to the murder.",
                ),
                _fact(
                    "kitty_thief_consequence",
                    "The item's custody and location can become a separate "
                    "source of suspicion.",
                ),
            ]

        elif role == "fraud_partner":
            facts = [
                _fact(
                    "fraud_partner_scheme",
                    "You shared a financial or personal scheme with the victim.",
                ),
                _fact(
                    "fraud_partner_detail",
                    "The scheme was connected to the wider dispute: "
                    f"{foundation['incident']}.",
                ),
            ]

        elif role == "double_dealer":
            facts = [
                _fact(
                    "double_dealer_promise_one",
                    "You made a specific promise to one guest.",
                ),
                _fact(
                    "double_dealer_promise_two",
                    "You made a conflicting promise to another guest.",
                ),
            ]

        elif role == "agitator":
            facts = [
                _fact(
                    "agitator_link",
                    "You know a private fact connecting two other guests.",
                ),
                _fact(
                    "agitator_pressure",
                    "You can use a prepared House pressure event, but "
                    "cannot force either guest to act.",
                ),
            ]

        elif role == "mediator":
            facts = [
                _fact(
                    "mediator_disagreement",
                    "You know of a genuine unresolved disagreement between "
                    "two guests.",
                ),
                _fact(
                    "mediator_terms",
                    "You may offer both parties a structured opportunity "
                    "to state their positions and consider a proposal.",
                ),
            ]

        else:
            raise ValueError(
                f"No knowledge template exists for role {role}."
            )

        facts.append(_fact(
            f"{role}_relationship_context",
            relationship["description"],
        ))

        knowledge[guest_id] = {
            "category": role,
            "facts": facts,
        }

    return knowledge


def _apply_misinformed_condition(
    guest_ids, allocation, knowledge, truth, rng
):
    """Attach a false belief and its exact sealed counterfact."""
    eligible = [
        person for person in guest_ids
        if allocation[person] != "killer"
    ]
    selected = rng.choice(eligible)

    counterfact = truth["established_facts"][
        "misinformation_counterfact"
    ]

    claim = _fact(
        "misinformed_false_claim",
        "You believe the victim had a private meeting with you shortly "
        "before the gathering.",
        "false_but_plausible",
        counterfact_id="misinformation_counterfact",
    )

    knowledge[selected]["facts"].append(claim)

    truth["misinformation"] = {
        "guest_id": selected,
        "false_claim_id": "misinformed_false_claim",
        "counterfact_id": "misinformation_counterfact",
        "counterfact": deepcopy(counterfact),
    }

    return selected


def _make_evidence(victim_name, foundation, truth):
    """Create evidence records without exposing sealed solution facts."""
    corroborator = truth["established_facts"][
        "victim_last_confirmed_with"
    ]["guest_id"]

    return [
        {
            "id": "evidence_timeline",
            "title": "The Final Movements",
            "content": (
                f"The victim, {victim_name}, was last independently "
                f"confirmed speaking with guest {corroborator}."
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
                "within the gathering."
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
            "title": "Sealed Motive Record",
            "content": (
                "The true motive is held in the sealed solution. "
                "It is not available through ordinary discovery."
            ),
            "source": "Sealed solution record",
            "truth_status": "solution_fact",
            "discovery_routes": ["final_solution"],
        },
        {
            "id": "evidence_responsibility",
            "title": "Sealed Responsibility Record",
            "content": (
                "The identity of the responsible guest is held in the "
                "sealed solution. It is not available through ordinary discovery."
            ),
            "source": "Sealed solution record",
            "truth_status": "solution_fact",
            "discovery_routes": ["final_solution"],
        },
    ]


def generate_mystery(guest_ids, allocation, rng, foundation_key=None):
    """Generate a complete structured mystery without publishing it."""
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

    truth = _make_truth(
        guest_ids,
        killer_id,
        victim_name,
        foundation,
        rng,
    )

    alternatives = list(foundation["alternatives"])
    rng.shuffle(alternatives)

    offered_motives = [foundation["motive"]] + alternatives[:3]
    options = ballot_options(offered_motives)

    relationships = _make_relationships(
        guest_ids,
        killer_id,
        truth,
        rng,
    )

    knowledge = _make_role_knowledge(
        guest_ids,
        allocation,
        truth,
        foundation,
        relationships,
        rng,
    )

    role_profiles = _make_role_profiles(
        guest_ids,
        allocation,
        knowledge,
        rng,
    )

    misinformed_id = _apply_misinformed_condition(
        guest_ids,
        allocation,
        knowledge,
        truth,
        rng,
    )

    evidence = _make_evidence(
        victim_name,
        foundation,
        truth,
    )

    mystery = {
        "generator_version": GENERATOR_VERSION,
        "foundation": {
            "key": foundation_key,
            "name": foundation["title"],
            "mystery_key": foundation["key"],
            "title": foundation["title"],
            "setting": foundation["setting"],
            "incident": foundation["incident"],
        },
        "truth": truth,
        "relationships": relationships,
        "role_knowledge": knowledge,
        "role_profiles": role_profiles,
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
            "Generated mystery failed validation: " + "; ".join(errors)
        )

    return mystery


def validate_mystery(mystery):
    """Validate the complete mystery without crashing on malformed data."""
    errors = []

    if not isinstance(mystery, dict):
        return ["Mystery must be a dictionary."]

    required = {
        "generator_version",
        "foundation",
        "truth",
        "relationships",
        "role_knowledge",
        "role_profiles",
        "hidden_conditions",
        "motive_options",
        "evidence",
        "guest_roles",
    }

    missing = required - set(mystery)

    if missing:
        return ["Missing fields: " + ", ".join(sorted(missing))]

    roles = mystery["guest_roles"]
    truth = mystery["truth"]
    foundation = mystery["foundation"]
    knowledge = mystery["role_knowledge"]
    condition = mystery["hidden_conditions"]

    if not isinstance(roles, dict):
        return ["Guest roles must be a dictionary."]

    if not isinstance(truth, dict):
        return ["Sealed truth must be a dictionary."]

    if not isinstance(foundation, dict):
        errors.append("Foundation must be a dictionary.")
        foundation = {}

    if not isinstance(knowledge, dict):
        errors.append("Role knowledge must be a dictionary.")
        knowledge = {}

    if not isinstance(condition, dict):
        errors.append("Hidden conditions must be a dictionary.")
        condition = {}

    if len(roles) < MIN_GUESTS:
        errors.append("The mystery has fewer than five guests.")

    relationships = mystery["relationships"]

    if not isinstance(relationships, list):
        errors.append("Relationships must be a list.")
    else:
        relationship_ids = []

        for relationship in relationships:
            if not isinstance(relationship, dict):
                errors.append("A relationship record is invalid.")
                continue

            guest_id = relationship.get("guest_id")

            if not isinstance(guest_id, str) or guest_id not in roles:
                errors.append(
                    "A relationship references an unknown guest."
                )
            else:
                relationship_ids.append(guest_id)

            if relationship.get("category") not in {
                "established_connection",
                "strained_connection",
            }:
                errors.append("A relationship has an invalid category.")

            description = relationship.get("description")

            if not isinstance(description, str) or not description.strip():
                errors.append(
                    "A relationship has an invalid description."
                )

        if len(relationship_ids) != len(set(relationship_ids)):
            errors.append("Relationship guest IDs must be unique.")

        if set(relationship_ids) != set(roles):
            errors.append(
                "Relationships must cover every guest exactly once."
            )

    if any(
        not isinstance(guest_id, str) or not guest_id.strip()
        for guest_id in roles
    ):
        errors.append("Guest IDs must be non-empty strings.")

    if any(
        not isinstance(role, str) or role not in ROLES
        for role in roles.values()
    ):
        errors.append("The mystery contains an unknown role.")

    if list(roles.values()).count("killer") != 1:
        errors.append("The mystery must have exactly one Killer.")

    killer_id = truth.get("killer_id")

    if not isinstance(killer_id, str) or roles.get(killer_id) != "killer":
        errors.append("Truth does not identify the allocated Killer.")

    if truth.get("responsibility") != killer_id:
        errors.append("Responsibility conflicts with the Killer.")

    victim = truth.get("victim")

    if not isinstance(victim, str) or not victim.strip():
        errors.append("The victim is missing.")

    motive = truth.get("motive")

    if not isinstance(motive, str) or motive not in MOTIVES:
        errors.append("The true motive is not in the motive catalogue.")

    if foundation.get("name") != foundation.get("title"):
        errors.append("Foundation name does not match selected template.")

    if not isinstance(foundation.get("key"), str):
        errors.append("Foundation key is invalid.")

    if not isinstance(foundation.get("mystery_key"), str):
        errors.append("Mystery template key is invalid.")

    if set(knowledge) != set(roles):
        errors.append("Role knowledge does not cover every guest.")

    for guest_id, record in knowledge.items():
        if not isinstance(record, dict):
            errors.append(
                f"Invalid knowledge record for guest {guest_id}."
            )
            continue

        expected_role = roles.get(guest_id)

        if record.get("category") != expected_role:
            errors.append(
                "Knowledge category does not match the allocated role "
                f"for guest {guest_id}."
            )

        facts = record.get("facts")

        if not isinstance(facts, list):
            errors.append(
                f"Knowledge facts must be a list for guest {guest_id}."
            )
            continue

        if not facts:
            errors.append(
                f"Guest {guest_id} has no assigned knowledge."
            )
            continue

        fact_ids = []

        for fact in facts:
            if not isinstance(fact, dict):
                errors.append(
                    f"Guest {guest_id} has an invalid knowledge fact."
                )
                continue

            fact_id = fact.get("fact_id")
            content = fact.get("content")
            truth_status = fact.get("truth_status")

            if not isinstance(fact_id, str) or not fact_id.strip():
                errors.append(
                    f"Guest {guest_id} has a fact with an invalid ID."
                )
            else:
                fact_ids.append(fact_id)

            if not isinstance(content, str) or not content.strip():
                errors.append(
                    f"Guest {guest_id} has a fact with invalid content."
                )

            if not isinstance(truth_status, str) or truth_status not in {
                "true",
                "false_but_plausible",
                "unverified",
            }:
                errors.append(
                    f"Guest {guest_id} has an invalid fact truth status."
                )

        if len(fact_ids) != len(set(fact_ids)):
            errors.append(
                f"Guest {guest_id} has duplicate knowledge fact IDs."
            )

    profiles = mystery["role_profiles"]

    if not isinstance(profiles, dict):
        errors.append("Role profiles must be a dictionary.")
        profiles = {}

    if set(profiles) != set(roles):
        errors.append("Role profiles must cover every guest exactly once.")

    abilities_by_role = {
        ability["role_key"]: ability
        for ability in ABILITIES
    }

    profile_ids = []
    opportunity_ids = []
    holder_indexes = {}
    objectives_by_role = {}
    expected_holder_counts = {
        role: list(roles.values()).count(role)
        for role in set(roles.values())
    }

    for guest_id, profile in profiles.items():
        if not isinstance(profile, dict):
            errors.append(f"Invalid role profile for guest {guest_id}.")
            continue

        role = roles.get(guest_id)

        if profile.get("role_key") != role:
            errors.append(
                f"Role profile does not match guest {guest_id}'s role."
            )

        profile_id = profile.get("profile_id")
        if not isinstance(profile_id, str) or not profile_id.strip():
            errors.append(f"Guest {guest_id} has an invalid profile ID.")
        else:
            profile_ids.append(profile_id)

        holder_index = profile.get("role_holder_index")
        holder_count = profile.get("role_holder_count")

        if (
            not isinstance(holder_index, int)
            or isinstance(holder_index, bool)
            or holder_index < 1
        ):
            errors.append(f"Guest {guest_id} has an invalid role-holder index.")
        else:
            holder_indexes.setdefault(role, []).append(holder_index)

        if holder_count != expected_holder_counts.get(role):
            errors.append(
                f"Guest {guest_id} has an incorrect role-holder count."
            )

        objective = profile.get("personal_objective")
        if not isinstance(objective, dict):
            errors.append(f"Guest {guest_id} has an invalid personal objective.")
        else:
            ambition_id = objective.get("ambition_id")
            variation_id = objective.get("variation_id")

            try:
                allowed = {
                    (item["ambition_id"], item["variation_id"])
                    for item in ambition_options(role)
                }
            except (KeyError, TypeError, ValueError):
                allowed = set()

            objective_key = (ambition_id, variation_id)

            if objective_key not in allowed:
                errors.append(
                    f"Guest {guest_id} has an invalid objective for role {role}."
                )
            else:
                objectives_by_role.setdefault(role, []).append(objective_key)

        opportunity = profile.get("ability_opportunity")
        if not isinstance(opportunity, dict):
            errors.append(f"Guest {guest_id} has an invalid ability opportunity.")
            continue

        ability = abilities_by_role.get(role)

        if ability is None or opportunity.get("ability_key") != ability["key"]:
            errors.append(
                f"Guest {guest_id} has an ability that does not match their role."
            )
        elif opportunity.get("use_limit") != ability["limit"]:
            errors.append(
                f"Guest {guest_id} has an incorrect ability use limit."
            )

        opportunity_id = opportunity.get("opportunity_id")
        if (
            not isinstance(opportunity_id, str)
            or not opportunity_id.strip()
        ):
            errors.append(
                f"Guest {guest_id} has an invalid opportunity ID."
            )
        else:
            opportunity_ids.append(opportunity_id)

        supporting_ids = opportunity.get("supporting_fact_ids")
        guest_record = knowledge.get(guest_id)

        if not isinstance(supporting_ids, list) or not all(
            isinstance(item, str) and item.strip()
            for item in supporting_ids
        ):
            errors.append(
                f"Guest {guest_id} has invalid supporting fact IDs."
            )
        elif isinstance(guest_record, dict):
            guest_facts = guest_record.get("facts", [])
            known_ids = {
                fact.get("fact_id")
                for fact in guest_facts
                if isinstance(fact, dict)
                and isinstance(fact.get("fact_id"), str)
            } if isinstance(guest_facts, list) else set()

            if not set(supporting_ids).issubset(known_ids):
                errors.append(
                    f"Guest {guest_id} references an unknown supporting fact."
                )

    if len(profile_ids) != len(set(profile_ids)):
        errors.append("Role profile IDs must be unique.")

    if len(opportunity_ids) != len(set(opportunity_ids)):
        errors.append("Ability opportunity IDs must be unique.")

    for role, indexes in holder_indexes.items():
        if (
            len(indexes) != expected_holder_counts.get(role, 0)
            or set(indexes) != set(
                range(1, expected_holder_counts.get(role, 0) + 1)
            )
        ):
            errors.append(
                f"Role-holder indexes are invalid for role {role}."
            )

    for role, objectives in objectives_by_role.items():
        if len(objectives) != len(set(objectives)):
            errors.append(
                f"Guests sharing role {role} have duplicate objectives."
            )

    misinformed_id = condition.get("misinformed_guest_id")

    if (
        condition.get("condition") != "misinformed"
        or not isinstance(misinformed_id, str)
        or misinformed_id not in roles
        or roles.get(misinformed_id) == "killer"
    ):
        errors.append("The Misinformed condition is invalid.")
    else:
        guest_record = knowledge.get(misinformed_id)

        if not isinstance(guest_record, dict):
            guest_facts = []
        else:
            guest_facts = guest_record.get("facts", [])

        if not isinstance(guest_facts, list):
            guest_facts = []

        false_facts = [
            fact for fact in guest_facts
            if isinstance(fact, dict)
            and fact.get("truth_status") == "false_but_plausible"
        ]

        misinformation = truth.get("misinformation")

        if not isinstance(misinformation, dict):
            errors.append("Sealed misinformation record is invalid.")
        else:
            if misinformation.get("guest_id") != misinformed_id:
                errors.append(
                    "Sealed misinformation record identifies the wrong guest."
                )

            if len(false_facts) != 1:
                errors.append(
                    "Misinformed guest must have exactly one false claim."
                )
            else:
                false_fact = false_facts[0]

                if (
                    false_fact.get("fact_id")
                    != misinformation.get("false_claim_id")
                ):
                    errors.append(
                        "False claim ID conflicts with sealed misinformation."
                    )

                counterfact_id = false_fact.get("counterfact_id")

                if counterfact_id != misinformation.get("counterfact_id"):
                    errors.append(
                        "False claim references the wrong counterfact."
                    )

                established = truth.get("established_facts")

                if not isinstance(established, dict):
                    errors.append("Established truth facts are invalid.")
                else:
                    if (
                        not isinstance(counterfact_id, str)
                        or not counterfact_id
                    ):
                        errors.append(
                            "False belief has an invalid counterfact ID."
                        )
                    else:
                        counterfact = established.get(counterfact_id)

                        if not isinstance(counterfact, dict):
                            errors.append(
                                "False belief has no matching established "
                                "counterfact."
                            )
                        elif misinformation.get("counterfact") != counterfact:
                            errors.append(
                                "Sealed misinformation counterfact does not "
                                "match established truth."
                            )

    established = truth.get("established_facts")

    if not isinstance(established, dict):
        errors.append(
            "Established truth facts must be a dictionary."
        )
        established = {}

    motive_fact = established.get("motive")

    if (
        not isinstance(motive_fact, dict)
        or motive_fact.get("key") != truth.get("motive")
    ):
        errors.append(
            "Established motive conflicts with sealed truth."
        )

    responsibility_fact = established.get("murder_responsibility")

    if (
        not isinstance(responsibility_fact, dict)
        or responsibility_fact.get("guest_id") != killer_id
    ):
        errors.append(
            "Established responsibility conflicts with sealed truth."
        )

    options = mystery["motive_options"]

    if not isinstance(options, list):
        errors.append("The motive ballot options are invalid.")
    else:
        try:
            option_keys = [
                item["key"]
                for item in options
                if isinstance(item, dict)
            ]

            if len(option_keys) != len(options):
                raise ValueError("Invalid motive option record.")

            ballot_options(option_keys)

            if truth.get("motive") not in option_keys:
                errors.append(
                    "The true motive is missing from the ballot."
                )

        except (KeyError, TypeError, ValueError):
            errors.append(
                "The motive ballot options are invalid."
            )

    evidence = mystery["evidence"]

    if not isinstance(evidence, list) or not evidence:
        errors.append("The mystery has no evidence.")
    else:
        evidence_ids = []

        for item in evidence:
            if not isinstance(item, dict):
                errors.append("An evidence item is invalid.")
                continue

            evidence_id = item.get("id")

            if (
                not isinstance(evidence_id, str)
                or not evidence_id.strip()
            ):
                errors.append("An evidence item has an invalid ID.")
            else:
                evidence_ids.append(evidence_id)

            if not all(
                isinstance(item.get(field), str)
                and item[field].strip()
                for field in ("id", "title", "content", "source")
            ):
                errors.append(
                    "An evidence item is missing required fields."
                )

            routes = item.get("discovery_routes")

            if (
                not isinstance(routes, list)
                or not routes
                or any(
                    not isinstance(route, str) or not route.strip()
                    for route in routes
                )
            ):
                errors.append(
                    f"Evidence {evidence_id} has invalid discovery routes."
                )

            elif item.get("truth_status") == "solution_fact":
                if routes != ["final_solution"]:
                    errors.append(
                        f"Sealed evidence {evidence_id} has an ordinary "
                        "discovery route."
                    )

        if len(evidence_ids) != len(set(evidence_ids)):
            errors.append("Evidence IDs must be unique.")

    return errors
