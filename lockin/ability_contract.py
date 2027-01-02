
"""Canonical data contract for The Lock-In abilities."""

from copy import deepcopy

from lockin.roles import ROLES


VISIBILITIES = {"private", "target", "house", "public"}

REQUIRED_FIELDS = {
    "key",
    "role_key",
    "name",
    "description",
    "limit",
    "input",
    "availability",
    "effect",
    "visibility",
    "counterplay",
    "objective_support",
    "does_not_auto_score",
}


class AbilityContractError(ValueError):
    """Raised when an ability does not meet the agreed contract."""


def validate_ability(ability):
    """Validate one role ability without executing its effect."""

    if not isinstance(ability, dict):
        raise AbilityContractError("An ability must be a dictionary.")

    missing = REQUIRED_FIELDS - set(ability)
    extra = set(ability) - REQUIRED_FIELDS

    if missing:
        raise AbilityContractError(
            "Missing ability fields: " + ", ".join(sorted(missing))
        )

    if extra:
        raise AbilityContractError(
            "Unknown ability fields: " + ", ".join(sorted(extra))
        )

    for field in (
        "key",
        "role_key",
        "name",
        "description",
        "availability",
        "effect",
        "counterplay",
        "objective_support",
    ):
        value = ability[field]
        if not isinstance(value, str) or not value.strip():
            raise AbilityContractError(
                f"Ability field '{field}' must contain text."
            )

    if ability["role_key"] not in ROLES:
        raise AbilityContractError("Ability has an unknown role.")

    limit = ability["limit"]
    if limit is not None and (
        isinstance(limit, bool)
        or not isinstance(limit, int)
        or limit < 1
    ):
        raise AbilityContractError(
            "Ability limit must be a positive integer or None."
        )

    input_spec = ability["input"]
    if not isinstance(input_spec, dict):
        raise AbilityContractError("Ability input must be a dictionary.")

    if not isinstance(ability["does_not_auto_score"], bool):
        raise AbilityContractError(
            "The automatic-scoring safeguard must be explicit."
        )

    if ability["does_not_auto_score"] is not True:
        raise AbilityContractError(
            "Using an ability must never automatically award objective points."
        )

    if ability["visibility"] not in VISIBILITIES:
        raise AbilityContractError("Unknown ability visibility.")

    return deepcopy(ability)


def validate_catalogue(abilities):
    """Validate a complete catalogue and require unique ability keys."""

    if not isinstance(abilities, list) or not abilities:
        raise AbilityContractError(
            "The ability catalogue must be a non-empty list."
        )

    clean = []
    keys = set()

    for ability in abilities:
        item = validate_ability(ability)

        if item["key"] in keys:
            raise AbilityContractError(
                "Ability keys must be unique."
            )

        keys.add(item["key"])
        clean.append(item)

    return clean
