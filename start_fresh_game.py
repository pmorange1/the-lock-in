import argparse

from blind_setup import build_blind_game
from build_master_schedule import merge_schedule
from generate_blind_intel import build_blind_intel_drops
from reset_game_run import reset_game_run
from scenario import ARCHIVIST_VARIANTS
from skin import list_cases, load_case


def start_fresh_game(start_date_str=None, seed=None, archivist_variant=None, case_id="cotswolds"):
    removed = reset_game_run()
    print(f"Step 1/4: Reset sent state and removed {len(removed)} old artifact(s).")
    build_blind_game(seed=seed, archivist_variant=archivist_variant, case_id=case_id)
    print("Step 2/4: Generated scenario, dossiers and Archivist file.")
    drops = build_blind_intel_drops(seed=seed)
    print(f"Step 3/4: Generated {len(drops)} private intel drop(s).")
    schedule = merge_schedule(start_date_str=start_date_str)
    print(f"Step 4/4: Built master schedule ({len(schedule)} items).")
    print("Ready. Read archivist_master_file.txt, then send drops with dispatch_due_batch.py.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--start-date", help="YYYY-MM-DD for Day 1 (default: game_config.START_DATE)")
    ap.add_argument("--seed", type=int, help="Repeatable run (testing)")
    ap.add_argument("--variant", choices=ARCHIVIST_VARIANTS, help="Pick your Archivist allegiance (default: random)")
    ap.add_argument("--case", default="cotswolds", help="Case pack in cases/ (see --list-cases)")
    ap.add_argument("--list-cases", action="store_true")
    a = ap.parse_args()
    if a.list_cases:
        for c in list_cases():
            print(f"{c:12} {load_case(c)['name']}: {load_case(c)['blurb']}")
    else:
        start_fresh_game(a.start_date, a.seed, a.variant, a.case)
