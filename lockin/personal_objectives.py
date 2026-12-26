
"""Canonical personal ambition catalogue for The Lock-In.

Seven ambitions, three variations each, two distinct, independently
achievable and verifiable milestones per variation.

Each milestone is worth one point. Completing an action does not
guarantee that its intended social outcome occurs.
"""

from copy import deepcopy


def _variation(title, wording, first, second):
    return {
        "title": title,
        "wording": wording,
        "criteria": {
            "milestone_1": first,
            "milestone_2": second,
        },
    }


AMBITIONS = {
    "protect": {
        "name": "Protect",
        "variations": {
            "protect_1": _variation(
                "Keep damaging material out of the wrong hands",
                "Someone at the house knows something that could damage "
                "your future. You must keep it out of the wrong hands.",
                "Use a recorded protection action to restrict access to "
                "the specifically designated material through one "
                "defined access route.",
                "Use a separate recorded protection action to restrict "
                "access through a different, independently defined route.",
            ),
            "protect_2": _variation(
                "Protect a vulnerable confidence",
                "A confidence has been entrusted to you. You cannot allow "
                "it to become common knowledge.",
                "Use a recorded protection action to restrict access to "
                "the designated confidence through one defined route.",
                "Use a separate recorded protection action to restrict "
                "access through a different defined route.",
            ),
            "protect_3": _variation(
                "Keep a damaging discovery contained",
                "A discovery could cause serious trouble if it spreads. "
                "You intend to control where it goes.",
                "Use a recorded protection action to restrict access to "
                "the designated discovery through one defined route.",
                "Use a separate recorded protection action to restrict "
                "access through a different defined route.",
            ),
        },
    },
    "expose": {
        "name": "Expose",
        "variations": {
            "expose_1": _variation(
                "Bring two hidden facts into the open",
                "You believe someone at the house is hiding something "
                "important. You want the truth brought into the open.",
                "Submit one established scenario fact through a "
                "recorded disclosure to an authorised audience.",
                "Submit a different established scenario fact through "
                "a separate recorded disclosure.",
            ),
            "expose_2": _variation(
                "Challenge a false account",
                "Something about the story being told does not add up. "
                "You want the contradiction recognised.",
                "Submit one pre-established contradiction in a "
                "recorded challenge identifying its supporting records.",
                "Submit a different pre-established contradiction in "
                "a separate recorded challenge.",
            ),
            "expose_3": _variation(
                "Reveal what someone has concealed",
                "You suspect that important information is being kept "
                "from the house.",
                "Make a recorded disclosure of one established fact "
                "that has not yet reached its designated audience.",
                "Make a separate recorded disclosure of a different "
                "established fact.",
            ),
        },
    },
    "obtain": {
        "name": "Obtain",
        "variations": {
            "obtain_1": _variation(
                "Acquire something valuable",
                "There is something at the house you desperately want "
                "to possess, recover or control.",
                "Make a recorded request or claim for the specifically "
                "designated item, information or concession.",
                "Complete a separate recorded action that secures "
                "custody or control of a designated available item "
                "or information source.",
            ),
            "obtain_2": _variation(
                "Recover something lost",
                "Something important has slipped beyond your reach. "
                "You want it back.",
                "Make a recorded recovery claim identifying the "
                "designated item or information.",
                "Complete a separate recorded action that restores "
                "your access to, custody of or control over the "
                "designated item or information.",
            ),
            "obtain_3": _variation(
                "Secure an advantage",
                "You have an opportunity to leave the house with "
                "something that improves your position.",
                "Register a specific claim for the designated "
                "advantage or concession.",
                "Complete a separate recorded action that secures "
                "a defined advantage or control over a designated "
                "available resource.",
            ),
        },
    },
    "influence": {
        "name": "Influence",
        "variations": {
            "influence_1": _variation(
                "Shape an important decision",
                "You want to shape an important decision at the house "
                "without openly taking control.",
                "Submit a specific proposal about a designated "
                "decision in a recorded interaction.",
                "Submit a separate, materially different proposal "
                "about that decision or another designated decision.",
            ),
            "influence_2": _variation(
                "Steer the house's priorities",
                "You believe the house is concentrating on the wrong "
                "things. You want to redirect its attention.",
                "Submit a specific alternative priority in a "
                "recorded interaction.",
                "Submit a separate alternative priority addressing "
                "a different defined issue.",
            ),
            "influence_3": _variation(
                "Change someone's course",
                "You want to change the direction of an important "
                "conversation or decision.",
                "Submit a specific recorded proposal intended to "
                "change a designated decision.",
                "Submit a separate, materially different proposal "
                "about a decision or course of action.",
            ),
        },
    },
    "settle_a_score": {
        "name": "Settle a Score",
        "variations": {
            "score_1": _variation(
                "Make someone answer for a grievance",
                "Someone at the house wronged you. You have an "
                "opportunity to make them answer for it.",
                "Confront the relevant person with the specific, "
                "scenario-established grievance in a recorded "
                "interaction.",
                "Submit a separate recorded formal grievance or "
                "request for redress identifying the same wrong.",
            ),
            "score_2": _variation(
                "Recover what you were denied",
                "Someone has denied you something you believe was "
                "rightfully yours.",
                "Submit a recorded challenge identifying the "
                "scenario-established grievance.",
                "Make a separate recorded claim for a defined form "
                "of redress or recovery.",
            ),
            "score_3": _variation(
                "Expose a past wrong",
                "You have not forgotten what happened. You want the "
                "person responsible to face the consequences.",
                "Raise the established grievance in a recorded "
                "interaction with the relevant person.",
                "Make a separate recorded disclosure or formal "
                "grievance identifying another established detail "
                "of the same wrong.",
            ),
        },
    },
    "secure_an_alliance": {
        "name": "Secure an Alliance",
        "variations": {
            "alliance_1": _variation(
                "Establish a mutual arrangement",
                "You will be safer with someone on your side. You want "
                "a clear arrangement that serves your interests.",
                "Make a recorded alliance proposal with a named "
                "guest and specific terms.",
                "Record a separate personal commitment stating "
                "what you will contribute or undertake, whether "
                "or not the other guest accepts.",
            ),
            "alliance_2": _variation(
                "Build a dependable partnership",
                "You need someone whose interests can be aligned "
                "with your own.",
                "Identify a specific shared interest and make a "
                "recorded alliance proposal.",
                "Record a separate personal responsibility or "
                "contingency defining your own contribution.",
            ),
            "alliance_3": _variation(
                "Create a strategic understanding",
                "You want a clear understanding with another guest "
                "before events move beyond your control.",
                "Make a recorded proposal setting out a specific "
                "shared objective.",
                "Record a separate personal commitment or contingency "
                "explaining what you will do to advance that objective.",
            ),
        },
    },
    "conceal": {
        "name": "Conceal",
        "variations": {
            "conceal_1": _variation(
                "Keep a secret protected",
                "There is something about you that must not become "
                "common knowledge.",
                "Use a recorded protection action to restrict one "
                "defined disclosure route for the designated secret.",
                "Use a separate recorded protection action to restrict "
                "a different defined disclosure route for that secret.",
            ),
            "conceal_2": _variation(
                "Keep your involvement hidden",
                "You have a reason to avoid attention. You intend "
                "to keep your involvement out of the story.",
                "Use a recorded action to restrict access to one "
                "designated trace of your involvement.",
                "Use a separate recorded action to restrict access "
                "to a different designated trace of your involvement.",
            ),
            "conceal_3": _variation(
                "Keep a damaging connection quiet",
                "A connection between you and another matter could "
                "cause trouble if discovered.",
                "Use a recorded protection action to restrict one "
                "defined disclosure route for the designated connection.",
                "Use a separate recorded protection action to restrict "
                "a different defined disclosure route for that connection.",
            ),
        },
    },
}


