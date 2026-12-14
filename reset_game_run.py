"""Reset sent state and remove previous-run artifacts so a new game can start clean."""
import json
from datetime import datetime
from pathlib import Path

from paths import data_file

DEFAULT_RUN_ARTIFACTS = [
    "scenario.json", "game_packets.json", "day5_solution_key.json", "archivist_master_file.txt",
    "private_intel_drops.json", "master_schedule.json", "day5_reveal_message.txt",
    "day5_scorecard.md", "due_now.json", "due_now_formatted.txt", "my_dossier_only.txt",
    "office_hours.json", "ability_log.json", "soft_pressure.json", "final_sheet.json",
    "final_scores.txt", "public_evidence.json", "private_intel.json", "player_access.json",
    "office_hours_log.json",
]


def _p(raw):
    t = Path(raw)
    return t if t.is_absolute() else data_file(str(raw))


def reset_game_run(state_path="sent_drops.json", artifact_paths=None):
    _p(state_path).write_text(json.dumps({"updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                                            "sent_ids": []}, indent=2), encoding="utf-8")
    removed = []
    for raw in (list(artifact_paths) if artifact_paths is not None else DEFAULT_RUN_ARTIFACTS):
        t = _p(raw)
        if t.is_file():
            t.unlink()
            removed.append(str(t))
    return removed


if __name__ == "__main__":
    print(f"Reset sent_drops.json and removed {len(reset_game_run())} previous run file(s).")
