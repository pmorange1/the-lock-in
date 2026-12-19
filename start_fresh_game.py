
import argparse
import json
import os
from datetime import datetime

from paths import DATA, data_file, ensure_data_dir
from blind_setup import build_blind_game
from build_master_schedule import merge_schedule
from generate_blind_intel import build_blind_intel_drops
from reset_game_run import reset_game_run, DEFAULT_RUN_ARTIFACTS
from roster import validate_for_start
from scenario import ARCHIVIST_VARIANTS
from skin import list_cases, load_case
from game_config import START_DATE


def start_fresh_game(
    start_date_str=None,
    seed=None,
    archivist_variant=None,
    case_id="cotswolds",
    features=None,
):
    ensure_data_dir()

    # All game-generation scripts must write to the persistent volume.
    os.chdir(str(DATA))

    # PRE-FLIGHT: validate everything possible before touching the old game.
    validate_for_start()
    load_case(case_id)

    datetime.strptime(
        start_date_str or START_DATE,
        "%Y-%m-%d"
    )

    if archivist_variant and archivist_variant not in ARCHIVIST_VARIANTS:
        raise ValueError(
            f"Invalid Archivist variant: {archivist_variant}"
        )

    # Back up all files that the reset or generation process can change.
    managed_files = list(dict.fromkeys(
        DEFAULT_RUN_ARTIFACTS + ["sent_drops.json"]
    ))

    backup = {}

    for name in managed_files:
        path = data_file(name)
        if path.is_file():
            backup[name] = path.read_bytes()

    print(f"Using persistent game storage: {DATA}")

    try:
        # Only reset after pre-flight checks have passed.
        removed = reset_game_run()

        print(
            f"Step 1/4: Reset sent state and removed "
            f"{len(removed)} old artifact(s)."
        )

        build_blind_game(
            seed=seed,
            archivist_variant=archivist_variant,
            case_id=case_id,
            features=features,
        )

        scenario_path = data_file("scenario.json")

        if not scenario_path.is_file():
            raise RuntimeError(
                "Game generation finished without creating scenario.json"
            )

        scenario = json.loads(
            scenario_path.read_text(encoding="utf-8")
        )

        if not scenario.get("players"):
            raise RuntimeError(
                "Generated scenario has no players."
            )

        print("Step 2/4: Generated scenario, dossiers and Archivist file.")

        drops = build_blind_intel_drops(seed=seed)

        print(
            f"Step 3/4: Generated {len(drops)} private intel drop(s)."
        )

        schedule = merge_schedule(
            start_date_str=start_date_str
        )

        schedule_path = data_file("master_schedule.json")

        if not schedule_path.is_file():
            raise RuntimeError(
                "Game generation finished without creating master_schedule.json"
            )

        json.loads(
            schedule_path.read_text(encoding="utf-8")
        )

        if not data_file("player_access.json").is_file():
            raise RuntimeError(
                "Game was generated but player_access.json is missing."
            )

        print(
            f"Step 4/4: Built master schedule ({len(schedule)} items)."
        )

        print("Game successfully created in persistent storage.")
        print("Ready. Read archivist_master_file.txt.")

        return scenario

    except Exception:
        print("Game generation failed. Restoring previous game files.")

        # Remove newly generated files and restore the previous versions.
        for name in managed_files:
            path = data_file(name)

            if name in backup:
                path.write_bytes(backup[name])
            elif path.is_file():
                path.unlink()

        print("Previous game files restored where available.")
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--start-date",
        help="YYYY-MM-DD for Day 1"
    )

    parser.add_argument(
        "--seed",
        type=int,
        help="Repeatable run for testing"
    )

    parser.add_argument(
        "--variant",
        choices=ARCHIVIST_VARIANTS
    )

    parser.add_argument(
        "--case",
        default="cotswolds"
    )

    parser.add_argument(
        "--list-cases",
        action="store_true"
    )

    args = parser.parse_args()

    if args.list_cases:
        for case in list_cases():
            details = load_case(case)
            print(
                f"{case:12} {details['name']}: {details['blurb']}"
            )
    else:
        start_fresh_game(
            args.start_date,
            args.seed,
            args.variant,
            args.case
        )
