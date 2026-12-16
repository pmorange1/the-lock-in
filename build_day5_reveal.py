import json
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

from abilities import planted_items
from dossiers import WIFI_REASON, role_parts
from evidence import WIFI_WINDOWS, zero_tap_roles
from roles import ROLE
from skin import sk
from variations import METHODS, herring_item, method_of


def infer_day5_date(schedule):
    dates = sorted({e["send_at"][:10] for e in schedule if e.get("send_at")})
    base = datetime.strptime(dates[0], "%Y-%m-%d") if dates else datetime.now()
    return (base + timedelta(days=4)).strftime("%Y-%m-%d")


def _soft_pressure(s, state=None):
    if state is None:
        p = Path("soft_pressure.json")
        if not p.exists():
            return ""
        state = json.loads(p.read_text(encoding="utf-8"))

    if not isinstance(state, dict):
        return ""

    st = state
    out = []
    if st.get("suspects"):
        k = s["players"]["killer"]["name"]
        early = [w for w, pair in st["suspects"].items() if k in pair]
        out.append("• *Day 3 top-two lists:* " + "; ".join(f"{w}: {a} + {b}" for w, (a, b) in st["suspects"].items()) +
                   f". Named the Killer on Day 3: {', '.join(early) if early else 'nobody'}.")
    if st.get("challenge"):
        tally = Counter(st["challenge"].values())
        top = max(tally.values())
        items = {it["no"]: it for it in s["evidence"]}
        for no in sorted(n for n, c in tally.items() if c == top):   # every tied item gets a verdict
            if no in items:
                it = items[no]
                out.append(f"• *Day 4 Evidence Challenge:* the group challenged E{no} ({it['title']}): verdict *{it['reliability'].upper()}*. {it['truth']}")
            else:
                out.append(f"• *Day 4 Evidence Challenge:* the group challenged E{no}, a planted addendum: verdict *PLANTED*.")
    return "*6. SOFT PRESSURE RECAP*\n" + "\n".join(out) + "\n\n" if out else ""


