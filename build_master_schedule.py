"""Builds the five-day schedule (design lock section 5): evidence by day, soft pressure, private drops."""
import json
from datetime import datetime, timedelta
from pathlib import Path

from game_config import EXPOSURE_THRESHOLD, OFFICE_HOURS_QUESTIONS, START_DATE
from roles import ACCESS, FINANCIAL, INFO, ROLE, WILD
from skin import sk

POOL_ORDER = (("Access", ACCESS), ("Financial", FINANCIAL), ("Information", INFO), ("Wildcard", WILD))
WORDS = {4: "four", 5: "five", 6: "six", 7: "seven"}


def _case_open(s):
    arch = s["archivist"]["name"]
    money = ("<<cash>> cash was replaced with cut-up newspaper" if "kitty_thief" in s["ids"]
             else "<<skim>> has gone missing from the <<skim_source>>" if "skimmer" in s["ids"] else None)
    tail = f", and {money}" if money else ""
    return (
        "*<<title>> — CASE OPEN*\n\n<<cold_open>>\n\n"
        "<<venue>> is cut off by <<isolation>> from *22:00 to 01:00*. At *23:40*, *<<victim_full>>* (holder of the <<pot>> <<pot_name>>) "
        f"was found poisoned in the *<<inner_full>>* via <<his>> <<drink>>{tail}.\n\n"
        "*LAYOUT & LOCKS:*\n`[<<upstairs_name>>]` <-> *(Door 1: <<lock1>> — 3s auto-lock, logs every phone tap)* <-> `[<<hall_name>>]` "
        "<-> *(Door 2: <<lock2>>)* <-> `[<<inner_name>>]`\n\n"
        f"*THE ARCHIVIST:* *{arch}* has complete access to every private file, timeline and the true solution. Everyone knows who they are. "
        "Nobody knows what they want. Treat everything the Archivist says as *testimony, not evidence*. The Archivist does not vote.\n\n"
        f"*YOU ARE NOT THE POLICE.* {WORDS[s['voters']].capitalize()} of you are the people who were there, and one of you is the Killer. "
        "You have five days. The building is locked, the evidence is incomplete, and the only person who can see everything may not be on your side.\n\n"
        "_Rules, roles and scoring follow in the next message. Evidence starts tomorrow._")


def _rules(s):
    pool = "\n".join(f"• *{cat}:* " + ", ".join(ROLE[r]["name"] for r in roles) for cat, roles in POOL_ORDER)
    m = s["majority"]
    return (
        "*THE LOCK-IN — RULES, ROLES & SCORING*\n\n"
        f"*ROLES:* Every investigator holds a private role. Not every role is in every game. The pool: the Killer, plus\n{pool}\n\n"
        "*HOW THE NIGHT WORKS (60 seconds):* Door 1 logs every phone tap, but two people can slip through on one tap, so the log can be wrong. "
        "Door 2 needs two PINs, or a latch that did not close. The cameras were down for twelve minutes. Everything you are shown is true unless it is labelled hearsay, an unverified tip or an addendum.\n\n"
        "*SCORING (public and fixed):*\n"
        "• Voted for the correct Killer: +2\n• Your personal secret stayed hidden: +1\n• Group majority correctly named the Killer: +1\n"
        "• You are the Killer and were not named: +3\n• You achieved your role's special objective: +2 (the Killer's: nobody works out how they got into the inner room)\n• Scenario bonus (below): +1\n""• A Killer's personal secret is their motive: it stays hidden if fewer than " + str(EXPOSURE_THRESHOLD) + " players name it.\n"
        f"A secret counts as exposed when {EXPOSURE_THRESHOLD}+ other players correctly name it. Majority = {m} of {s['voters']} votes.\n"
        f"The Archivist scores for their hidden agenda: +2, plus their own secret hidden +1 and the scenario bonus +1.\n\n"
        f"*SCENARIO BONUS:* {s['bonus']['text']}\n\n"
        "*RULES:*\n"
        f"1. Your *Smart-Lock ID (`#1`–`#{s['total']}`)* is private. {s['total']} IDs exist, including the Archivist's. Keep it hidden, bluff, reveal or trade it.\n"
        "2. No dossier screenshots. Everyone has secrets; nobody is told who to accuse.\n"
        f"3. *Office hours:* 12:00–13:00 on Days 2–4. Up to {OFFICE_HOURS_QUESTIONS} questions each per day to the Archivist, who may lie, dodge or refuse. A refusal still counts.\n"
        "4. *Abilities:* some roles have private abilities listed in their dossier, usable from Day 2. DM the Archivist to use one.\n"
        "5. *No eliminations.* Pressure comes from two public moments: the Top Suspects Declaration (Day 3) and the Evidence Challenge (Day 4).")