# These are the agreed role-overlap safeguards.
# "separation" means the personal objective must concern a different
# subject, action or information source from the role objective.
ROLE_RULES = {
    "killer": {
        "forbidden": {"conceal"},
        "separation": {
            "influence": "Must concern a non-murder decision.",
        },
    },
    "insider": {
        "forbidden": set(),
        "separation": {
            "expose": "Must not use the Insider's role information.",
            "obtain": "Must not use the Insider's role information.",
        },
    },
    "investigator": {
        "forbidden": set(),
        "separation": {
            "expose": "Must not use the Investigator's role information.",
            "obtain": "Must not use the Investigator's role information.",
        },
    },
    "kitty_thief": {
        "forbidden": set(),
        "separation": {
            "obtain": "Must not concern the stolen item or its management.",
            "conceal": "Must not concern the stolen item or its management.",
        },
    },
    "fraud_partner": {
        "forbidden": set(),
        "separation": {
            "obtain": "Must not concern the shared scheme.",
            "secure_an_alliance": "Must not concern the shared scheme.",
            "conceal": "Must not concern the shared scheme.",
        },
    },
    "double_dealer": {
        "forbidden": set(),
        "separation": {
            "influence": "Must not concern the two conflicting promises.",
            "secure_an_alliance": "Must not concern the two conflicting promises.",
        },
    },
    "agitator": {
        "forbidden": set(),
        "separation": {
            "influence": "Must not concern the role's pressure event.",
            "settle_a_score": "Must not use the role's pressure event or its associated information.",
        },
    },
}


