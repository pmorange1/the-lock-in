
"""Recognised source-event contract for The Lock-In achievements.

These definitions specify which recorded gameplay actions can support
personal ambition milestones. They contain metadata requirements only;
they never store private message contents.

Runtime source adapters must supply these records from the relevant
gameplay ledgers. A player-submitted claim alone is not authoritative.
"""


class AchievementEventError(ValueError):
    """Raised when a source event does not meet its contract."""


EVENT_SCHEMAS = {
    "protection_action": {
        "required": {"target_id", "route_id", "action_id"},
    },
    "disclosure": {
        "required": {"fact_id", "audience_id"},
    },
    "evidence_challenge": {
        "required": {"contradiction_id", "evidence_ids"},
    },
    "obtain_claim": {
        "required": {"target_id", "claim_id"},
    },
    "control_transfer": {
        "required": {"target_id", "transfer_id"},
    },
    "proposal": {
        "required": {"decision_id", "proposal_id"},
    },
    "confrontation": {
        "required": {"grievance_id", "target_guest_id"},
    },
    "formal_grievance": {
        "required": {"grievance_id", "record_id"},
    },
    "recovery_claim": {
        "required": {"grievance_id", "claim_id"},
    },
    "redress_claim": {
        "required": {"grievance_id", "redress_id"},
    },
    "alliance_proposal": {
        "required": {"target_guest_id", "terms_id", "proposal_id"},
    },
    "personal_commitment": {
        "required": {"proposal_id", "commitment_id"},
    },
}


# Each variation defines the permitted event type for each milestone.
# A tuple permits either event type to satisfy that milestone.
PERSONAL_EVENT_RULES = {
    "protect_1": ("protection_action", "protection_action"),
    "protect_2": ("protection_action", "protection_action"),
    "protect_3": ("protection_action", "protection_action"),

    "expose_1": ("disclosure", "disclosure"),
    "expose_2": ("evidence_challenge", "evidence_challenge"),
    "expose_3": ("disclosure", "disclosure"),

    "obtain_1": ("obtain_claim", "control_transfer"),
    "obtain_2": ("recovery_claim", "control_transfer"),
    "obtain_3": ("obtain_claim", "control_transfer"),

    "influence_1": ("proposal", "proposal"),
    "influence_2": ("proposal", "proposal"),
    "influence_3": ("proposal", "proposal"),

    "score_1": ("confrontation", "formal_grievance"),
    "score_2": ("recovery_claim", "redress_claim"),
    "score_3": (
        "confrontation",
        ("disclosure", "formal_grievance"),
    ),

    "alliance_1": ("alliance_proposal", "personal_commitment"),
    "alliance_2": ("alliance_proposal", "personal_commitment"),
    "alliance_3": ("alliance_proposal", "personal_commitment"),

    "conceal_1": ("protection_action", "protection_action"),
    "conceal_2": ("protection_action", "protection_action"),
    "conceal_3": ("protection_action", "protection_action"),
}


def validate_source_event(event_type, metadata):
    """Validate a recognised event type and its required metadata."""
    schema = EVENT_SCHEMAS.get(event_type)
    if schema is None:
        raise AchievementEventError("Unrecognised achievement event type.")

    if not isinstance(metadata, dict):
        raise AchievementEventError("Event metadata must be a dictionary.")

    required = schema["required"]
    missing = required - metadata.keys()

    if missing:
        raise AchievementEventError(
            "Achievement event is missing required metadata: "
            + ", ".join(sorted(missing))
        )

    for field in required:
        value = metadata[field]

        if field == "evidence_ids":
            if (
                not isinstance(value, (list, tuple))
                or len(value) < 2
                or any(
                    not isinstance(item, str) or not item.strip()
                    for item in value
                )
                or len(set(value)) != len(value)
            ):
                raise AchievementEventError(
                    "A challenge needs at least two distinct evidence IDs."
                )
        elif not isinstance(value, str) or not value.strip():
            raise AchievementEventError(
                f"Invalid achievement metadata: {field}."
            )

    return True


def validate_personal_event(
    variation_id, criterion_id, event_type, metadata
):
    """Check that an event type is permitted for a personal milestone."""
    rules = PERSONAL_EVENT_RULES.get(variation_id)

    if rules is None:
        raise AchievementEventError("Unknown personal ambition variation.")

    criteria = ("milestone_1", "milestone_2")
    if criterion_id not in criteria:
        raise AchievementEventError("Unknown personal ambition milestone.")

    expected = rules[criteria.index(criterion_id)]

    if isinstance(expected, str):
        permitted = {expected}
    else:
        permitted = set(expected)

    if event_type not in permitted:
        raise AchievementEventError(
            "This event type cannot satisfy that personal ambition milestone."
        )

    validate_source_event(event_type, metadata)
    return True
