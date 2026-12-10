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
from collections import Counter, defaultdict
from datetime import datetime

import game_config as g
from abilities import ABILITIES, use_ability
from archivist import render_archivist_file
from build_day5_reveal import render_reveal
from build_master_schedule import get_public_drops
from draw import compositions
from dossiers import intel_leads, render_dossier
from roles import CATEGORY, ELIGIBLE_ARCHIVIST, NOISE
from scenario import build_scenario
from score import blank_sheet, compute_scores
from skin import list_cases

HERE = os.getcwd()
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
    assert len(s["evidence"]) == (10 if "kitty_thief" in pr else 8) and "draft" in keys
    d2 = next(e for e in s["evidence"] if e["key"] == "door2")["text"]
    assert ("Router" in d2) == ("router" in pr)
    texts = [render_dossier(r, s) for r in I if r != ar]
    texts += [render_reveal(s), render_archivist_file(s)] + [d["message"] for d in get_public_drops(datetime(2026, 12, 7), s) if not d.get("dynamic")]
    texts += [l["text"] for l in intel_leads(s)]
    for t in texts:
        assert not BAD.search(t), (case, total, BAD.search(t).group(0), t[:90])


def check_abilities(s, seed):
    I, v = s["ids"], s["variants"]
    for role, abs_ in ABILITIES.items():
        if role not in I or role == s["archivist"]["role"]:
            continue
        name = s["players"][role]["name"]
        for a in abs_:
            arg = {"id": "#1", "time": "23:10", "text": "Someone saw a light in the cellar.", "idpair": f"{I['killer']} coaster", None: None}[a["arg"]]
            if a["key"] == "misdirect":
                arg = [I[r] for r in I if r not in ("killer",)][0]
            if a["key"] == "trace":
                arg = I["killer"]
            if a["key"] == "watch":
                arg = "23:10"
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
    if os.path.exists("ability_log.json"):
        os.remove("ability_log.json")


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
print(f"{n} runs OK across cases: {', '.join(cases)}")
for k in ("door2_method", "opener2", "wifi_owner", "coaster_owner", "glove_by", "decoy", "exit_mode", "entry_time"):
    print(f"  {k}: {sorted(map(str, seen[k]))}")
assert len(seen["roles"]) == 17, sorted(seen["roles"])
assert len(seen["archivist_role"]) >= 7, sorted(seen["archivist_role"])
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
        run = lambda *a: subprocess.run([sys.executable, *a], cwd=d, capture_output=True, text=True, check=True).stdout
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
        assert "Case OK." in run("case_tools.py", "check", case)
print("ALL CHECKS PASSED")
