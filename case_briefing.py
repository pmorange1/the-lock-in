"""Free, deterministic public case briefing for The Lock-In."""

DAY_PROMPTS = {
    1: [
        "What have you learned about the other people in the house?",
        "Which early account would you like to hear more about?",
    ],
    2: [
        "Which details from different accounts do not quite match?",
        "What would help establish a clearer timeline?",
    ],
    3: [
        "Who are your two leading suspects, and what public information supports each choice?",
        "Which account deserves the closest scrutiny?",
    ],
    4: [
        "Which public exhibit or announcement do you find least reliable?",
        "What alternative explanation could fit the same information?",
    ],
    5: [
        "Who do you believe is the Killer?",
        "What is the strongest information supporting your final decision?",
    ],
}


def clean_text(value, limit=600):
    import re
    value = re.sub(r"[*_#>]", "", str(value or ""))
    value = re.sub(r"\s+", " ", value).strip()
    return value[:limit]


def build_public_briefing(scenario, day, public_items=None):
    """Build a short public case overview, never a feed of individual releases."""
    scenario = scenario or {}
    case = scenario.get("case") or {}
    tokens = case.get("tokens") or {}

    venue = clean_text(
        tokens.get("venue") or case.get("name") or "the house", 100
    )

    # Only explicitly public case-pack fields are considered here. Do not
    # derive the overview from private scenario facts, roles, motives or clues.
    overview = clean_text(
        case.get("public_overview")
        or case.get("overview")
        or scenario.get("public_case_overview")
        or scenario.get("public_blurb")
        or "",
        900,
    )
    blurb = clean_text(case.get("blurb") or "", 500)
    cold_open = clean_text(tokens.get("cold_open") or "", 500)

    public_facts = case.get("public_facts") or []
    facts = [
        clean_text(fact, 220)
        for fact in public_facts
        if str(fact or "").strip()
    ][:4]

    day = max(1, min(5, int(day or 1)))
    day_context = {
        1: "The investigation is just beginning. Establish what happened and listen carefully to the accounts around the house.",
        2: "The investigation is developing. Compare accounts and exhibits, and look for details that do not quite fit.",
        3: "The group is beginning to narrow its suspicions. Separate what is established from what is still only an explanation.",
        4: "The investigation is entering its final stage. Test the reliability of the evidence and consider alternative explanations.",
        5: "The final decision is approaching. Weigh the public evidence carefully before deciding who you believe is the Killer.",
    }[day]

    parts = [f"The case is centred on {venue}."]
    if overview:
        parts.append(overview)
    if blurb and blurb.lower() not in (overview or "").lower():
        parts.append(blurb)
    if cold_open and cold_open.lower() not in (overview or "").lower():
        parts.append(cold_open)
    if facts:
        parts.append("The public case establishes: " + " ".join(facts))
    parts.append(day_context)

    prompts = list(DAY_PROMPTS.get(day, DAY_PROMPTS[1]))

    # Keep this count for existing GM tooling, but never insert individual
    # message titles or previews into the case overview.
    public_count = sum(
        1 for item in (public_items or [])
        if isinstance(item, dict) and item.get("released") is True
    )

    return {
        "summary": "\n\n".join(parts),
        "talking_points": prompts[:3],
        "public_update_count": public_count,
        "day": day,
        "generated": True,
    }


def apply_public_override(scenario, generated):
    """Apply an explicit GM override without changing the automatic version."""
    override = (scenario or {}).get("public_briefing_override") or {}
    result = dict(generated)

    if str(override.get("summary") or "").strip():
        result["summary"] = override["summary"].strip()
        result["summary_overridden"] = True
    else:
        result["summary_overridden"] = False

    points = override.get("talking_points") or []
    if points:
        result["talking_points"] = [
            str(point).strip()
            for point in points
            if str(point).strip()
        ][:4]
        result["talking_points_overridden"] = True
    else:
        result["talking_points_overridden"] = False

    return result
