
"""Role allocation for the new Lock-In game engine."""

from lockin.roles import ROLES, validate_allocation


def allocate_roles(guest_ids, rng):
    """Assign one Killer and distribute the remaining roles.

    Roles may repeat when the guest count exceeds the role catalogue.
    Duplicate holders must receive distinct knowledge, objectives and
    abilities before the allocation is validated.
    """
    guest_ids = list(guest_ids)

    if len(guest_ids) < 5:
        raise ValueError("A game requires at least 5 guests.")

    if len(set(guest_ids)) != len(guest_ids):
        raise ValueError("Guest IDs must be unique.")

    killer_id = rng.choice(guest_ids)
    remaining_ids = [guest_id for guest_id in guest_ids
                     if guest_id != killer_id]

    available_roles = [
        role for role in ROLES
        if role != "killer"
    ]

    rng.shuffle(remaining_ids)

    allocation = {killer_id: "killer"}

    # Draw roles from a shuffled deck so small games get a different mix
    # each time. When guests outnumber roles, a fresh shuffled deck is dealt,
    # so no role repeats until every role has been used once and no role is
    # held by more than one guest more than any other.
    deck = []
    for guest_id in remaining_ids:
        if not deck:
            deck = list(available_roles)
            rng.shuffle(deck)
        allocation[guest_id] = deck.pop()

    return allocation


def validate_role_allocation(allocation, duplicate_role_details=None):
    """Validate an allocation after duplicate role details are generated."""
    return validate_allocation(
        allocation,
        duplicate_role_details=duplicate_role_details,
    )
