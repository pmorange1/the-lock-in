"""The Archivist (game master): five hidden agendas plus the full run file.
The Archivist holds a different eligible role each game, so their secret and footprint vary."""
from abilities import ABILITIES
from dossiers import WIFI_REASON, role_parts, wifi_window
from evidence import log_lines, twist_text
from game_config import EXPOSURE_THRESHOLD
from roles import ROLE
from skin import sk
from variations import HERRINGS, METHODS, RELEASE_PLANS, method_of

COMMON = ("You have complete access to every private file, every timeline, and the true solution of the weekend. "
          "The others know you hold this information. What they do not know is ")

BRIEFINGS = {
    "loyal": ("LOYAL ARCHIVIST", "that you are working for the truth.",
        "Guide the group toward the correct identification of the killer and the key events of the night. You may share information freely, but you are forbidden from simply stating the final answer. Make them earn it through deduction and conversation.",
        "Protect your own side-crime (your own role's secret) for as long as possible. If it becomes public knowledge, it weakens your credibility as a reliable source.",
        "Be helpful but never spoon-feed. Ask good questions. Release information when it will spark useful discussion rather than end it. You win if the final majority vote is correct."),
    "corrupt": ("CORRUPT ARCHIVIST", "that you are working against them.",
        "Ensure the group reaches the wrong conclusion. The final majority vote must name the incorrect person as the killer (or fail to reach a clear majority).",
        "Protect your own side-crime (your own role's secret). Exposure would make people trust you less, which actually helps your goal, but only if it happens at the right moment.",
        "Lie when useful. Tell selective truths. Protect the real killer. Sow doubt about the strongest theories. You may appear helpful one hour and obstructive the next. You win only if the group gets it wrong."),
    "chaotic": ("CHAOTIC ARCHIVIST", "that you have no interest in the \"correct\" answer.",
        "Maximise confusion, paranoia, and conflict. By the end of Day 5, at least three different people must have been seriously accused, and the group should still be divided.",
        "Keep your own side-crime hidden if convenient, or reveal it dramatically if it will create more chaos.",
        "Feed contradictory information to different people. Encourage wild theories. Praise weak logic and undermine strong logic. You are not trying to protect anyone or expose anyone; you are trying to make the weekend as messy and entertaining as possible. You win if the final discussion is still fractured."),
    "self_interested": ("SELF-INTERESTED ARCHIVIST", "that your only real priority is yourself.",
        "Ensure your own side-crime (your own role's secret) is never publicly exposed. Everything else is secondary.",
        "You may help or hinder the murder investigation purely according to what best protects your secret. If pointing the group at the real killer helps bury your crime, do it. If protecting the killer helps bury your crime, do that instead.",
        "Be useful when it costs you nothing. Become obstructive or misleading the moment the conversation drifts toward your own secret. Your personal survival matters more than justice. You win if your side-crime remains hidden at the final reveal."),
    "vengeful": ("VENGEFUL ARCHIVIST", "that you already have a personal stake in the outcome.",
        "Make sure the real killer is both correctly identified and publicly ruined. You want more than a quiet correct vote; you want the killer's reputation damaged as much as possible.",
        "Protect your own side-crime unless revealing it somehow helps destroy the killer more thoroughly.",
        "Push hard toward the truth, but feel free to embellish secondary details, highlight the killer's worst actions, and encourage moral outrage. You are allowed to be emotionally invested. You win if the group correctly names the killer and the final discussion leaves that person socially damaged."),
}

def win_check(variant, s):
    m, n = s["majority"], s["voters"]
    return {
        "loyal": f"WIN if the final majority ({m} of {n} votes) names the Killer.",
        "corrupt": f"WIN if fewer than {m} of {n} votes name the Killer (wrong majority or no majority).",
        "chaotic": f"WIN if no name reaches {m} votes and 3+ different people are named.",
        "self_interested": f"WIN if your own secret stays hidden (fewer than {EXPOSURE_THRESHOLD} players correctly name it).",
        "vengeful": f"WIN if {m}+ votes name the Killer AND {m}+ submissions cite the motive ({s['motive']['short']}) (house rule; GM flag).",
    }[variant]