def _final_call(s):
    return ("*DAY 5 — FINAL ALIGNMENT*\n\nNo new evidence unless the Archivist chooses to share some. Debate openly today. "
            "Submit your final answer to the game master by *20:30*:\n"
            "1. *VOTE:* who is the Killer?\n2. *SECRETS:* any player's personal secret you can correctly name (name + secret)\n"
            "3. *SCENARIO BONUS:* your answer, if you have one\n4. *EVIDENCE:* whose Wi-Fi gap, coaster and glove finger, if you know\n"
            "5. *INFLUENCED BY:* any rumour or planted item that swayed you (optional)\n"
            "6. *ROLE EXTRAS:* Double-Dealer: A or B. Lookout: PRIVATE or SHARED.\n\n_Full reveal and scores at 21:00._")


def get_public_drops(start_date, s):
    d = [(start_date + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(5)]
    q = OFFICE_HOURS_QUESTIONS
    arch = s["archivist"]["name"]
    drops = [
        {"id": "pub_d1_0930_briefing", "send_at": f"{d[0]} 09:30", "target_type": "group", "message": _case_open(s)},
        {"id": "pub_d1_0931_rules", "send_at": f"{d[0]} 09:31", "target_type": "group", "message": _rules(s)},
    ]
    for it in s["evidence"]:
        drops.append({"id": f"pub_d{it['day']}_{it['hour'].replace(':', '')}_{it['key']}", "send_at": f"{d[it['day'] - 1]} {it['hour']}",
                      "target_type": "group", "message": it["text"], "evidence_no": it["no"]})
    for i in (1, 2, 3):
        drops.append({"id": f"pub_d{i + 1}_0900_abilities", "send_at": f"{d[i]} 09:00", "target_type": "group", "message":
                      "*ABILITIES REFRESHED*\n\nDaily abilities are ready. Once-per-game abilities stay spent until the end. DM the Archivist to use them (lock: Day 5, 20:30)."})
        drops.append({"id": f"pub_d{i + 1}_1200_office_open", "send_at": f"{d[i]} 12:00", "target_type": "group", "message":
                      f"*ARCHIVIST OFFICE HOURS — OPEN*\n\n{arch} will take questions in DMs until 13:00. Limit: {q} each. Answers are testimony, not evidence."})
        drops.append({"id": f"pub_d{i + 1}_1300_office_close", "send_at": f"{d[i]} 13:00", "target_type": "group", "message":
                      "*ARCHIVIST OFFICE HOURS — CLOSED*\n\nThe Archivist's door is shut until tomorrow."})
    Q = {2: ["Who really went below, and who only looks like they did?", "How did someone reach the inner room?", "Who benefits from the cameras going down?"],
         3: ["Whose phone left the Wi-Fi, and why?", "Whose coaster is it: a clue or a decoy?", "Who would you name today, and why?"],
         4: ["Which piece of evidence was placed to mislead you?", "What would someone kill to keep secret?", "Whose story has changed since Day 1?"]}
    for day in (2, 3, 4):
        lines = "\n".join(f"• {it['summary']}" for it in s["evidence"] if it["day"] <= day)
        drops.append({"id": f"pub_d{day}_2100_board", "send_at": f"{d[day - 1]} 21:00", "target_type": "group", "message":
                      f"*CASE BOARD — END OF DAY {day}*\n\n*WHAT WE KNOW*\n{lines}\n\n*OPEN QUESTIONS*\n" + "\n".join(f"• {x}" for x in Q[day]) +
                      "\n\n_Everything above is public. Private information is yours to share or hide._"})
    drops += [
        {"id": "pub_d3_1700_suspects_open", "send_at": f"{d[2]} 17:00", "target_type": "group", "message":
         "*DAY 3 — TOP SUSPECTS DECLARATION*\n\nThe evidence so far contradicts some early theories. Before *20:30*, every investigator must post their *top two suspects* in this chat. "
         "Names are recorded. Nobody is eliminated. Your names will be shown again on Day 5."},
        {"id": "pub_d3_2030_suspects_recap", "send_at": f"{d[2]} 20:30", "target_type": "group", "dynamic": "suspects_recap", "message": "(filled at send time)"},
        {"id": "pub_d4_1700_challenge_open", "send_at": f"{d[3]} 17:00", "target_type": "group", "dynamic": "challenge_open", "message": "(filled at send time)"},
        {"id": "pub_d4_2030_challenge_result", "send_at": f"{d[3]} 20:30", "target_type": "group", "dynamic": "challenge_result", "message": "(filled at send time)"},
        {"id": "pub_d5_0930_final_call", "send_at": f"{d[4]} 09:30", "target_type": "group", "message": _final_call(s)},
    ]
    for dd in drops:
        if not dd.get("dynamic"):
            dd["message"] = sk(dd["message"], s)
    return drops


INTEL_SLOTS = [(1, 13, 0), (1, 16, 30), (2, 12, 30), (2, 15, 45), (3, 10, 0), (3, 12, 15), (3, 14, 30), (3, 16, 0), (3, 18, 0)]


def merge_schedule(start_date_str=None, scenario_path="scenario.json", packets_path="game_packets.json",
                   intel_path="private_intel_drops.json", out_path="master_schedule.json"):
    start = datetime.strptime(start_date_str or START_DATE, "%Y-%m-%d")
    s = json.loads(Path(scenario_path).read_text(encoding="utf-8"))
    schedule = get_public_drops(start, s)
    packets = [p for p in json.loads(Path(packets_path).read_text(encoding="utf-8")) if not p.get("is_archivist")]
    base = start.replace(hour=9, minute=33)
    for i, pkt in enumerate(packets):
        slug = pkt["player_name"].lower().replace(" ", "_")
        schedule.append({"id": f"priv_dossier_{slug}", "send_at": (base + timedelta(seconds=i * 35)).strftime("%Y-%m-%d %H:%M"),
                         "target_type": "dm", "recipient_name": pkt["player_name"], "phone": pkt["phone"], "message": pkt["dossier"]})
    ip = Path(intel_path)
    if ip.exists():
        for i, item in enumerate(json.loads(ip.read_text(encoding="utf-8"))):
            day, hh, mm = INTEL_SLOTS[i % len(INTEL_SLOTS)]
            slot = start + timedelta(days=day, hours=hh, minutes=mm + (i // len(INTEL_SLOTS)) * 7)
            name = item.get("recipient_name", "player")
            schedule.append({"id": f"priv_intel_{i + 1}_{name.lower().replace(' ', '_')}", "send_at": slot.strftime("%Y-%m-%d %H:%M"),
                             "target_type": "dm", "recipient_name": name, "phone": item.get("recipient_phone", ""), "message": item["message"]})
    schedule.sort(key=lambda e: e["send_at"])
    Path(out_path).write_text(json.dumps(schedule, indent=2), encoding="utf-8")
    print(f"Merged {len(schedule)} scheduled items into {out_path}.")
    return schedule


if __name__ == "__main__":
    merge_schedule()
