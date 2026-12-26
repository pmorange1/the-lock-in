
"""Canonical personal ambition catalogue for The Lock-In.

Seven ambitions, three variations each, two independently verifiable
milestones per variation. Each milestone is worth one point.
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
                "Complete a recorded action that securely relocates or "
                "restricts access to the designated material.",
                "Complete a separate recorded action that prevents a "
                "second, independently defined disclosure or exposure.",
            ),
            "protect_2": _variation(
                "Protect a vulnerable confidence",
                "A confidence has been entrusted to you. You cannot allow "
                "it to become common knowledge.",
                "Complete a recorded action that limits access to the "
                "designated confidence.",
                "Complete a separate recorded intervention that prevents "
                "a different defined route of disclosure.",
            ),
            "protect_3": _variation(
                "Keep a damaging discovery contained",
                "A discovery could cause serious trouble if it spreads. "
                "You intend to control where it goes.",
                "Complete a recorded action that restricts access to the "
                "designated discovery.",
                "Complete a separate recorded action that prevents its "
                "exposure through another defined route.",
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
                "Reveal one established scenario fact in a recorded "
                "interaction.",
                "Reveal a separate established fact in another recorded "
                "interaction to a different guest.",
            ),
            "expose_2": _variation(
                "Challenge a false account",
                "Something about the story being told does not add up. "
                "You want the contradiction recognised.",
                "Present one pre-established contradiction in a recorded "
                "interaction.",
                "Present a separate, independently established "
                "contradiction in another recorded interaction.",
            ),
            "expose_3": _variation(
                "Reveal what someone has concealed",
                "You suspect that important information is being kept "
                "from the house.",
                "Reveal one established fact that has not yet been "
                "shared with the relevant audience.",
                "Reveal a different established fact through a separate "
                "recorded interaction.",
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
                "Make a recorded attempt to obtain the specifically "
                "designated item, information or concession.",
                "Obtain it, or secure a different defined item or "
                "concession through a separate recorded action.",
            ),
            "obtain_2": _variation(
                "Recover something lost",
                "Something important has slipped beyond your reach. "
                "You want it back.",
                "Complete a recorded attempt to recover the designated "
                "item or information.",
                "Recover it, or secure a different independently "
                "defined item or concession.",
            ),
            "obtain_3": _variation(
                "Secure an advantage",
                "You have an opportunity to leave the house with "
                "something that improves your position.",
                "Make a recorded attempt to secure the designated "
                "advantage or concession.",
                "Secure it, or obtain a different defined advantage "
                "through a separate recorded action.",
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
                "Submit or communicate a specific proposal about a "
                "defined decision in a recorded interaction.",
                "Have a separate proposal formally considered or "
                "recorded as an available option.",
            ),
            "influence_2": _variation(
                "Steer the house's priorities",
                "You believe the house is concentrating on the wrong "
                "things. You want to redirect its attention.",
                "Put forward a specific alternative priority in a "
                "recorded interaction.",
                "Have that proposal formally considered or included "
                "among the house's recorded options.",
            ),
            "influence_3": _variation(
                "Change someone's course",
                "You want to change the direction of an important "
                "conversation or decision.",
                "Make a specific recorded proposal intended to change "
                "a defined decision.",
                "Have a separate proposal formally considered or "
                "recorded as an available option.",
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
                "Confront the person with the specific, "
                "scenario-established grievance in a recorded "
                "interaction.",
                "Take a separate recorded action delivering a defined "
                "consequence connected to that grievance.",
            ),
            "score_2": _variation(
                "Recover what you were denied",
                "Someone has denied you something you believe was "
                "rightfully yours.",
                "Make a recorded challenge referring to the "
                "scenario-established grievance.",
                "Complete a separate recorded action seeking a defined "
                "form of redress or consequence.",
            ),
            "score_3": _variation(
                "Expose a past wrong",
                "You have not forgotten what happened. You want the "
                "person responsible to face the consequences.",
                "Raise the established grievance in a recorded "
                "interaction with the relevant person.",
                "Take a separate recorded action that exposes the "
                "relevant secret, challenges an agreement or reclaims "
                "something defined in the scenario.",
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
                "Make a specific recorded proposal for an alliance "
                "with defined terms.",
                "Record a separate action formalising your own "
                "commitment or setting out its agreed terms.",
            ),
            "alliance_2": _variation(
                "Build a dependable partnership",
                "You need someone whose interests can be aligned "
                "with your own.",
                "Identify a specific shared interest and make a "
                "recorded alliance proposal.",
                "Record a separate commitment, responsibility or "
                "contingency that defines your side of the arrangement.",
            ),
            "alliance_3": _variation(
                "Create a strategic understanding",
                "You want a clear understanding with another guest "
                "before events move beyond your control.",
                "Make a recorded proposal setting out a specific "
                "shared objective.",
                "Record a separate defined commitment or contingency "
                "that establishes your contribution.",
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
                "Complete a recorded action that protects the "
                "designated secret from a defined disclosure route.",
                "Complete a separate action that prevents its exposure "
                "through another defined route.",
            ),
            "conceal_2": _variation(
                "Keep your involvement hidden",
                "You have a reason to avoid attention. You intend "
                "to keep your involvement out of the story.",
                "Complete a recorded action that removes or limits "
                "a defined trace of your involvement.",
                "Complete a separate recorded action that prevents "
                "another independently defined exposure.",
            ),
            "conceal_3": _variation(
                "Keep a damaging connection quiet",
                "A connection between you and another matter could "
                "cause trouble if discovered.",
                "Complete a recorded action that protects the "
                "designated connection from one defined disclosure.",
                "Complete a separate action that prevents a different "
                "defined route of exposure.",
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
    del variation  # validates the selected ambition and variation

    rules = ROLE_RULES.get(role_id, {})
    if ambition_id in rules.get("forbidden", set()):
        raise ValueError(
            "This personal ambition duplicates or conflicts with the role."
        )

    return rules.get("separation", {}).get(ambition_id)


def all_variation_ids():
    """Return all 21 variation IDs."""
    return tuple(
        variation_id
        for ambition in AMBITIONS.values()
        for variation_id in ambition["variations"]
    )
