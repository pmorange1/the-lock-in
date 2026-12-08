import json
import random
from pathlib import Path

from dossiers import intel_leads


def build_blind_intel_drops(scenario_path="scenario.json", out_path="private_intel_drops.json",
                            id_leaks_count=3, clue_drops_count=6, seed=None):
    """Private DMs to the five human players only. Leads are safe, true facts, never confessions."""
    s = json.loads(Path(scenario_path).read_text(encoding="utf-8"))
    rng = random.Random(seed) if seed is not None else random.SystemRandom()
    arch = s["archivist"]["name"]
    humans = [p for p in s["players"].values() if p["name"] != arch]
    subjects = [{"name": p["name"], "id": s["ids"][r]} for r, p in s["players"].items()]
    rng.shuffle(subjects)

    def recipient(avoid=None):
        pool = [p for p in humans if p["name"] != avoid] or humans
        return rng.choice(pool)

    drops = []
    for sub in subjects[:id_leaks_count]:
        r = recipient(sub["name"])
        drops.append({"drop_type": "id_to_name", "recipient_name": r["name"], "recipient_phone": r["phone"],
                      "message": ("*PRIVATE INTEL DROP — ACCESS LOG MATCH*\n\n"
                                  f"Recovered device telemetry links *{sub['id']}* to *{sub['name']}*.\n\n"
                                  "_Use this privately to test alibis, bluff, or trade in DMs._")})
    leads = intel_leads(s)
    rng.shuffle(leads)
    for lead in leads[:clue_drops_count]:
        r = recipient()
        drops.append({"drop_type": lead["category"].lower(), "recipient_name": r["name"],
                      "recipient_phone": r["phone"],
                      "message": (f"*PRIVATE INTEL DROP — {lead['category']}*\n\nA recovered note shows:\n"
                                  f"• {lead['text']}\n\n_Cross-check this against logs and testimony before voting._")})
    rng.shuffle(drops)
    Path(out_path).write_text(json.dumps(drops, indent=2), encoding="utf-8")
    return drops


if __name__ == "__main__":
    print(f"Created {len(build_blind_intel_drops())} private intel drops.")
