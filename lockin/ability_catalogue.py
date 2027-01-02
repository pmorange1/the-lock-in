
"""The 15 role abilities for The Lock-In.

Abilities create opportunities to pursue role objectives. Using an
ability never automatically awards objective points.
"""

from lockin.ability_contract import validate_catalogue


def _ability(
    key,
    role_key,
    name,
    description,
    limit,
    input_spec,
    availability,
    effect,
    visibility,
    counterplay,
    objective_support,
):
    return {
        "key": key,
        "role_key": role_key,
        "name": name,
        "description": description,
        "limit": limit,
        "input": input_spec,
        "availability": availability,
        "effect": effect,
        "visibility": visibility,
        "counterplay": counterplay,
        "objective_support": objective_support,
        "does_not_auto_score": True,
    }


ABILITIES = [
    _ability(
        "killer_misdirect",
        "killer",
        "Misdirect",
        "Choose an established murder-related fact and submit a misleading account.",
        2,
        {"type": "account", "requires_established_fact": True},
        "During the active game when the Killer has a relevant established fact.",
        "Records the account separately for review. It does not change established evidence.",
        "private",
        "The account can be challenged against established facts and other recorded accounts.",
        "Can support one false-account achievement per qualifying use. The account must still be materially false and separately established as such.",
    ),
    _ability(
        "blackmailer_formal_demand",
        "blackmailer",
        "Formal Demand",
        "Use an established damaging secret to make a formal demand of another guest.",
        2,
        {"type": "target_and_demand", "requires_established_secret": True},
        "During the active game when the Blackmailer has an unused established secret.",
        "Records the secret reference, target and requested concession without forcing compliance.",
        "target",
        "The target may refuse, expose the demand or seek help. A demand cannot compel an outcome.",
        "Can support one qualifying demand. A second scoring achievement requires a different established secret and a distinct concession.",
    ),
    _ability(
        "protector_shield_disclosure",
        "protector",
        "Shield a Disclosure",
        "Delay or soften one eligible prepared personal disclosure.",
        1,
        {
            "type": "disclosure_and_protection",
            "actions": ["delay", "soften"],
            "requires_eligible_disclosure": True,
        },
        "Before the selected disclosure is released.",
        "Applies the selected delay or softened version to that disclosure. It cannot erase the underlying truth.",
        "private",
        "The protection is limited to one eligible disclosure and may be overcome through a separate defined route.",
        "Supports the ability-based protection achievement only. The second role achievement must use a different eligible disclosure and a separate intervention.",
    ),
    _ability(
        "witness_choose_disclosure",
        "witness",
        "Witness Account",
        "Choose whether and how to share a genuine detail from the eyewitness account.",
        2,
        {"type": "detail_and_audience", "requires_genuine_detail": True},
        "During the active game when sharing an established eyewitness detail.",
        "Records the selected detail and audience. The Witness may give an incomplete account but cannot change the underlying scenario fact.",
        "target",
        "Other guests may challenge the interpretation. The account is not proof of the murderer's identity.",
        "Supports sharing one genuine eyewitness detail per qualifying interaction. Two different details must be shared separately.",
    ),
    _ability(
        "rumourmonger_develop_rumour",
        "rumourmonger",
        "Seed and Develop",
        "Introduce the prepared rumour, then develop it with a separate scenario-provided detail.",
        2,
        {
            "type": "stage_and_audience",
            "stages": ["seed", "develop"],
            "development_requires_separate_detail": True,
        },
        "The seed stage precedes the development stage; development requires its separate established detail.",
        "Records the initial rumour and its later development as distinct events.",
        "house",
        "Guests may challenge the rumour. The development must use its designated separate detail.",
        "Supports the initial rumour-sharing and developed-rumour achievements. Neither stage alone guarantees the full role objective.",
    ),
    _ability(
        "frame_artist_plant",
        "frame_artist",
        "Plant and Use a Misleading Artefact",
        "Create and plant one original misleading artefact, then separately present or use it to support a claim.",
        1,
        {
            "type": "artefact_stage",
            "stages": ["create_and_plant", "present_or_use"],
            "use_requires_existing_plant": True,
            "use_requires_separate_interaction": True,
        },
        "Planting must be completed before the separate presentation or use stage.",
        "Records the player's original artefact, its planting location and any later presentation or use as separate events. It never edits or replaces House evidence.",
        "private",
        "The artefact remains distinguishable from House originals and can be questioned or exposed. The later use must refer to the same planted artefact.",
        "Planting supports the first achievement. A separate recorded presentation to another guest or use to support a claim supports the second.",
    ),
    _ability(
        "lookout_share_observation",
        "lookout",
        "Share an Observation",
        "Choose whether and how to share a genuine behavioural observation.",
        2,
        {"type": "observation_and_audience", "requires_scenario_observation": True},
        "During the active game when sharing a designated observation.",
        "Records the selected observation and audience without adding an explanation or claiming proof.",
        "target",
        "The observation may be challenged or interpreted differently by other guests.",
        "Supports sharing one genuine observation per qualifying interaction. Two distinct observations must be shared separately.",
    ),
    _ability(
        "confidant_manage_confidence",
        "confidant",
        "Manage the Confidence",
        "Choose to keep, disclose privately, disclose publicly or partially disclose a detail entrusted by the victim.",
        2,
        {"type": "disclosure_choice", "requires_victim_confidence": True},
        "During the active game when deciding how to handle an established confidence detail.",
        "Records the chosen handling of the selected detail. Withholding it remains a valid choice but does not count as disclosure.",
        "private",
        "The recipient may challenge whether the detail was disclosed accurately; withholding it creates no disclosure record.",
        "Only a recorded disclosure or meaningful partial disclosure of an established confidence detail qualifies. Keeping information private does not score. A second achievement requires a different detail disclosed in a separate interaction.",
    ),
    _ability(
        "insider_social_information",
        "insider",
        "Social Intelligence",
        "Choose whether to share, trade or withhold genuine social-circle information.",
        2,
        {"type": "information_and_action", "requires_established_social_fact": True},
        "During the active game when handling an established social-information detail.",
        "Records the chosen action and information reference. It grants no access to private messages.",
        "target",
        "Recipients may question the information or decline a proposed exchange.",
        "Supports sharing one established social fact. The full objective requires two facts from different social-information categories.",
    ),
    _ability(
        "investigator_focused_question",
        "investigator",
        "Focused Question",
        "Submit a focused question connecting two related evidence items, then separately identify a pre-established inconsistency in recorded evidence.",
        1,
        {
            "type": "investigation_stage",
            "stages": ["focused_question", "identify_inconsistency"],
            "question_requires_two_evidence_items": True,
            "inconsistency_requires_pre_established_record": True,
            "inconsistency_requires_separate_interaction": True,
        },
        "The question requires two available related evidence items. The inconsistency stage is a separate action using an inconsistency already present in the established record.",
        "Records the question and its evidence references. A separate inconsistency report records the relevant evidence references and the pre-established conflict. The Archivist's answer never names the Killer.",
        "private",
        "The Archivist may clarify limits or ambiguity. An inconsistency claim can be checked against the established record and cannot be invented by the Investigator.",
        "The focused question supports the first achievement. A separate valid report identifying a pre-established inconsistency supports the second.",
    ),
    _ability(
        "kitty_thief_manage_item",
        "kitty_thief",
        "Manage the Stolen Item",
        "Manage your own assigned stolen item by changing its custody or location, then use it in a separate interaction with another guest.",
        2,
        {
            "type": "item_stage",
            "stages": ["change_custody_or_location", "use_in_guest_interaction"],
            "requires_assigned_stolen_item": True,
            "second_stage_requires_first": True,
            "second_stage_requires_separate_interaction": True,
        },
        "The item must be assigned to the Kitty Thief and remain within the scenario's permitted rules. The second stage follows the first.",
        "Records a permitted custody or location change. A later interaction records how the same item was used with another guest. A proposed trade can be recorded without requiring the other guest to accept it.",
        "private",
        "Other guests may discover the item, question its movement or refuse a proposed trade. The Kitty Thief cannot claim an unrecorded movement or use.",
        "A qualifying custody or location change supports the first achievement. A separate recorded interaction using the assigned item supports the second; another guest's agreement is not required.",
    ),
    _ability(
        "fraud_partner_scheme",
        "fraud_partner",
        "Manage the Scheme",
        "Choose to conceal, disclose, partially disclose or use an established detail of the shared scheme to advance another part of it.",
        2,
        {
            "type": "scheme_detail_action",
            "actions": [
                "conceal",
                "disclose",
                "partial_disclose",
                "use_to_advance_scheme",
            ],
            "requires_established_scheme_detail": True,
            "use_requires_different_detail": True,
            "use_requires_recorded_scheme_advancement": True,
        },
        "During the active game when handling an established scheme detail. The scheme-advancement action must use a different detail from any qualifying disclosure.",
        "Records the selected scheme detail and action. A scheme-advancement action must identify the separate part of the scheme it advances. It cannot change the underlying scheme facts.",
        "private",
        "A recipient may challenge a disclosure or reveal what they already know. A claimed scheme advancement must have a separately recorded outcome.",
        "The first achievement requires a recorded disclosure or meaningful partial disclosure of an established scheme detail. The second requires a different established detail to be used in a separate recorded interaction to advance another part of the scheme. Concealment alone satisfies neither achievement.",
    ),
    _ability(
        "double_dealer_manage_promise",
        "double_dealer",
        "Manage a Promise",
        "Choose to honour, break or renegotiate one of your two established conflicting promises.",
        2,
        {"type": "promise_and_decision", "requires_assigned_promise": True},
        "During the active game when acting on either established promise.",
        "Records the decision and any formal breach or renegotiated terms.",
        "target",
        "The affected guest may refuse renegotiation, challenge the breach or respond to it.",
        "Supports one qualifying promise interaction. The full objective requires separate interactions involving both conflicting promises.",
    ),
    _ability(
        "agitator_house_pressure",
        "agitator",
        "Apply House Pressure",
        "Trigger the prepared House pressure event, then separately use a different established fact or contradiction in an information interaction.",
        1,
        {
            "type": "pressure_and_information_stage",
            "stages": ["trigger_pressure_event", "use_separate_information"],
            "requires_prepared_event": True,
            "information_requires_different_established_fact": True,
            "information_requires_separate_interaction": True,
        },
        "The pressure event can be triggered once when available. The separate information interaction can occur afterwards and must use a different established fact or contradiction.",
        "Publishes the designated pressure event to the House channel. Separately records the Agitator's use of another established fact or contradiction in an information interaction. Neither action dictates another guest's response.",
        "house",
        "Guests choose how to respond and may challenge the information behind either interaction. The second action cannot simply repeat the pressure event.",
        "The pressure event supports the first achievement. A separate recorded information interaction using a different established fact or contradiction supports the second.",
    ),
    _ability(
        "mediator_structured_session",
        "mediator",
        "Structured Mediation",
        "Offer both parties a structured opportunity to state their positions, then present a documented proposal with specific terms.",
        1,
        {
            "type": "mediation_stage",
            "stages": ["positions", "proposal"],
            "proposal_requires_specific_terms": True,
        },
        "During the active game when a genuine unresolved disagreement is designated.",
        "Records the two stages separately. Each party may decline to participate or reject the proposal.",
        "private",
        "Neither party can be compelled to participate, agree, forgive or accept the proposal.",
        "Supports the structured-opportunity stage and the separate documented-proposal stage. Opening a session alone does not complete the role objective.",
    ),
]


def catalogue():
    """Return a validated defensive copy of the 15-role ability catalogue."""
    return validate_catalogue(ABILITIES)


def ability_for_role(role_key):
    """Return the ability assigned to one role."""
    matches = [
        ability for ability in catalogue()
        if ability["role_key"] == role_key
    ]

    if len(matches) != 1:
        raise ValueError("Unknown role or missing role ability.")

    return matches[0]
