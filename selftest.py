"""Run: python selftest.py
Checks ~2,000 random runs (5-8 players, all cases), the draw rules, evidence consistency, every ability, scoring,
soft pressure, and full pipeline runs including the command-line tools."""
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
from collections import Counter, defaultdict
from datetime import datetime

import game_config as g
import abilities
import game_builder
from abilities import ABILITIES, use_ability
from archivist import render_archivist_file
from build_day5_reveal import render_reveal
from build_master_schedule import get_public_drops
from draw import compositions
from dossiers import intel_leads, render_dossier
from roles import CATEGORY, ELIGIBLE_ARCHIVIST, NOISE
from scenario import build_scenario
from score import blank_sheet, compute_scores
from skin import list_cases, sk
from variations import CLOCK_OFFSETS, HERRINGS, METHODS, RELEASE_PLANS, TWIST_SUBJECT, to_canonical, to_display

HERE = os.getcwd()
# Keep the ability log out of the live data folder while testing.
abilities.LOG_PATH = __import__("pathlib").Path(tempfile.mkdtemp(prefix="lockin-selftest-")) / "ability_log.json"
BAD = re.compile(r"<<|>>|[{}]|None")
HUMANS = ["Sophie Bowell", "Georgie Hanks", "Sam Alexander", "Laura Smith", "Ben Jones", "Extra One", "Extra Two"]
REQ = {"cotswolds": "kitty_thief", "chalet": "router", "offsite": "fraud_partner"}
cases = list_cases()
assert len(cases) >= 4, cases


def players_for(total):
    return [{"name": n, "phone": ""} for n in HUMANS[:total - 1]] + [{"name": g.ARCHIVIST_NAME, "phone": ""}]


def check_scenario(s, total, case):
    I, v, P, X = s["ids"], s["variants"], s["players"], s["extras"]
    pr = set(I)
    ar = s["archivist"]["role"]
    assert len(I) == total and len(set(I.values())) == total and len({p["name"] for p in P.values()}) == total
    assert "killer" in pr and ar in ELIGIBLE_ARCHIVIST and ar in pr and ar != "killer" and P[ar]["name"] == g.ARCHIVIST_NAME
    cnt = Counter(CATEGORY[r] for r in pr if r != "killer")
    assert (cnt["access"], cnt["financial"], cnt["information"], cnt["wildcard"]) in compositions(total), cnt
    assert len(pr & NOISE) <= 2 and not ("double_dealer" in pr and "chaos_agent" in pr and total <= 6)
    assert "keyholder" in pr or "lock_specialist" in pr
    assert pr & {"lock_specialist", "router", "kitty_thief", "skimmer"}
    need = REQ.get(case)
    if need:
        assert need in pr and not s["bonus"].get("fallback"), (case, total)
    k = P["killer"]["name"]
    for r in ("protector", "blackmailer", "double_dealer"):
        if r in X:
            assert X[r]["target"] not in (k, P[r]["name"], g.ARCHIVIST_NAME), r
    if "witness" in X:
        assert k in X["witness"]["shortlist"]
    if "fraud_partner" in X:
        assert k in X["fraud_partner"]["shortlist"]
    if "misinformed" in X:
        assert k not in X["misinformed"]["shortlist"] and len(set(X["misinformed"]["shortlist"])) == 2
    assert X["killer"]["knows"] in pr and X["killer"]["knows"] != "killer"
    if v["door2_method"] == "lock":
        assert "lock_specialist" in pr
    else:
        assert "keyholder" in pr
    if v["opener2"]:
        assert "lock_specialist" in pr
    if v["opener2"] == "killer":
        assert v["decoy"] != "lock_specialist"
    if v["decoy"] == "lock_specialist":
        assert "skimmer" in pr
    if v["entry_method"] == "hand_catch":
        assert v["cue_role"] and not v["self_wedge"]
        assert "kitty_thief" in pr or ("skimmer" in pr and v["exit_mode"] == "tailgate_skimmer" and "lock_specialist" in pr)
    if v["self_wedge"]:
        assert v["entry_method"] == "coaster" and v["cue_role"] is None and "lock_specialist" not in pr and "skimmer" not in pr
    assert sum([v["wifi_owner"] == "killer", v["coaster_owner"] == "killer", v["glove_by"] == "killer"]) <= 2
    taps = Counter(e["value"] for e in s["door1_log"] if e["kind"] == "tap")
    exp = {"killer": 2, "skimmer": 2, "kitty_thief": 2,
           "keyholder": (2 if v["decoy"] != "keyholder" else 1) if v["door2_method"] == "pin" else 0,
           "lock_specialist": 1 if v["decoy"] == "lock_specialist" else 2}
    for r in pr:
        assert taps[I[r]] == exp.get(r, 0), (r, taps[I[r]], v)
    keys = {e["key"] for e in s["evidence"]}
    assert (("glove" in keys) and ("envelope" in keys)) == ("kitty_thief" in pr)
    pool = 3 if (s.get("features") or {}).get("clue_pool") else 0  # the rotating clue pool is opt-in
    assert len(s["evidence"]) == (11 if "kitty_thief" in pr else 9) + pool and "draft" in keys and "herring" in keys
    d2 = next(e for e in s["evidence"] if e["key"] == "door2")["text"]
    assert ("Router" in d2) == ("router" in pr)
    texts = [render_dossier(r, s) for r in I if r != ar]
    texts += [render_reveal(s), render_archivist_file(s)] + [d["message"] for d in get_public_drops(datetime(2026, 12, 7), s) if not d.get("dynamic")]
    texts += [l["text"] for l in intel_leads(s)]
    for t in texts:
        assert not BAD.search(t), (case, total, BAD.search(t).group(0), t[:90])


