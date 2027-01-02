
"""Guest roles and the hidden Misinformed condition (Game Bible 6)."""

ROLE_COUNT_SPECIFIED = 15
MIN_GUESTS = 5

# key: (name, information type, signature ability, limit)
ROLES = {
    "killer": (
        "Killer",
        "the truth of the murder",
        "Misdirect or Cover Tracks (story-specific)",
        "limited and counterable",
    ),
    "blackmailer": (
        "Blackmailer",
        "a target's damaging secret",
        "make two distinct formal demands using different established secrets",
        "up to two demands; cannot force compliance",
    ),
    "protector": (
        "Protector",
        "a target who may be innocent or the Killer",
        "delay or soften one prepared personal disclosure, then use a separate protective intervention",
        "one ability-based protection and one distinct intervention",
    ),
    "witness": (
        "Witness",
        "first-hand, incomplete account of the victim's final movements",
        "choose whether and how to disclose",
        "interpretation may be mistaken",
    ),
    "rumourmonger": (
        "Rumourmonger",
        "a story-grounded rumour",
        "seed one prepared rumour and develop it using a separate scenario-provided detail",
        "one initial seed and one distinct development; can be challenged",
    ),
    "frame_artist": (
        "Frame Artist",
        "a prepared misleading artefact",
        "create and plant one player-created misleading artefact, then use it separately",
        "one planting; subsequent use is separately recorded; never alters House originals",
    ),
    "lookout": (
        "Lookout",
        "a genuine behavioural observation",
        "choose whether and how to share it",
        "no explanation or proof attached",
    ),
    "confidant": (
        "Confidant",
        "a confidence from the victim",
        "keep, disclose privately, publicly or partially",
        "decision, not automatic disclosure",
    ),
    "insider": (
        "Insider",
        "genuine but incomplete social-circle information",
        "share, trade or withhold",
        "no access to private messages",
    ),
    "investigator": (
        "Investigator",
        "two related evidence items",
        "one focused question to the Archivist",
        "answer never names the Killer",
    ),
    "kitty_thief": (
        "Kitty Thief",
        "their own theft, unrelated to the murder",
        "conceal, return, relocate, trade or blame circumstances",
        "manage the consequences",
    ),
    "fraud_partner": (
        "Fraud Partner",
        "a scheme shared with the victim",
        "disclose one established scheme detail and use a different detail to advance another part of the scheme",
        "two separate interactions; concealment alone does not qualify",
    ),
    "double_dealer": (
        "Double-Dealer",
        "two conflicting promises",
        "honour, break or renegotiate either",
        "formal breaches are recorded",
    ),
    "agitator": (
        "Agitator",
        "private information linking two guests",
        "trigger one prepared House pressure event and use a separate established fact or contradiction",
        "one pressure event; cannot force an outcome",
    ),
    "mediator": (
        "Mediator",
        "a genuine unresolved disagreement between two guests",
        "offer both guests a structured opportunity to state their positions and receive a documented proposal",
        "one mediation session with two separately recorded stages; either may refuse; cannot compel forgiveness",
    ),
}