def render_reveal(
    s,
    soft_pressure_state=None,
    planted_items_data=None,
):
    if planted_items_data is None:
        planted_items_data = planted_items()

    if not isinstance(planted_items_data, list):
        raise ValueError("Planted evidence data must be a list.")
    I, P, v = s["ids"], s["players"], s["variants"]
    pr = set(I)
    H = lambda r: f"*{I[r]}* ({P[r]['name']})"
    has = pr.__contains__
    scout = v["opener2"] == "killer"
    cr = v["cue_role"]
    if v["self_wedge"]:
        cue = None
    elif cr == "lock_specialist":
        cue = f"{H('lock_specialist')} tapped {'in' if scout else 'out'} at `{v['entry_time']}`"
    else:
        cue = f"{H('skimmer')} tapped out at `{v['entry_time']}`"
    how = "wedged the heavy door with a *folded black silicone coaster*" if v["entry_method"] == "coaster" else "caught the door by hand before its 3s auto-lock"
    if v["exit_mode"] == "tailgate_kitty":
        exitl = f"left behind {H('kitty_thief')} at `23:20`"
    elif v["exit_mode"] == "wedge":
        exitl = "left through the still-wedged door at `23:20`"
    else:
        exitl = f"slipped out behind {H('skimmer')}'s tap at `23:20`"
    if cue is None:
        door1 = f"{H('killer')} wedged Door 1 with a *folded black silicone coaster* as they left at `23:04`, re-entered untapped at `23:12`, then {exitl}."
    else:
        door1 = f"After {cue}, {H('killer')} {how}, entering with zero Door 1 tap, then {exitl}."
    if v["door2_method"] == "pin":
        door2 = (f"{H('killer')} held <<pin_inner>> (<<pin_inner_code>>)" + (f" and got <<pin_host>> (<<pin_host_code>>) from {H('keyholder')} at `23:03`" if has("keyholder") else " and had learned <<pin_host>> (<<pin_host_code>>) earlier")
                 + ", allowing a solo unlock at `23:14`.")
    else:
        door2 = (f"{H('lock_specialist')}'s `23:10` opening left the latch un-seated, so {H('killer')} walked in at `23:14` without touching the keypad."
                 + (f" {H('keyholder')} had given {H('lock_specialist')} the <<pin_host>> upstairs at 22:45." if has("keyholder") else ""))
    if scout:
        door2 += f" {H('killer')} had also typed <<pin_inner>> beside {H('lock_specialist')} at `23:10` to scout."
    pair = (f" {H('lock_specialist')} (<<pin_host>>) and {H(v['opener2'])} (<<pin_inner>>) opened Door 2 at `23:10`." if v["opener2"]
            else f" {H('lock_specialist')} opened Door 2 alone at `23:10`." if has("lock_specialist") else "")
    M = METHODS[method_of(s)]
    wa, wb = WIFI_WINDOWS[v["wifi_owner"]]
    co = {"killer": "wedged under Door 1 after the cue", "kitty_thief": "planted at `23:20` as misdirection",
          "lock_specialist": "used at `23:08` to prop Door 1 and forgotten", "skimmer": "used at `23:06` to prop Door 1 and forgotten"}[v["coaster_owner"]]
    ev = [f"• *Wi-Fi gap:* {H(v['wifi_owner'])}, `{wa}`–`{wb}`: {WIFI_REASON[v['wifi_owner']]}.",
          f"• *Silicone coaster:* {H(v['coaster_owner'])}'s, {co}."]
    if has("kitty_thief"):
        g = v["glove_by"]
        if g == "kitty_thief":
            gl = f"{H('kitty_thief')}'s own glove, torn at the swap."
        elif g == "killer":
            gl = f"planted by {H('killer')} using gloves lifted from {H('kitty_thief')}'s coat."
        else:
            gl = f"planted by {H('router')} at `21:40` using a glove lifted from {H('kitty_thief')}'s coat."
        ev.append("• *Glove finger:* " + gl)
    if has("router") and has("kitty_thief"):
        ev.append(f"• *Dropper bottle:* {H('router')} slipped it into {H('kitty_thief')}'s coat at `22:40` as a prank.")
    zr = zero_tap_roles(s)
    ev.append("• *Zero Door 1 taps:* " + ", ".join(H(r) for r in zr) + " never used Door 1." if zr else "• *Zero Door 1 taps:* none.")
    if v["decoy"] == "keyholder":
        ev.append(f"• *One-tap decoy:* {H('keyholder')} left on {H('killer')}'s `23:04` tap.")
    if v["decoy"] == "lock_specialist":
        ev.append(f"• *One-tap decoy:* {H('lock_specialist')} followed {H('skimmer')} through at `23:06`.")
    rh = s.get("red_herring")
    if rh:
        hi = herring_item(s)
        ev.append(f"• *Red herring ({hi['title'].lower()}):* {H(rh['role'])} {hi['why']}. Innocent of the murder.")
    for p in planted_items_data:
        ev.append(f"• *Planted:* a {p['item']} placed among {p['id']}'s belongings was FALSE evidence" + (f" (planted by {H('frame_artist')})." if has("frame_artist") else "."))
    roles = "\n".join(f"• {H(r)} — *{ROLE[r]['name']}*: {role_parts(r, s)[1][0][2:]}" for r in I)
    text = (
        "*<<title>> — FINAL CASE REVEAL*\n\nSubmissions are locked. Here is what happened.\n\n"
        f"*1. THE KILLER & MOTIVE*\n• *Killer:* {H('killer')}\n• *Motive ({s['motive']['short']}):* " + s['motive']['reveal'] + "\n\n"
        f"*2. THE DOORS*\n• *Door 1:* {door1}\n• *Door 2:* {door2}{pair}\n\n"
        "*3. POISON & TIMELINE*\n• <<victim>> poured <<his>> <<drink_plain>> from a clean <<vessel>> upstairs at `22:58` and stayed on a call until `23:12`.\n"
        + f"• During the blackout (`23:05–23:17`) {H('killer')} " + M["reveal"] + "\n"
        + "• Death followed within 3–4 minutes; <<victim>> was found at `23:40`.\n\n"
        "*4. THE EVIDENCE, EXPLAINED*\n" + "\n".join(ev) + "\n\n"
        f"*5. WHO WAS WHO*\n{roles}\n\n"
        + _soft_pressure(s, soft_pressure_state) +
        f"*ARCHIVIST'S AGENDA:* {H(s['archivist']['role'])} was *{s['archivist']['variant'].replace('_', '-').upper()}*.\n\n"
        f"*SCENARIO BONUS:* {s['bonus']['text']}\n\n_Scores follow._")
    return sk(text, s)


def render_scorecard(s):
    I, v = s["ids"], s["variants"]
    L = ["# Day 5 scorecard (this run)", "", f"- Killer: {I['killer']} / {s['players']['killer']['name']}",
         f"- Door 1: {'coaster wedge' if v['entry_method'] == 'coaster' else 'hand-catch'} at {v['entry_time']}",
         f"- Door 2: {'both PINs at 23:14' if v['door2_method'] == 'pin' else 'latch left ajar from 23:10'}",
         f"- Poison: {METHODS[method_of(s)]['name']}",
         f"- Voters: {s['voters']}. Majority = {s['majority']}.", f"- Scenario bonus: {s['bonus']['text']}", "",
         "Fill final_sheet.json (python score.py init), then python score.py calc."]
    return sk("\n".join(L), s)


def build_day5_reveal(key_path="day5_solution_key.json", out_path="day5_reveal_message.txt", schedule_path="master_schedule.json",
                      append_to_schedule=True, day5_date_str=None, scenario_path="scenario.json", scorecard_path="day5_scorecard.md"):
    s = json.loads(Path(scenario_path).read_text(encoding="utf-8"))
    text = render_reveal(s)
    Path(out_path).write_text(text, encoding="utf-8")
    Path(scorecard_path).write_text(render_scorecard(s), encoding="utf-8")
    if append_to_schedule:
        f = Path(schedule_path)
        schedule = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
        day5 = day5_date_str or infer_day5_date(schedule)
        schedule = [e for e in schedule if e.get("id") != "pub_d5_2100_final_reveal"]
        schedule.append({"id": "pub_d5_2100_final_reveal", "send_at": f"{day5} 21:00", "target_type": "group", "message": text})
        schedule.sort(key=lambda e: e.get("send_at", ""))
        f.write_text(json.dumps(schedule, indent=2), encoding="utf-8")
    print("Day 5 reveal and scorecard generated; schedule updated.")
    return text


if __name__ == "__main__":
    build_day5_reveal()