def check_variations(s, case):
    I, v, ev = s["ids"], s["variants"], s["evidence"]
    off = s["case"]["clock_offset"]
    ar = s["archivist"]["role"]
    by = {e["key"]: e for e in ev}
    # murder method: the wedding always switches the glass; the method shows in toxicology and on the phone mic
    m = METHODS[v["murder_method"]]
    if case == "wedding":
        assert v["murder_method"] == "glass_switch"
    assert by["tox"]["text"].endswith(m["tox"]) and m["mic"] in by["wifi"]["text"]
    assert m["killer"] in render_dossier("killer", s) or ar == "killer" or sk(m["killer"], s) in render_dossier("killer", s)
    # release plan: in order, numbered 1..n, Door 1 first, draft on Day 4, Door 2 before the PIN puzzle, twist after its subject
    assert [e["no"] for e in ev] == list(range(1, len(ev) + 1))
    assert [(e["day"], e["hour"]) for e in ev] == sorted((e["day"], e["hour"]) for e in ev)
    assert ev[0]["key"] == "door1" and (ev[0]["day"], ev[0]["hour"]) == (2, "09:30") and by["draft"]["day"] == 4
    assert all(2 <= e["day"] <= 4 for e in ev)
    slot = lambda k: (by[k]["day"], by[k]["hour"])
    assert slot("door2") < slot("pins")
    subj = TWIST_SUBJECT[s["twist"]]
    assert slot(subj) < slot("twist"), (s["release_plan"], s["twist"])
    # red herring: an innocent, never the Killer or the Archivist; public item plus a private alibi
    rh = s["red_herring"]
    assert rh["role"] not in ("killer", ar) and by["herring"]["reliability"] == "red herring" and I[rh["role"]] in by["herring"]["text"]
    assert sk(HERRINGS[rh["kind"]]["alibi"], s) in render_dossier(rh["role"], s)
    # night clock: the published Door 1 log carries this game's times, and nothing from the old clock leaks
    shown = sk(by["door1"]["text"], s)
    for e in s["door1_log"]:
        assert f"`{to_display(e['time'], off)}`" in shown
    drops = get_public_drops(datetime(2026, 12, 7), s)
    final = next(d for d in drops if d["id"] == "pub_d5_0930_final_call")["message"]
    assert "*20:30*" in final and "at 21:00" in final        # daytime schedule never moves
    assert f"*{to_display('22:00', off)} to {to_display('01:00', off)}*" in drops[0]["message"]