def briefing_text(variant, s):
    title, hidden, obj, sec, how = BRIEFINGS[variant]
    ar = s["archivist"]["role"]
    return (f"YOUR SECRET ROLE: {title}\n{COMMON}{hidden}\n\nYour Objective:\n{obj}\n\n"
            f"Secondary Objective:\n{sec}\n\nHow to play:\n{how}\n\nYOUR OWN ROLE THIS GAME: {ROLE[ar]['name']}. {ROLE[ar]['oneline']}\n"
            f"WIN CHECK: {win_check(variant, s)}\n"
            "SCORING: agenda success +2, your own secret hidden +1, scenario bonus +1 (the Archivist does not vote).")


def suspicion_scores(s):
    v = s["variants"]
    sc = {r: 0 for r in s["ids"]}
    sc[v["wifi_owner"]] += 2
    sc[v["coaster_owner"]] += 2
    if "kitty_thief" in sc:
        sc["kitty_thief"] += 2 + (1 if "router" in sc else 0)   # glove finger, dropper bottle
    if "router" in sc:
        sc["router"] += 1
    if v["decoy"] != "none":
        sc[v["decoy"]] += 1
    rh = s.get("red_herring")
    if rh and rh["role"] in sc:
        sc[rh["role"]] += 1
    return sc


def variant_tips(s):
    I, v = s["ids"], s["variants"]
    ar = s["archivist"]["role"]
    sc = suspicion_scores(s)
    scape = sorted([r for r in I if r not in ("killer", ar)], key=lambda r: -sc[r])
    top = scape[0]
    tells = ", ".join(t for t in [("Wi-Fi gap" if v["wifi_owner"] == "killer" else ""), ("coaster" if v["coaster_owner"] == "killer" else ""),
                                  ("planted glove" if v["glove_by"] == "killer" else "")] if t) or "none"
    knows = s["extras"]["killer"]["knows"]
    tips = {
        "loyal": ["Safe nudge questions: which IDs have fewer than two Door 1 taps? whose phone left Wi-Fi and why? whose coaster could it be?",
                  f"Do not say {I['killer']} outright. Reward good logic with one extra fact, never the answer."],
        "corrupt": [f"Best scapegoat: {I[top]} ({top}); evidence score {sc[top]} without being the Killer.",
                    f"Killer {I['killer']} has evidence score {sc['killer']}. Real tells to bury: {tells}."],
        "chaotic": [f"Seed three accusations: {', '.join(str(I[r]) for r in scape[:2])}, then {I['killer']} late.",
                    "Tell each player a different 'confirmed' detail; praise weak logic."],
        "self_interested": [("Only " + I['killer'] + " holds a clue about your secret (the victim's notes). Keep their attention elsewhere." if knows == ar
                             else f"The Killer's notes are about {I[knows]}, not you. Your risk is the evidence trail around {I[ar]}."),
                            f"Steer away from anything near your own secret. Your ID is {I[ar]}."],
        "vengeful": [f"Feed the motive ({s['motive']['short']}): hint via the unsent draft and what {I['killer']} was overheard doing.",
                     "Encourage the group to say how they feel about the Killer before the vote."],
    }
    return tips[s["archivist"]["variant"]]


