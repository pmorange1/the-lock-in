
import json
import random
from pathlib import Path

from dossiers import intel_leads


def build_blind_intel_drops(
    scenario_path="scenario.json",
    out_path="private_intel_drops.json",
    id_leaks_count=3,
    clue_drops_count=6,
    seed=None,
):
    """Give every investigator private intelligence, then distribute extras."""
    s = json.loads(Path(scenario_path).read_text(encoding="utf-8"))
    rng = random.Random(seed) if seed is not None else random.SystemRandom()

    arch_role = s["archivist"]["role"]
    humans = [
        {"role": role, **player}
        for role, player in s["players"].items()
        if role != arch_role
    ]

    if not humans:
        raise ValueError("No investigators available for private intelligence.")

    drops = []

    # Give every investigator one guaranteed, individual intelligence drop.
    leads = list(intel_leads(s))
    rng.shuffle(leads)

    for index, player in enumerate(humans):
        if leads:
            lead = leads[index % len(leads)]
            message = (
                f"*PRIVATE INTELLIGENCE — {lead['category']}*\n\n"
                f"A recovered note shows:\n"
                f"• {lead['text']}\n\n"
                "_This information is yours alone. Compare it with other evidence "
                "before deciding what it means._"
            )
            drops.append({
                "drop_type": lead["category"].lower(),
                "recipient_name": player["name"],
                "recipient_phone": player["phone"],
                "message": message,
            })

    # Additional identity matches.
    subjects = [
        {"name": p["name"], "id": s["ids"][role]}
        for role, p in s["players"].items()
    ]
    rng.shuffle(subjects)

    for subject in subjects[:id_leaks_count]:
        eligible = [
            p for p in humans
            if p["name"] != subject["name"]
        ]
        if not eligible:
            continue

        recipient = rng.choice(eligible)

        drops.append({
            "drop_type": "id_to_name",
            "recipient_name": recipient["name"],
            "recipient_phone": recipient["phone"],
            "message": (
                "*PRIVATE INTEL — ACCESS LOG MATCH*\n\n"
                f"Recovered device telemetry links *{subject['id']}* "
                f"to *{subject['name']}*.\n\n"
                "_Use this privately to test alibis, bluff, or trade information._"
            ),
        })

    # Additional true leads, distributed as evenly as possible.
    remaining = leads[len(humans):]
    rng.shuffle(remaining)

    for index, lead in enumerate(remaining[:clue_drops_count]):
        recipient = humans[index % len(humans)]

        drops.append({
            "drop_type": lead["category"].lower(),
            "recipient_name": recipient["name"],
            "recipient_phone": recipient["phone"],
            "message": (
                f"*PRIVATE INTEL — {lead['category']}*\n\n"
                f"A recovered note shows:\n"
                f"• {lead['text']}\n\n"
                "_Cross-check this against logs and testimony before voting._"
            ),
        })

    rng.shuffle(drops)

    Path(out_path).write_text(
        json.dumps(drops, indent=2),
        encoding="utf-8",
    )

    return drops


if __name__ == "__main__":
    drops = build_blind_intel_drops()
    print(f"Created {len(drops)} private intelligence drops.")
    for drop in drops:
        print(f"  {drop['recipient_name']}: {drop['drop_type']}")