def check_clock():
    for off in CLOCK_OFFSETS:
        for m in range(21 * 60 + 30, 26 * 60):
            t = f"{(m // 60) % 24:02d}:{m % 60:02d}"
            assert to_canonical(to_display(t, off), off) == t, (off, t)
        for t in ("09:00", "09:30", "12:00", "13:00", "17:00", "20:30", "21:00"):
            assert to_display(t, off) == t
    # a rumour keeps the player's words exactly, times and brackets included
    s = build_scenario(players_for(6), g.ARCHIVIST_NAME, random.Random(5), forced={"clock_offset": 15, "roles": [
        "killer", "lock_specialist", "keyholder", "skimmer", "rumourmonger", "router"], "archivist_role": "router"})
    words = "I saw someone on the stairs at 23:10 <<honest>>"
    r = use_ability(s, s["players"]["rumourmonger"]["name"], "rumour", words, day="2026-12-08", preview=True)
    assert words in r["public"], r["public"]
    # a time typed on the game's clock is read correctly
    s = build_scenario(players_for(8), g.ARCHIVIST_NAME, random.Random(11), forced={"clock_offset": -45, "roles": [
        "killer", "lookout", "lock_specialist", "keyholder", "skimmer", "kitty_thief", "witness", "router"], "archivist_role": "router"})
    look = s["players"]["lookout"]["name"]
    r = use_ability(s, look, "watch", to_display("23:20", -45), day="2026-12-08", preview=True)
    assert f"`{to_display('23:20', -45)}`" in r["reply"]
    try:
        use_ability(s, look, "watch", "23:50", day="2026-12-08", preview=True)
        raise AssertionError("out-of-range time accepted")
    except ValueError as e:
        assert to_display("22:30", -45) in str(e)


def check_abilities(s, seed):
    I, v = s["ids"], s["variants"]
    off = s["case"].get("clock_offset", 0)
    for role, abs_ in ABILITIES.items():
        if role not in I or role == s["archivist"]["role"]:
            continue
        name = s["players"][role]["name"]
        for a in abs_:
            arg = {"id": "#1", "time": to_display("23:10", off), "text": "Someone saw a light in the cellar.", "idpair": f"{I['killer']} coaster", None: None}[a["arg"]]
            if a["key"] == "misdirect":
                arg = [I[r] for r in I if r not in ("killer",)][0]
            if a["key"] == "trace":
                arg = I["killer"]
            if a["key"] == "watch":
                arg = to_display("23:10", off)
            r = use_ability(s, name, a["key"], arg, day="2026-12-08", rng=random.Random(seed))
            assert not BAD.search(r["reply"]) and not BAD.search(r.get("public") or ""), (a["key"], r)
            if a["key"] == "trace":
                assert ("*YES*" in r["reply"]) == (v["wifi_owner"] == "killer")
            if a["key"] == "misdirect":
                got = {n for n, _, _ in r["tips"]}
                assert g.ARCHIVIST_NAME not in got and s["players"]["killer"]["name"] not in got and len(got) == min(2, len(got)) <= 2
            try:
                use_ability(s, name, a["key"], arg, day="2026-12-08")
                raise AssertionError("ability reuse allowed")
            except ValueError:
                pass
            if a["limit"] == "day":
                use_ability(s, name, a["key"], arg, day="2026-12-09", rng=random.Random(1))
    if abilities.LOG_PATH.exists():
        abilities.LOG_PATH.unlink()


def check_scoring(s, rng):
    P = s["players"]
    names = [P[r]["name"] for r in s["ids"] if r != s["archivist"]["role"]]
    killer = P["killer"]["name"]
    for _ in range(4):
        sheet = blank_sheet(s)
        for n in names:
            sub = sheet["submissions"][n]
            sub["vote"] = rng.choice([x for x in names if x != n])
            sub["exposed"] = rng.sample([x for x in names if x != n], rng.randint(0, 2))
            sub["choice"] = rng.choice(["A", "B"])
        res, meta = compute_scores(s, sheet)
        for n, d in res.items():
            cap = 7 if d["role"] != s["archivist"]["role"] else 4
            assert 0 <= d["total"] <= cap, (n, d)
    sheet = blank_sheet(s)
    for n in names:
        sheet["submissions"][n]["vote"] = killer if n != killer else names[0] if names[0] != killer else names[1]
    res, meta = compute_scores(s, sheet)
    assert meta["named"] and res[killer]["total"] <= 4, res[killer]
    sheet = blank_sheet(s)
    for n in names:
        sheet["submissions"][n]["vote"] = [x for x in names if x != n and x != killer][0]
    res, meta = compute_scores(s, sheet)
    assert not meta["named"] and res[killer]["total"] >= 6, res[killer]
    assert {k for k, p in res[killer]["points"] if p} >= {"not named by the majority", "secret stayed hidden"}
    res, meta = compute_scores(s, {"submissions": {}})   # a sheet with nobody filled in must still score
    assert not meta["named"] and len(res) == len(s["ids"])
    # Either/or objectives are no longer free: a blank sheet earns none of them.
    for r in ("lookout", "witness", "misinformed", "record_keeper"):
        if r in res_roles(res) and r != s["archivist"]["role"]:
            assert not any(k.startswith("special objective") and p for k, p in res[P[r]["name"]]["points"]), r