ROLE_OBJECTIVES = {
    "killer": {
        "full": (
            "Submit two materially different, demonstrably false accounts "
            "of separate established murder-related facts."
        ),
        "partial": (
            "Submit one materially false account of an established "
            "murder-related fact."
        ),
        "failed": "Submit no qualifying false account.",
    },
    "blackmailer": {
        "full": (
            "Use two different established secrets as leverage in two "
            "separate demands seeking distinct concessions."
        ),
        "partial": (
            "Use one established secret as leverage in one qualifying demand."
        ),
        "failed": "Make no qualifying demand using an established secret.",
    },
    "protector": {
        "full": (
            "Use Shield a Disclosure to delay or soften one eligible "
            "disclosure, then protect a different eligible disclosure "
            "through a separate, timely intervention that redirects it "
            "from House publication to private delivery."
        ),
        "partial": (
            "Complete either one qualifying ability-based protection "
            "or one qualifying separate protective intervention."
        ),
        "failed": "Complete neither qualifying protective achievement.",
    },
    "witness": {
        "full": (
            "Share two different established details from the genuine "
            "eyewitness account in separate recorded interactions."
        ),
        "partial": "Share one qualifying eyewitness detail.",
        "failed": "Share no qualifying eyewitness detail.",
    },
    "rumourmonger": {
        "full": (
            "Share the prepared rumour and subsequently share a developed "
            "version containing a separate scenario-provided detail."
        ),
        "partial": (
            "Complete either the initial rumour-sharing or the qualifying "
            "developed-rumour sharing event."
        ),
        "failed": "Complete neither qualifying rumour-sharing event.",
    },
    "frame_artist": {
        "full": (
            "Create and plant a valid original misleading artefact, then "
            "use that artefact in a separate recorded interaction by "
            "presenting it to another guest or using it to support a claim."
        ),
        "partial": (
            "Complete either the valid planting or the separate "
            "qualifying use."
        ),
        "failed": "Complete neither qualifying achievement.",
    },
    "lookout": {
        "full": (
            "Share two distinct genuine scenario-defined behavioural "
            "observations in separate recorded interactions."
        ),
        "partial": "Share one qualifying observation.",
        "failed": "Share no qualifying observation.",
    },
    "confidant": {
        "full": (
            "Use two different details from the victim's confidence "
            "in separate recorded interactions."
        ),
        "partial": (
            "Use one qualifying detail from the victim's confidence."
        ),
        "failed": "Make no qualifying use of the victim's confidence.",
    },
    "insider": {
        "full": (
            "Share two distinct established facts from different "
            "social-information categories."
        ),
        "partial": (
            "Share one qualifying established social-information fact."
        ),
        "failed": "Share no qualifying social-information fact.",
    },
    "investigator": {
        "full": (
            "Submit a focused question connecting two evidence items "
            "and separately identify a pre-established inconsistency "
            "in recorded evidence."
        ),
        "partial": (
            "Complete either the qualifying focused question or the "
            "qualifying inconsistency identification."
        ),
        "failed": "Complete neither qualifying investigative achievement.",
    },
    "kitty_thief": {
        "full": (
            "Complete two distinct recorded actions involving the "
            "assigned stolen item: one that changes its custody or "
            "location, and one that uses it in a separate interaction "
            "with another guest."
        ),
        "partial": (
            "Complete one qualifying recorded action involving "
            "the assigned stolen item."
        ),
        "failed": "Complete no qualifying recorded action.",
    },
    "fraud_partner": {
        "full": (
            "Disclose or meaningfully partially disclose one established "
            "scheme detail, then use a different established detail in "
            "a separate recorded interaction to advance another part "
            "of the scheme."
        ),
        "partial": (
            "Complete either the qualifying scheme disclosure or the "
            "separate qualifying use."
        ),
        "failed": "Complete neither qualifying achievement.",
    },
    "double_dealer": {
        "full": (
            "Use both established conflicting promises in two separate "
            "recorded interactions."
        ),
        "partial": (
            "Use one established conflicting promise in a qualifying "
            "interaction."
        ),
        "failed": (
            "Use neither conflicting promise in a qualifying interaction."
        ),
    },
    "agitator": {
        "full": (
            "Trigger the designated House pressure event and complete "
            "a separate recorded information interaction using a "
            "different established fact or contradiction."
        ),
        "partial": (
            "Complete either the qualifying pressure event or the "
            "separate qualifying information interaction."
        ),
        "failed": "Complete neither qualifying achievement.",
    },
    "mediator": {
        "full": (
            "Offer both parties a structured opportunity to state "
            "their positions and separately present both with a "
            "documented proposal containing specific terms."
        ),
        "partial": (
            "Complete either the structured opportunity or the "
            "documented proposal."
        ),
        "failed": "Complete neither qualifying mediation stage.",
    },
}


MISINFORMED = dict(
    name="Misinformed",
    public=False,
    rule=(
        "believes plausible inaccurate information; receives no "
        "indication that the information is false and can pursue "
        "normal role and personal scoring"
    ),
)


def public_role_guide():
    """Purpose and information type only; never assignments or exact limits."""
    return [
        dict(key=key, name=value[0], information=value[1])
        for key, value in ROLES.items()
    ]


def validate_allocation(
    guest_roles,
    archivist_role=None,
    duplicate_role_details=None,
):
    """Validate roles and require meaningful distinctions between duplicates."""
    problems = []
    duplicate_role_details = duplicate_role_details or {}
    n = len(guest_roles)

    if n < MIN_GUESTS:
        problems.append(
            f"A game needs at least {MIN_GUESTS} guests; this one has {n}."
        )

    roles = list(guest_roles.values())
    unknown = sorted({role for role in roles if role not in ROLES})

    if unknown:
        problems.append("Unknown roles: " + ", ".join(unknown))

    if roles.count("killer") != 1:
        problems.append("Exactly one guest must be the Killer.")

    if "misinformed" in roles:
        problems.append("Misinformed is a hidden condition, not a role.")

    if archivist_role is not None:
        problems.append(
            "The Archivist is outside the guest draw and holds no guest role."
        )

    for role in set(roles):
        holders = [
            guest
            for guest, assigned_role in guest_roles.items()
            if assigned_role == role
        ]

        if len(holders) < 2:
            continue

        details = [
            duplicate_role_details.get(guest)
            for guest in holders
        ]

        fields = ("knowledge", "objective", "ability")

        valid = all(
            isinstance(item, dict)
            and all(
                isinstance(item.get(field), str)
                and item[field].strip()
                for field in fields
            )
            for item in details
        )

        if valid:
            valid = all(
                len({item[field].strip() for item in details})
                == len(details)
                for field in fields
            )

        if not valid:
            problems.append(
                f"Duplicate role '{role}' needs distinct knowledge, "
                "objective and ability for every guest."
            )

    return problems
