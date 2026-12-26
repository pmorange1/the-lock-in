"""The five scenario foundations (Game Bible 4). Social worlds, not fixed plots."""

FOUNDATIONS = {
    "country_estate": dict(name="Country Estate",
        identity="Tradition, inheritance, family history, old loyalties, wealth and reputation."),
    "private_celebration": dict(name="Private Celebration",
        identity="Friendship, romance, jealousy, status and betrayal; not every story must be romantic."),
    "corporate_retreat": dict(name="Corporate Retreat",
        identity="Ambition, professional competition, stolen credit, misconduct and loyalty."),
    "winter_retreat": dict(name="Winter Retreat",
        identity="Isolation, dependence, shared history and old promises; not merely who could leave."),
    "exclusive_weekend": dict(name="Exclusive Weekend",
        identity="Privileged strangers, influence, blackmail, hidden identities and mysterious invitations."),
}

# Existing case packs that may lend names, settings and atmosphere (Game Bible 4).
# Their old access-control puzzles are not carried over.
LEGACY_PACK_HINTS = {
    "cotswolds": "country_estate",
    "wedding": "private_celebration",
    "offsite": "corporate_retreat",
    "chalet": "winter_retreat",
}

# Generation order (Game Bible 5): each step builds on the one before.
GENERATION_STEPS = (
    "foundation", "victim", "gathering_and_guest_network", "murder_truth",
    "roles_and_objectives", "knowledge_maps", "evidence_and_discoveries", "validation_and_approval",
)

MAX_GENERATION_ATTEMPTS = 10  # total, including regenerations (Game Bible 5.5)
FOUNDATIONS_PER_SCENARIO = 3  # starting library target: 15 mystery foundations