def res_roles(res):
    return {d["role"] for d in res.values()}


def check_pins():
    import random as _r
    seen = set()
    for i in range(20):
        s = build_scenario(g.PLAYERS, g.ARCHIVIST_NAME, rng=_r.Random(i))
        t = s["case"]["tokens"]
        assert t["pin_host_code"] != t["pin_inner_code"] and len(t["pin_host_code"]) == 3
        seen.add(t["pin_host_code"])
    assert len(seen) > 10, seen


with tempfile.TemporaryDirectory() as tmp:
    os.chdir(tmp)
    n = 0
    seen = defaultdict(set)
    rng = random.Random(0)
    for total in (5, 6, 7, 8):
        for case in cases:
            for seed in range(125):
                n += 1
                s = build_scenario(players_for(total), g.ARCHIVIST_NAME, random.Random(seed * 7 + total), case_id=case)
                check_scenario(s, total, case)
                check_variations(s, case)
                seen["murder_method"].add(s["variants"]["murder_method"])
                seen["clock_offset"].add(s["case"]["clock_offset"])
                seen["release_plan"].add(s["release_plan"])
                seen["herring_kind"].add(s["red_herring"]["kind"])
                seen["herring_role"].add(s["red_herring"]["role"])
                if seed < 15:
                    check_abilities(s, seed)
                    check_scoring(s, rng)
                for k, val in s["variants"].items():
                    seen[k].add(val)
                seen["roles"].update(s["ids"])
                seen["archivist_role"].add(s["archivist"]["role"])
                seen["motive"].add(s["motive"]["key"])
    os.chdir(HERE)
check_pins()
print("random PINs OK")
check_clock()
print("night clock OK")
print(f"{n} runs OK across cases: {', '.join(cases)}")
for k in ("door2_method", "opener2", "wifi_owner", "coaster_owner", "glove_by", "decoy", "exit_mode", "entry_time"):
    print(f"  {k}: {sorted(map(str, seen[k]))}")
for k in ("murder_method", "release_plan", "herring_kind"):
    print(f"  {k}: {sorted(map(str, seen[k]))}")
print(f"  clock offsets used: {len(seen['clock_offset'])} of {len(CLOCK_OFFSETS)}; red herring held by {len(seen['herring_role'])} roles")
assert seen["murder_method"] == set(METHODS) and seen["release_plan"] == set(RELEASE_PLANS) and seen["herring_kind"] == set(HERRINGS)
assert seen["clock_offset"] == set(CLOCK_OFFSETS) and len(seen["herring_role"]) >= 12
assert len(seen["roles"]) == 17, sorted(seen["roles"])
assert len(seen["archivist_role"]) == len(ELIGIBLE_ARCHIVIST), sorted(seen["archivist_role"])
assert len(seen["motive"]) == 5
print(f"  Archivist held {len(seen['archivist_role'])} different roles; {len(seen['motive'])} motives used")
print(f"  every one of the 17 roles appeared: {len(seen['roles'])}")

