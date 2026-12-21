
"""Make and check Lock-In case packs and generated scenarios.

Commands:
  python case_tools.py new mycase
  python case_tools.py check mycase
  python case_tools.py check-all
  python case_tools.py preview mycase
"""

import json
import random
import re
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import game_config as g
from archivist import render_archivist_file
from build_day5_reveal import render_reveal
from build_master_schedule import get_public_drops, merge_schedule
from dossiers import render_dossier, role_parts
from generate_blind_intel import build_blind_intel_drops
from scenario import build_scenario
from scenario_validation import validate_scenario
from skin import CASE_DIR, load_case, sk


CASES = ("wedding", "cotswolds", "chalet", "offsite")  # Wedding is the recommended first pack
PLAYER_COUNTS = (5, 6, 7, 8)
TEST_SEEDS = 25
TEST_START_DATE = "2026-12-17"


def new(cid):
    dest = CASE_DIR / f"{cid}.json"

    if dest.exists():
        sys.exit(f"{dest} already exists.")

    dest.write_text(
        (CASE_DIR / "_template.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    print(
        f"Created {dest}. Edit the values, then run: "
        f"python case_tools.py check {cid}"
    )


def _check_case_template(cid):
    base = json.loads(
        (CASE_DIR / "_template.json").read_text(encoding="utf-8")
    )["tokens"]

    toks = load_case(cid)["tokens"]

    problems = [
        f"missing token: {key}"
        for key in base
        if key not in toks
    ]

    problems += [
        f"unknown token: {key}"
        for key in toks
        if key not in base
    ]

    same = [
        key
        for key in toks
        if key in base
        and toks[key] == base[key]
        and key not in (
            "pot", "cash", "skim", "fraud_amount",
            "fraud_short", "motive_adj", "motive_hint",
            "lock2", "his",
        )
    ]

    return problems, same


def _test_one_generation(case_id, total_players, seed):
    """Build and fully validate one isolated test scenario."""

    players = [
        {
            "name": f"Test Investigator {number}",
            "phone": "",
        }
        for number in range(1, total_players)
    ]

    archivist_name = "Test Archivist"

    players.append({
        "name": archivist_name,
        "phone": "",
    })

    rng = random.Random(seed)

    scenario = build_scenario(
        players=players,
        archivist_name=archivist_name,
        rng=rng,
        case_id=case_id,
    )

    archivist_role = scenario["archivist"]["role"]

    packets = []
    assignments = []

    for number, role in enumerate(scenario["ids"], start=1):
        player = scenario["players"][role]
        is_archivist = role == archivist_role

        secret_lines = role_parts(role, scenario)[1]

        packets.append({
            "player_name": player["name"],
            "phone": player.get("phone", ""),
            "smart_lock_id": scenario["ids"][role],
            "role_key": role,
            "is_killer": role == "killer",
            "is_archivist": is_archivist,
            "secret_summary": sk(
                secret_lines[0][2:],
                scenario,
            ),
            "dossier": (
                None
                if is_archivist
                else render_dossier(role, scenario)
            ),
        })

        assignments.append({
            "account_id": f"test-account-{number}",
            "player_name": player["name"],
            "role_key": role,
            "is_archivist": is_archivist,
        })

    with tempfile.TemporaryDirectory(
        prefix="lock-in-scenario-test-"
    ) as temporary:
        folder = Path(temporary)

        scenario_path = folder / "scenario.json"
        packets_path = folder / "game_packets.json"
        assignments_path = folder / "player_assignments.json"
        intel_path = folder / "private_intel_drops.json"
        schedule_path = folder / "master_schedule.json"

        scenario_path.write_text(
            json.dumps(scenario, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        packets_path.write_text(
            json.dumps(packets, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        assignments_path.write_text(
            json.dumps(assignments, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        master_file = render_archivist_file(
            json.loads(scenario_path.read_text(encoding="utf-8"))
        )

        build_blind_intel_drops(
            scenario_path=str(scenario_path),
            out_path=str(intel_path),
            seed=seed,
        )

        merge_schedule(
            start_date_str=TEST_START_DATE,
            scenario_path=str(scenario_path),
            packets_path=str(packets_path),
            intel_path=str(intel_path),
            out_path=str(schedule_path),
            assignments_path=str(assignments_path),
        )

        errors = validate_scenario(
            scenario=json.loads(
                scenario_path.read_text(encoding="utf-8")
            ),
            packets=json.loads(
                packets_path.read_text(encoding="utf-8")
            ),
            master_file=master_file,
            intel_drops=json.loads(
                intel_path.read_text(encoding="utf-8")
            ),
            schedule=json.loads(
                schedule_path.read_text(encoding="utf-8")
            ),
            assignments=json.loads(
                assignments_path.read_text(encoding="utf-8")
            ),
        )

    return errors


def _check_generated_scenarios(case_ids):
    total_tests = 0
    failures = []

    print("\nSCENARIO GENERATION AND VALIDATION")
    print("----------------------------------")

    for case_id in case_ids:
        for total_players in PLAYER_COUNTS:
            passed = 0

            for seed in range(TEST_SEEDS):
                total_tests += 1

                try:
                    errors = _test_one_generation(
                        case_id,
                        total_players,
                        seed,
                    )

                    if errors:
                        failures.append(
                            (case_id, total_players, seed, errors)
                        )
                    else:
                        passed += 1

                except Exception as exc:
                    failures.append((
                        case_id,
                        total_players,
                        seed,
                        [f"Generation raised {type(exc).__name__}: {exc}"],
                    ))

            print(
                f"{case_id}: {total_players} players — "
                f"{passed}/{TEST_SEEDS} passed"
            )

    print("\nDETAILED FAILURES")
    print("-----------------")

    if failures:
        for case_id, players, seed, errors in failures:
            print(
                f"\nFAIL: case={case_id}, "
                f"players={players}, seed={seed}"
            )

            for error in errors:
                print(f"  - {error}")
    else:
        print("No scenario generation or validation failures.")

    print("\nSUMMARY")
    print("-------")
    print(f"Tests run: {total_tests}")
    print(f"Failures: {len(failures)}")
    print(
        "RESULT: "
        + ("FAILED — investigate before deployment." if failures
           else "PASSED.")
    )

    return not failures


def check(cid):
    problems, same = _check_case_template(cid)

    for problem in problems:
        print("PROBLEM:", problem)

    if same:
        print(
            f"Note: {len(same)} value(s) still match the template: "
            f"{', '.join(same[:8])}"
            f"{'...' if len(same) > 8 else ''}"
        )

    if problems:
        print(f"{len(problems)} template problem(s).")
        return

    _check_generated_scenarios((cid,))


def check_all():
    template_failed = False

    print("CHECKING ALL FOUR CASE PACKS")
    print("============================")

    for case_id in CASES:
        try:
            problems, same = _check_case_template(case_id)
        except Exception as exc:
            print(f"\n{case_id}: could not load case: {exc}")
            template_failed = True
            continue

        if problems:
            template_failed = True
            for problem in problems:
                print(f"{case_id}: PROBLEM: {problem}")
        else:
            print(f"{case_id}: template tokens OK")

        if same:
            print(
                f"{case_id}: note — {len(same)} value(s) "
                "still match the template."
            )

    if template_failed:
        print("\nAt least one case has a template problem.")
        return False

    return _check_generated_scenarios(CASES)


def preview(cid):
    scenario = build_scenario(
        g.PLAYERS,
        g.ARCHIVIST_NAME,
        random.Random(7),
        case_id=cid,
    )

    print(
        get_public_drops(
            datetime(2026, 12, 7),
            scenario,
        )[0]["message"]
    )

    role = next(
        role
        for role in scenario["ids"]
        if role != scenario["archivist"]["role"]
    )

    print(
        "\n----- sample dossier -----\n"
        + render_dossier(role, scenario)
    )


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "check-all":
        if not check_all():
            sys.exit(1)

    elif (
        len(sys.argv) == 3
        and sys.argv[1] in ("new", "check", "preview")
    ):
        {"new": new, "check": check, "preview": preview}[
            sys.argv[1]
        ](sys.argv[2])

    else:
        sys.exit(__doc__)
