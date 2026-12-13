"""Free, deterministic public case briefing for The Lock-In.

The player case board is built from the public case introduction and the
public summaries attached to house exhibits available by the current day.
It deliberately does not read roles, private messages, motives, evidence
truth fields or GM notes.
"""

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
        "Which public exhibit changes your understanding of the timeline?",
        "Which account or piece of evidence deserves closer scrutiny?",
    ],
    4: [
        "Which public exhibit do you find hardest to interpret?",
        "What alternative explanation could fit the same information?",
    ],
    5: [
        "Who do you believe is the Killer?",
        "What is the strongest public evidence supporting your decision?",
    ],
}


def clean_text(value, limit=600):
    value = re.sub(r"\s+", " ", str(value or "")).strip()
    return value[:limit]


def _day_number(value, default=1):
    try:
        return max(1, min(5, int(value or default)))
    except (TypeError, ValueError):
        return default


def _public_evidence(scenario, day):
    """Collect public exhibit summaries available by this day.

    `truth` is intentionally never read. Red-herring/planted classifications
    are not exposed in the public briefing.
    """
    try:
        from skin import sk
    except Exception:
        sk = lambda value, _scenario: value

    rows = []
    for item in (scenario or {}).get("evidence") or []:
        if not isinstance(item, dict):
            continue
        try:
            item_day = int(item.get("day") or 99)
        except (TypeError, ValueError):
            continue
        if item_day > day:
            continue

        # The summary is written for the public evidence board. Never fall
        # back to `text`, `truth`, or hidden scenario/role fields.
        summary = clean_text(sk(item.get("summary") or "", scenario), 260)
        title = clean_text(sk(item.get("title") or "Public exhibit", scenario), 90)
        if not summary:
            continue

        # Only these two statuses are safe to distinguish publicly.
        # "red herring" and "planted" remain undisclosed.
        reliability = str(item.get("reliability") or "").strip().lower()
        if reliability not in ("reliable", "ambiguous"):
            reliability = "unclassified"

        rows.append({
            "day": item_day,
            "key": clean_text(item.get("key") or "", 50).lower(),
            "title": title,
            "summary": summary,
            "reliability": reliability,
            "no": item.get("no") or 0,
        })

    rows.sort(key=lambda row: (row["day"], row["no"], row["title"]))
    return rows


def _render_evidence(rows, day):
    """Turn public exhibit summaries into a small number of case-board themes."""
    categories = [
        ("Timeline & access", {"door1", "door2", "pins", "wifi"}),
        ("The death & scene", {"tox"}),
        ("Money", {"envelope"}),
        ("Communications", {"draft"}),
        ("Physical traces", {"coaster", "glove", "twist", "herring"}),
    ]

    used = set()
    parts = []
    for heading, keys in categories:
        group = [row for row in rows if row["key"] in keys]
        if not group:
            continue
        used.update(id(row) for row in group)
        statements = []
        for row in group:
            statement = row["summary"]
            if row["reliability"] == "ambiguous":
                statement = "Still to interpret: " + statement
            if row["day"] == day:
                statement = "New today: " + statement
            statements.append(statement)
        parts.append(f"*{heading}*")
        parts.append(" ".join(statements))

    other = [row for row in rows if id(row) not in used]
    if other:
        parts.append("*Other findings*")
        parts.append(" ".join(
            ("New today: " if row["day"] == day else "") + row["summary"]
            for row in other
        ))

    if not rows:
        parts.append(
            "No public house exhibits have been released yet. "
            "This board will develop as evidence becomes available."
        )

    established = sum(1 for row in rows if row["reliability"] == "reliable")
    uncertain = sum(1 for row in rows if row["reliability"] == "ambiguous")
    new_count = sum(1 for row in rows if row["day"] == day)
    return parts, established, uncertain, new_count


def build_public_briefing(scenario, day, public_items=None):
    """Build the player-facing case board from public case data only."""
    scenario = scenario or {}
    case = scenario.get("case") or {}
    tokens = case.get("tokens") or {}
    day = _day_number(day)

    venue = clean_text(
        tokens.get("venue") or case.get("name") or "the house", 100
    )

    # Select ONE introduction. Do not append cold_open as well: in the case
    # packs it repeats the same premise as the blurb.
    incident = clean_text(
        case.get("public_overview")
        or scenario.get("public_case_overview")
        or case.get("overview")
        or case.get("blurb")
        or scenario.get("public_blurb")
        or "",
        420,
    )

    evidence = _public_evidence(scenario, day)
    evidence_parts, established_count, uncertain_count, new_count = (
        _render_evidence(evidence, day)
    )

    parts = [f"*The incident · {venue}*"]
    if incident:
        parts.append(incident)
    parts.extend(evidence_parts)

    prompts = list(DAY_PROMPTS.get(day, DAY_PROMPTS[1]))

    # Keep the existing release count for GM tooling, but do not put message
    # titles, previews or individual GM announcements in the case summary.
    public_count = sum(
        1 for item in (public_items or [])
        if isinstance(item, dict) and item.get("released") is True
    )

    return {
        "summary": "\n\n".join(parts),
        "talking_points": prompts[:3],
        "public_update_count": public_count,
        "public_evidence_count": len(evidence),
        "established_finding_count": established_count,
        "uncertain_finding_count": uncertain_count,
        "new_finding_count": new_count,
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