# full pipeline per case and player count, including the command-line tools
for total, case in ((5, cases[0]), (6, cases[1]), (7, cases[2]), (8, cases[3]), (6, cases[0])):
    with tempfile.TemporaryDirectory() as d:
        for f in os.listdir(HERE):
            if f.endswith((".py", ".md")):
                shutil.copy(f, d)
        shutil.copytree("cases", os.path.join(d, "cases"))
        if total != 6:
            extra = [n for n in HUMANS if n not in [p["name"] for p in g.PLAYERS]]
            lines = "\nPLAYERS[:] = [p for p in PLAYERS if p['name'] == ARCHIVIST_NAME]" + "".join(
                f"\nPLAYERS.append({{'name': {n!r}, 'phone': '+4477009001{i:02d}'}})" for i, n in enumerate(HUMANS[:total - 1]))
            open(os.path.join(d, "game_config.py"), "a").write(lines + "\n")
        run = lambda *a: subprocess.run([sys.executable, *a], cwd=d, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, check=True).stdout
        run("start_fresh_game.py", "--seed", "3", "--case", case, "--start-date", "2026-12-07")
        run("wrap_up_day5.py")
        sc = json.load(open(os.path.join(d, "scenario.json"), encoding="utf-8"))
        sched = json.load(open(os.path.join(d, "master_schedule.json"), encoding="utf-8"))
        out = run("dispatch_due_batch.py", "--cutoff", "2026-12-12 23:59", "--preview")
        assert f"{len(sched)} drop(s)" in out, out
        text = open(os.path.join(d, "due_now_formatted.txt"), encoding="utf-8").read()
        assert "(filled at send time)" not in text and not re.search(r"<<|>>", text)
        P = sc["players"]
        AR = sc["archivist"]["role"]
        killer, hum = P["killer"]["name"], [p["name"] for r, p in P.items() if r != AR]
        run("soft_pressure.py", "suspects", hum[0], killer, hum[1] if hum[1] != hum[0] else hum[2])
        assert "Most named" in run("soft_pressure.py", "recap", "suspects")
        run("soft_pressure.py", "challenge", hum[0], "4")
        assert "E4" in run("soft_pressure.py", "recap", "challenge")
        cands = [r for r in sc["ids"] if r in ABILITIES and r != AR]
        if cands:
            assert "ready" in run("ability.py", "list", P[cands[0]]["name"])
        run("score.py", "init")
        sh = json.load(open(os.path.join(d, "final_sheet.json"), encoding="utf-8"))
        for nm in hum:
            sh["submissions"][nm]["vote"] = killer if nm != killer else hum[0] if hum[0] != killer else hum[1]
        json.dump(sh, open(os.path.join(d, "final_sheet.json"), "w"))
        assert "FINAL SCORES" in run("score.py", "calc")
        run("build_day5_reveal.py")
        assert "Day 4 Evidence Challenge" in open(os.path.join(d, "day5_reveal_message.txt"), encoding="utf-8").read()
        case_output = run("case_tools.py", "check", case)
        assert "RESULT: PASSED." in case_output, case_output
print("ALL CHECKS PASSED")

def check_generation_failure_safety():
    enrolments = [
        {"account_id": f"test-account-{i}", "player_name": name}
        for i, name in enumerate(HUMANS[:4], start=1)
    ]
    original_enrolments = [dict(item) for item in enrolments]

    with tempfile.TemporaryDirectory() as tmp:
        data_root = Path(tmp) / "data"
        games_root = data_root / "games"
        target = games_root / "forced-failure-test"
        target.mkdir(parents=True)

        with patch.object(game_builder, "DATA", data_root), \
             patch.object(
                 game_builder,
                 "ensure_data_dir",
                 lambda: data_root.mkdir(parents=True, exist_ok=True),
             ), \
             patch.object(
                 game_builder,
                 "game_dir",
                 lambda game_id: target,
             ), \
             patch.object(
                 game_builder,
                 "validate_scenario",
                 return_value=["Forced test validation failure."],
             ) as validator:

            try:
                game_builder.build_game(
                    game_id="forced-failure-test",
                    title="Automated fail-safe test",
                    case_id=cases[0],
                    start_date="2026-12-07",
                    enrolments=enrolments,
                    archivist_name=g.ARCHIVIST_NAME,
                    archivist_account_id="test-archivist-account",
                )
                raise AssertionError(
                    "Generation unexpectedly succeeded after failed validation."
                )
            except RuntimeError as exc:
                assert "10 attempts" in str(exc), str(exc)
                assert "Forced test validation failure." in str(exc)

            assert validator.call_count == 10, validator.call_count
            assert list(target.iterdir()) == [], list(target.iterdir())
            assert sorted(p.name for p in games_root.iterdir()) == [
                "forced-failure-test"
            ]
            assert enrolments == original_enrolments

    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "protected-game"
        target.mkdir()
        sentinel = target / "keep-this-file.txt"
        sentinel.write_text("Existing game must remain untouched.")

        with patch.object(
            game_builder,
            "game_dir",
            lambda game_id: target,
        ):
            try:
                game_builder.build_game(
                    game_id="protected-game",
                    title="Existing game protection test",
                    case_id=cases[0],
                    start_date="2026-12-07",
                    enrolments=enrolments,
                    archivist_name=g.ARCHIVIST_NAME,
                    archivist_account_id="test-archivist-account",
                )
                raise AssertionError(
                    "Builder accepted an existing game directory."
                )
            except ValueError as exc:
                assert "already contains files" in str(exc)

        assert sentinel.read_text() == (
            "Existing game must remain untouched."
        )

    print("generation failure safety OK")


