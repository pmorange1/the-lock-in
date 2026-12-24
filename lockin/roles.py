
"""Guest roles and the hidden Misinformed condition (Game Bible 6)."""

ROLE_COUNT_SPECIFIED = 15
MIN_GUESTS, MAX_GUESTS = 5, 10

# key: (name, information type, signature ability, limit)
ROLES = {
    "killer": ("Killer", "the truth of the murder",
               "Misdirect or Cover Tracks (story-specific)", "limited and counterable"),
    "blackmailer": ("Blackmailer", "a target's damaging secret",
                    "one formal demand for cooperation, information, silence or a promise", "once; cannot force compliance"),
    "protector": ("Protector", "a target who may be innocent or the Killer",
                  "delay or soften one prepared personal disclosure", "once, for a defined period"),
    "witness": ("Witness", "first-hand, incomplete account of the victim's final movements",
                "choose whether and how to disclose", "interpretation may be mistaken"),
    "rumourmonger": ("Rumourmonger", "a story-grounded rumour",
                     "seed one prepared rumour into House conversation", "once; can be challenged"),
    "frame_artist": ("Frame Artist", "a prepared misleading artefact",
                     "plant one player-created artefact", "once; challengeable; never alters House originals"),
    "lookout": ("Lookout", "a genuine behavioural observation",
                "choose whether and how to share it", "no explanation or proof attached"),
    "confidant": ("Confidant", "a confidence from the victim",
                  "keep, disclose privately, publicly or partially", "decision, not automatic disclosure"),
    "insider": ("Insider", "genuine but incomplete social-circle information",
                "share, trade or withhold", "no access to private messages"),
    "investigator": ("Investigator", "two related evidence items",
                     "one focused question to the Archivist", "answer never names the Killer"),
    "kitty_thief": ("Kitty Thief", "their own theft, unrelated to the murder",
                    "conceal, return, relocate, trade or blame circumstances", "manage the consequences"),
    "fraud_partner": ("Fraud Partner", "a scheme shared with the victim",
                      "conceal, disclose or partially disclose", "usually unrelated to the murder"),
    "double_dealer": ("Double-Dealer", "two conflicting promises",
                      "honour, break or renegotiate either", "formal breaches are recorded"),
    "agitator": ("Agitator", "private information linking two guests",
                 "one prepared opportunity to pressure their relationship", "cannot force an outcome"),
    "mediator": ("Mediator", "a genuine unresolved disagreement between two guests",
                 "offer both guests one structured, private opportunity to resolve or renegotiate it",
                 "either may refuse; cannot erase history or compel forgiveness"),
}

ROLE_OBJECTIVES = {
    "mediator": (
        "Secure one mutually accepted resolution, or establish that the "
        "relationship cannot be repaired."
    ),
}

MISINFORMED = dict(
    name="Misinformed",
    public=False,
    rule="believes plausible inaccurate information; a fair correction route must exist",
)


def public_role_guide():
    """Purpose and information type only; never assignments or exact limits."""
    return [
        dict(key=k, name=v[0], information=v[1])
        for k, v in ROLES.items()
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

    if not MIN_GUESTS <= n <= MAX_GUESTS:
        problems.append(
            f"A game needs {MIN_GUESTS}-{MAX_GUESTS} guests; this one has {n}."
        )

    roles = list(guest_roles.values())
    unknown = sorted({r for r in roles if r not in ROLES})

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
            guest for guest, assigned_role in guest_roles.items()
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
