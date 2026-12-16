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
        "*<<title>> — CASE OPEN*\n\n"
        "<<cold_open>>\n\n"
        "What happened\n"
        "<<venue>> is cut off by <<isolation>> from *22:00 to 01:00*. "
        "At *23:40*, *<<victim_full>>* (who held the <<pot>> <<pot_name>>) "
        f"was found poisoned in the *<<inner_full>>* — the poison was in <<his>> <<drink>>{tail}.\n\n"
        "The building\n"
        "`[<<upstairs_name>>]` ↔ *(Door 1: <<lock1>> — locks in 3 seconds, logs every phone tap)* ↔ "
        "`[<<hall_name>>]` ↔ *(Door 2: <<lock2>>)* ↔ `[<<inner_name>>]`\n\n"
        f"The Archivist\n"
        f"*{arch}* can see every private file and the true solution. Everyone knows who they are. "
        "Nobody knows what they want. Treat anything they say as *a claim, not proof*. The Archivist does not vote.\n\n"
        f"You are not the police. {WORDS[s['voters']].capitalize()} of you were there, and one of you is the Killer. "
        "You have five days. The building is locked. The evidence is incomplete. "
        "The only person who can see everything may not be on your side.\n\n"
        "_Next message: the rules in plain language. Evidence starts tomorrow._")


def _rules(s):
    pool = "\n".join(f"• *{cat}:* " + ", ".join(ROLE[r]["name"] for r in roles) for cat, roles in POOL_ORDER)
    m = s["majority"]
    return (
        "*THE LOCK-IN — HOW TO PLAY*\n\n"
        f"*Roles*\n"
        f"Everyone has a private role. Not every role appears in every game.\n"
        f"Always in the mix: the Killer, plus roles from these groups:\n{pool}\n\n"
        "*The night in 60 seconds*\n"
        "Door 1 logs every phone tap, but two people can slip through on one tap — so the log can be wrong. "
        "Door 2 needs two PINs, or a latch that did not fully close. "
        "The cameras were down for twelve minutes. "
        "What you are shown is true unless it is labelled hearsay, an unverified tip, or an addendum.\n\n"
        "*Scoring (fixed and public)*\n"
        "• Correct Killer vote: +2\n"
        "• Your personal secret stayed hidden: +1\n"
        "• Group majority named the right Killer: +1\n"
        "• You are the Killer and were not named: +3\n"
        "• You hit your role’s special goal: +2 "
        "(for the Killer: nobody works out how they got into the inner room)\n"
        "• Scenario bonus (below): +1\n"
        f"A secret counts as exposed when {EXPOSURE_THRESHOLD}+ other players correctly name it. "
        f"Majority = {m} of {s['voters']} votes.\n"
        "The Archivist scores for their hidden agenda (+2), plus their secret staying hidden (+1) and the scenario bonus (+1).\n\n"
        f"*Scenario bonus*\n{s['bonus']['text']}\n\n"
        "*House rules*\n"
        f"1. Your *Smart-Lock ID (`#1`–`#{s['total']}`)* is private. There are {s['total']} IDs, including the Archivist’s. "
        "Hide it, bluff, reveal it, or trade it.\n"
        "2. No screenshots of dossiers. Everyone has secrets; nobody is told who to accuse.\n"
        f"3. *Office hours:* 12:00–13:00 on Days 2–4. Up to {OFFICE_HOURS_QUESTIONS} questions each per day to the Archivist. "
        "They may lie, dodge, or refuse. A refusal still counts as a question.\n"
        "4. *Abilities:* some roles have private abilities (see your dossier), usable from Day 2. DM the Archivist to use one.\n"
        "5. *No eliminations.* Pressure comes from two public moments: "
        "Top Suspects (Day 3) and the Evidence Challenge (Day 4).")


