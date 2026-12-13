
"""Free, deterministic public case briefing for The Lock-In."""

import re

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


def clean_text(value, limit=240):
    value = re.sub(r"[*_#>]", "", str(value or ""))
    value = re.sub(r"\s+", " ", value).strip()
    return value[:limit]


def build_public_briefing(scenario, day, public_items):
    """Build a briefing exclusively from public information."""

    scenario = scenario or {}
    case = scenario.get("case") or {}

    venue = clean_text(
        (case.get("tokens") or {}).get("venue")
        or case.get("name")
        or "the house",
        100,
    )

    blurb = clean_text(
        case.get("blurb")
        or scenario.get("public_blurb")
        or "",
        500,
    )

    items = [
        item for item in (public_items or [])
        if isinstance(item, dict)
        and item.get("released") is True
    ][-8:]

    parts = [f"The investigation is centred on {venue}."]

    if blurb:
        parts.append(blurb)

    if items:
        parts.append("Public developments:")

        for item in items:
            title = clean_text(
                item.get("title") or "House announcement", 90
            )
            preview = clean_text(
                item.get("preview") or item.get("text") or "", 180
            )

            parts.append(
                f"• {title}" + (f" — {preview}" if preview else "")
            )
    else:
        parts.append(
            "No public group announcements have been released yet. "
            "The briefing will develop as the house publishes information."
        )

    day = max(1, min(5, int(day or 1)))
    prompts = list(DAY_PROMPTS.get(day, DAY_PROMPTS[1]))

    if items:
        latest = clean_text(items[-1].get("title"), 90)
        prompts.insert(
            0,
            f"What questions does “{latest}” raise, and what would help answer them?"
        )

    return {
        "summary": "\n\n".join(parts),
        "talking_points": prompts[:3],
        "public_update_count": len(items),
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