def catalogue():
    """Return a defensive copy of all seven ambitions and 21 variations."""
    return deepcopy(AMBITIONS)


def get_variation(ambition_id, variation_id):
    """Return one variation or raise ValueError for an invalid selection."""
    ambition = AMBITIONS.get(ambition_id)
    if ambition is None:
        raise ValueError("Unknown personal ambition.")

    variation = ambition["variations"].get(variation_id)
    if variation is None:
        raise ValueError("Variation does not belong to this ambition.")

    return deepcopy(variation)


def objective_definitions(ambition_id, variation_id):
    """Return personal criteria in AchievementLedger format."""
    variation = get_variation(ambition_id, variation_id)
    return {
        "personal": {
            variation_id: tuple(variation["criteria"].keys())
        }
    }


def validate_assignment(role_id, ambition_id, variation_id):
    """Check the hard ban and return any separation safeguard."""
    if role_id not in {
        "killer", "blackmailer", "protector", "witness",
        "rumourmonger", "frame_artist", "lookout", "confidant",
        "insider", "investigator", "kitty_thief", "fraud_partner",
        "double_dealer", "agitator", "mediator",
    }:
        raise ValueError("Unknown role.")

    variation = get_variation(ambition_id, variation_id)
    del variation

    rules = ROLE_RULES.get(role_id, {})
    if ambition_id in rules.get("forbidden", set()):
        raise ValueError(
            "This personal ambition duplicates or conflicts with the role."
        )

    return rules.get("separation", {}).get(ambition_id)


def ambition_options(role_id):
    """Return every personal ambition variation a role may be given.

    v2 roles get their hard bans and separation safeguards. Roles from the
    live (legacy) draw, such as the Keyholder or Lock Specialist, are not in
    the v2 catalogue yet; they get the full catalogue with no extra
    safeguard instead of an error, so live game builds keep working while
    both role lists exist. The Killer never receives Conceal.
    """
    from lockin.roles import ROLES

    options = []
    for ambition_id, ambition in AMBITIONS.items():
        for variation_id, variation in ambition["variations"].items():
            if role_id in ROLES:
                try:
                    separation_rule = validate_assignment(
                        role_id, ambition_id, variation_id
                    )
                except ValueError:
                    continue
            else:
                separation_rule = None

            options.append({
                "ambition_id": ambition_id,
                "variation_id": variation_id,
                "ambition_name": ambition["name"],
                "title": variation["title"],
                "wording": variation["wording"],
                "criteria": deepcopy(variation["criteria"]),
                "separation_rule": separation_rule,
            })
    return options


def all_variation_ids():
    """Return all 21 variation IDs."""
    return tuple(
        variation_id
        for ambition in AMBITIONS.values()
        for variation_id in ambition["variations"]
    )