def _final_call(s):
    return (
        "*DAY 5 — FINAL ANSWERS*\n\n"
        "No new evidence unless the Archivist chooses to share some. Talk it through today.\n\n"
        "Send your final answer to the game master by *20:30*:\n"
        "1. *VOTE:* who is the Killer?\n"
        "2. *SECRETS:* any personal secret you can correctly name (player + secret)\n"
        "3. *SCENARIO BONUS:* your answer, if you have one\n"
        "4. *EVIDENCE:* whose Wi-Fi gap, coaster, and glove print, and how the poison got into the drink, if you know\n"
        "5. *INFLUENCED BY:* any rumour or planted item that swayed you (optional)\n"
        "6. *ROLE EXTRAS:* Double-Dealer: A or B. Lookout: PRIVATE or SHARED.\n\n"
        "_Full reveal and scores at 21:00._")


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
                      "*ABILITIES READY*\n\nDaily abilities reset today. One-use abilities stay spent. To use an ability, DM the Archivist (last chance: Day 5 at 20:30)."})
        drops.append({"id": f"pub_d{i + 1}_1200_office_open", "send_at": f"{d[i]} 12:00", "target_type": "group", "message":
                      f"*OFFICE HOURS OPEN*\n\n{arch} is taking questions in DMs until 13:00. Max {q} questions each. Treat answers as claims, not proof."})
        drops.append({"id": f"pub_d{i + 1}_1300_office_close", "send_at": f"{d[i]} 13:00", "target_type": "group", "message":
                      "*OFFICE HOURS CLOSED*\n\nNo more questions until tomorrow."})
    Q = {2: ["Who really went below, and who only looks like they did?", "How did someone reach the inner room?", "Who benefits from the cameras going down?"],
         3: ["Whose phone left the Wi-Fi, and why?", "Whose coaster is it: a clue or a decoy?", "Who would you name today, and why?"],
         4: ["Which piece of evidence was placed to mislead you?", "What would someone kill to keep secret?", "Whose story has changed since Day 1?"]}
    for day in (2, 3, 4):
        lines = "\n".join(f"• {it['summary']}" for it in s["evidence"] if it["day"] <= day)
        drops.append({"id": f"pub_d{day}_2100_board", "send_at": f"{d[day - 1]} 21:00", "target_type": "group", "message":
                      f"*CASE BOARD — END OF DAY {day}*\n\n*WHAT WE KNOW*\n{lines}\n\n*OPEN QUESTIONS*\n" + "\n".join(f"• {x}" for x in Q[day]) +
                      "\n\n_This board is public. Keep private clues private unless you choose to share them._"})
    drops += [
        {"id": "pub_d3_1700_suspects_open", "send_at": f"{d[2]} 17:00", "target_type": "group", "message":
         "*DAY 3 — NAME YOUR TOP TWO SUSPECTS*\n\nBefore *20:30*, everyone posts their *top two suspects* in this chat. "
         "Names are saved. Nobody is out. We will revisit these names on Day 5."},
        {"id": "pub_d3_2030_suspects_recap", "send_at": f"{d[2]} 20:30", "target_type": "group", "dynamic": "suspects_recap", "message": "(filled at send time)"},
        {"id": "pub_d4_1700_challenge_open", "send_at": f"{d[3]} 17:00", "target_type": "group", "dynamic": "challenge_open", "message": "(filled at send time)"},
        {"id": "pub_d4_2030_challenge_result", "send_at": f"{d[3]} 20:30", "target_type": "group", "dynamic": "challenge_result", "message": "(filled at send time)"},
        {"id": "pub_d5_0930_final_call", "send_at": f"{d[4]} 09:30", "target_type": "group", "message": _final_call(s)},
        {"id": "pub_d5_2030_final_vote_close", "send_at": f"{d[4]} 20:30", "target_type": "group", "dynamic": "final_vote_close", "message": "(filled at send time)"},
        {"id": "pub_d5_2100_final_reveal", "send_at": f"{d[4]} 21:00", "target_type": "group", "dynamic": "final_reveal", "message": "(filled at send time)"},
    ]
    for dd in drops:
        if not dd.get("dynamic"):
            dd["message"] = sk(dd["message"], s)
    return drops


INTEL_SLOTS = [(1, 13, 0), (1, 16, 30), (2, 12, 30), (2, 15, 45), (3, 10, 0), (3, 12, 15), (3, 14, 30), (3, 16, 0), (3, 18, 0)]



def merge_schedule(
    start_date_str=None,
    scenario_path="scenario.json",
    packets_path="game_packets.json",
    intel_path="private_intel_drops.json",
    out_path="master_schedule.json",
    assignments_path=None,
):
    start = datetime.strptime(start_date_str or START_DATE, "%Y-%m-%d")
    s = json.loads(Path(scenario_path).read_text(encoding="utf-8"))
    schedule = get_public_drops(start, s)

    account_by_name = None

    if assignments_path:
        assignments = json.loads(
            Path(assignments_path).read_text(encoding="utf-8")
        )
        account_by_name = {
            item["player_name"].strip().casefold(): str(item["account_id"])
            for item in assignments
            if not item.get("is_archivist")
        }

        if len(account_by_name) != len([
            item for item in assignments
            if not item.get("is_archivist")
        ]):
            raise ValueError("Player account assignments are not unique.")

    packets = [
        p for p in json.loads(
            Path(packets_path).read_text(encoding="utf-8")
        )
        if not p.get("is_archivist")
    ]

    base = start.replace(hour=9, minute=33)

    for i, pkt in enumerate(packets):
        slug = pkt["player_name"].lower().replace(" ", "_")
        entry = {
            "id": f"priv_dossier_{slug}",
            "send_at": (
                base + timedelta(seconds=i * 35)
            ).strftime("%Y-%m-%d %H:%M"),
            "target_type": "dm",
            "recipient_name": pkt["player_name"],
            "phone": pkt["phone"],
            "message": pkt["dossier"],
        }

        if account_by_name is not None:
            account_id = account_by_name.get(
                pkt["player_name"].strip().casefold()
            )
            if not account_id:
                raise ValueError("A dossier recipient has no account assignment.")
            entry["account_id"] = account_id

        schedule.append(entry)

    ip = Path(intel_path)

    if ip.exists():
        for i, item in enumerate(
            json.loads(ip.read_text(encoding="utf-8"))
        ):
            day, hh, mm = INTEL_SLOTS[i % len(INTEL_SLOTS)]
            slot = start + timedelta(
                days=day,
                hours=hh,
                minutes=mm + (i // len(INTEL_SLOTS)) * 7,
            )
            name = item.get("recipient_name", "player")

            entry = {
                "id": f"priv_intel_{i + 1}_{name.lower().replace(' ', '_')}",
                "send_at": slot.strftime("%Y-%m-%d %H:%M"),
                "target_type": "dm",
                "recipient_name": name,
                "phone": item.get("recipient_phone", ""),
                "message": item["message"],
            }

            if account_by_name is not None:
                account_id = account_by_name.get(name.strip().casefold())
                if not account_id:
                    raise ValueError("A private intelligence recipient has no account assignment.")
                entry["account_id"] = account_id

            schedule.append(entry)

    schedule.sort(key=lambda e: e["send_at"])
    Path(out_path).write_text(json.dumps(schedule, indent=2), encoding="utf-8")
    print(f"Merged {len(schedule)} scheduled items into {out_path}.")
    return schedule



if __name__ == "__main__":
    merge_schedule()