check_generation_failure_safety()
print("ALL CHECKS PASSED")


def check_generation_success():
    enrolments = [
        {"account_id": f"success-test-account-{i}", "player_name": name}
        for i, name in enumerate(HUMANS[:4], start=1)
    ]

    with tempfile.TemporaryDirectory() as tmp:
        data_root = Path(tmp) / "data"
        games_root = data_root / "games"
        target = games_root / "successful-generation-test"
        target.mkdir(parents=True)

        with patch.object(game_builder, "DATA", data_root), \
             patch.object(
                 game_builder,
                 "ensure_data_dir",
                 lambda: data_root.mkdir(parents=True, exist_ok=True),
             ), \
             patch.object(
                 game_builder,
                 "game_dir",
                 lambda game_id: target,
             ):

            result = game_builder.build_game(
                game_id="successful-generation-test",
                title="Automated successful generation test",
                case_id=cases[0],
                start_date="2026-12-07",
                enrolments=enrolments,
                archivist_name=g.ARCHIVIST_NAME,
                archivist_account_id="success-test-archivist",
            )

        assert result["ok"] is True, result
        assert result["status"] == "prepared", result
        assert result["validation_passed"] is True, result
        assert 1 <= result["generation_attempts"] <= 10

        expected_files = {
            "scenario.json",
            "game_packets.json",
            "day5_solution_key.json",
            "player_assignments.json",
            "archivist_master_file.txt",
            "private_intel_drops.json",
            "master_schedule.json",
            "game_manifest.json",
        }

        actual_files = {p.name for p in target.iterdir() if p.is_file()}
        assert actual_files == expected_files, actual_files

        manifest = json.loads(
            (target / "game_manifest.json").read_text(encoding="utf-8")
        )
        assert manifest["status"] == "prepared"
        assert manifest["validation_passed"] is True
        assert manifest["game_id"] == "successful-generation-test"

        scenario = json.loads(
            (target / "scenario.json").read_text(encoding="utf-8")
        )
        assignments = json.loads(
            (target / "player_assignments.json").read_text(encoding="utf-8")
        )

        assert len(scenario["ids"]) == 5
        assert len(assignments) == 5
        assert {
            item["account_id"] for item in assignments
        } == {
            *(item["account_id"] for item in enrolments),
            "success-test-archivist",
        }

        assert not list(games_root.glob("*.building-*"))

    print("generation success and publication OK")


check_generation_success()