def render_archivist_file(s):
    I, P, v, X = s["ids"], s["players"], s["variants"], s["extras"]
    a = s["archivist"]
    ar = a["role"]
    me = P[ar]["name"]
    L = [f"ARCHIVIST MASTER FILE — {me}", "(Game master only. Do not forward or screenshot.)", "",
         briefing_text(a["variant"], s), "", "=== RUN TIPS ==="] + [f"• {t}" for t in variant_tips(s)]
    cr = v["cue_role"]
    method = "folded silicone coaster wedge" if v["entry_method"] == "coaster" else "hand-catch (no tool)"
    how = ("wedged as the Killer left at 23:04, re-entered untapped at 23:12" if v["self_wedge"]
           else f"cue: {cr.replace('_', ' ')} on their tap at {v['entry_time']}")
    o2 = v["opener2"]
    door2 = ("the Killer used both PINs at 23:14 (9s)." if v["door2_method"] == "pin"
             else "the latch was left ajar by the 23:10 opening; the Killer walked in at 23:14 with no keypad entry.")
    door2 += (" 23:10: two slow typists, Lock Specialist + " + I[o2] + f" ({o2})." if o2 else
              " 23:10: one slow typist (the Lock Specialist alone)." if "lock_specialist" in I else " There was no 23:10 opening.")
    L += ["", "=== THE TRUTH ===",
          f"Killer: {I['killer']} = {P['killer']['name']}. Motive ({s['motive']['short']}): {s['motive']['reveal']}",
          f"Roles in play ({s['total']} players): " + ", ".join(ROLE[r]["name"] for r in I) + f". You hold the {ROLE[ar]['name']} role.",
          f"Door 1 untapped entry at {v['entry_time']}: {method} ({how}). Exit: {v['exit_mode'].replace('_', ' ')}.",
          "Door 2: " + door2,
          f"Poison ({METHODS[method_of(s)]['name'].lower()}): " + METHODS[method_of(s)]["gm"]
          + " Call ended 23:12; blackout 23:05–23:17 (" + ("Router reset" if "router" in I else "power flicker") + ").",
          f"The Killer's private notes are about {I[X['killer']['knows']]} ({X['killer']['knows']})."]
    rh = s.get("red_herring")
    if rh:
        L.append(f"Red herring: {I[rh['role']]} ({ROLE[rh['role']]['name']}) carries the '{HERRINGS[rh['kind']]['title']}' footprint. It is innocent.")
    off = s["case"].get("clock_offset", 0)
    L.append("This game's clock: the night runs " + (f"{abs(off)} minutes {'later' if off > 0 else 'earlier'} than the classic night"
             if off else "on the classic times") + ". Every time in this file is already on this game's clock.")
    if s.get("release_plan"):
        L.append(f"Evidence release plan: {RELEASE_PLANS[s['release_plan']]['name']} (see the evidence list below for days).")
    L += ["", "=== CAST (ID, role, player, secret) ==="]
    for r in I:
        L.append(f"{I[r]:6} {ROLE[r]['name']:16} {P[r]['name']}{'  [YOU]' if r == ar else ''} | {role_parts(r, s)[1][0][2:]}")
    L += ["", "=== EXTRAS ==="] + [f"{r}: " + "; ".join(f"{k} = {', '.join(map(str, val)) if isinstance(val, (list, tuple)) else val}" for k, val in d.items()) for r, d in X.items() if r != "killer"]
    L += ["", "=== PUBLIC EVIDENCE (no. / day / reliability / truth) ==="]
    for it in s["evidence"]:
        L.append(f"E{it['no']} day {it['day']} {it['hour']} {it['reliability'].upper():12} {it['title']}: {it['truth']}")
    wa, wb = wifi_window(s)
    L += [f"Wi-Fi gap window: {wa}–{wb} ({WIFI_REASON[v['wifi_owner']]}).", "", "=== DOOR 1 LOG (as published) ==="] + log_lines(s)
    L += ["", "=== WHO KNOWS WHAT (private knowledge) ==="]
    for r in I:
        L.append(f"{I[r]} ({P[r]['name']}, {ROLE[r]['name']}):")
        L += [f"  {c}" for c in role_parts(r, s)[2]]
    L += ["", "=== ABILITIES (you resolve these; answers are system-true except Misdirect, Rumour, Plant) ==="]
    for r in I:
        if r in ABILITIES and r != ar:
            L.append(f"{I[r]} {P[r]['name']}: " + "; ".join(f"{x['key']} ({'daily' if x['limit'] == 'day' else 'once'})" for x in ABILITIES[r]))
    L += ['Resolve: python ability.py use "Name" <key> [ID, time or text]   (add --preview to test)',
          "", "=== TWIST (Day {day} {hour}, public, true) ===".format(**next((dict(day=e["day"], hour=e["hour"]) for e in s["evidence"] if e["key"] == "twist"), dict(day=3, hour="20:00"))), twist_text(s),
          "", "=== SCENARIO BONUS ===", s["bonus"]["text"] + (" (fallback: the case bonus needed a role this player count cannot hold)" if s["bonus"].get("fallback") else ""),
          "", "=== SOFT PRESSURE ===",
          'Day 3: record top-two suspects:   python soft_pressure.py suspects "Name" "A" "B"',
          'Day 4: record evidence votes:     python soft_pressure.py challenge "Name" <E-number>',
          "Recaps:                            python soft_pressure.py recap suspects|challenge",
          "Day 5: python score.py init, fill final_sheet.json from the submissions, then python score.py calc"]
    return sk("\n".join(L), s)