def check_optional_features():
    """Challenges and the rotating clue pool: opt-in, never change the core draw, and stay within their caps."""
    import challenges as C
    from evidence import below_at, WIFI_WINDOWS
    from clue_pool import PICK
    seen_pool = Counter()
    for total in (5, 6, 7, 8):
        for case in cases:
            for seed in range(30):
                rs = lambda: random.Random(seed * 11 + total)
                base = build_scenario(players_for(total), g.ARCHIVIST_NAME, rs(), case_id=case)
                on = build_scenario(players_for(total), g.ARCHIVIST_NAME, rs(), case_id=case,
                                    forced={"features": {"challenges": True, "clue_pool": True}})
                # Same seed, same game: switching extras on never changes who did what.
                for k in ("ids", "variants", "motive", "archivist", "red_herring", "release_plan"):
                    assert base[k] == on[k], (k, case, total, seed)
                assert base["features"] == {} and on["features"] == {"challenges": True, "clue_pool": True}
                assert [e["key"] for e in base["evidence"]] == [e["key"] for e in on["evidence"] if e.get("pool") is None]
                check_scenario(on, total, case)
                extra = [e for e in on["evidence"] if e.get("pool")]
                assert len(extra) == PICK, extra
                nos = [e["no"] for e in on["evidence"] if e["day"] <= 4]
                assert nos == list(range(1, len(nos) + 1)), nos
                for e in extra:
                    seen_pool[e["key"]] += 1
                    for t in (e["text"], e["summary"], e["truth"]):
                        assert not BAD.search(sk(t, on)), (case, e["key"], sk(t, on))
                    if e["key"] == "bartab":
                        who = next(r for r, i in on["ids"].items() if str(i) in e["text"])
                        assert who not in ("killer", on["archivist"]["role"], (on.get("red_herring") or {}).get("role"))
                        assert who not in WIFI_WINDOWS and who not in below_at(on, "23:12"), who
                    if e["key"] == "campower":
                        assert ("lost power" in e["text"]) == ("router" not in on["ids"])
    assert set(seen_pool) == {"motion", "campower", "calllog", "bartab", "giftphotos"}, seen_pool

    # Challenges: caps, no Shield for the Killer, one claim per day, per-game Shields.
    s = build_scenario(players_for(6), g.ARCHIVIST_NAME, random.Random(5), case_id="wedding",
                       forced={"features": {"challenges": True}})
    off = build_scenario(players_for(6), g.ARCHIVIST_NAME, random.Random(5), case_id="wedding")
    AR, P = s["archivist"]["role"], s["players"]
    inv = [r for r in s["ids"] if r != AR]
    names = {r: P[r]["name"] for r in inv}
    try:
        C.status(off, names[inv[0]], "TEST-001", 1)
        raise AssertionError("challenges ran in a game without them")
    except ValueError:
        pass
    assert C.status(s, names[inv[0]], "TEST-001", 1)["daily"]["name"] == "The Guestbook"  # per-pack wording
    other = lambda r: names[next(x for x in inv if x != r)]
    for r in inv:
        n = names[r]
        got = []
        for day in range(1, 6):
            d = C.status(s, n, "TEST-001", day)["daily"]
            body = {"text": "I saw a light under the cellar door.", "target": other(r),
                    "target2": names[[x for x in inv if x != r][1]]}
            res = C.do(s, n, "TEST-001", day, "daily", body, rng=random.Random(day))
            assert not BAD.search(res["reply"]), res
            got.append(res["benefit"])
            try:
                C.do(s, n, "TEST-001", day, "daily", body)
                raise AssertionError("challenge claimed twice")
            except ValueError:
                pass
        real = [b for b in got if b]
        assert len(real) <= C.CAP and real.count("insight") <= C.INSIGHT_CAP, (r, got)
        if r == "killer":
            assert "shield" not in got and C.shields_for(n, "TEST-001") == 0
    # Settled rules: two rewards max, one lead max, Wedding first, answers public by default.
    assert (C.CAP, C.INSIGHT_CAP) == (2, 1)
    assert list_cases()[0] == "wedding"
    for day in range(1, 6):
        assert C.status(s, names[inv[0]], "TEST-001", day)["daily"]["public"] == (day != 2), day
    mine = [u for u in abilities._load()["uses"] if u.get("challenge") and u["player"] == names[inv[0]]]
    for u in mine:
        day = int(u["date"].split(":day")[1])
        assert bool(u.get("public")) == (day != 2) and bool(u.get("tips")) == (day == 2), (day, u)
    # Shields are scoped to one game and need a code.
    some = next(names[r] for r in inv if C.shields_for(names[r], "TEST-001"))
    assert C.shields_for(some, "OTHER-999") == 0 and C.shields_for(some, "") == 0
    # Player text is kept verbatim: no token filling, no clock shift.
    n = names[inv[0]]
    st = abilities._load()
    public = [u["public"] for u in st["uses"] if u.get("challenge") and u.get("public") and u["player"] == n]
    assert any("I saw a light under the cellar door." in t for t in public), public
    # A Shield cancels one naming of its holder's secret, and only that.
    from score import _shields
    sh = _shields(s, "TEST-001")
    assert sh and all(v >= 0 for v in sh.values()) and _shields(off, "TEST-001") == {}
    if abilities.LOG_PATH.exists():
        abilities.LOG_PATH.unlink()
    print("optional features OK")


check_optional_features()
print("ALL CHECKS PASSED")

