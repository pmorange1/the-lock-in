"""Day 3 Top Suspects Declaration and Day 4 Evidence Challenge (design lock section 5).

  python soft_pressure.py suspects "Name" "Suspect A" "Suspect B"
  python soft_pressure.py challenge "Name" 4
  python soft_pressure.py evidence                 numbered evidence list (incl. planted items)
  python soft_pressure.py recap suspects|challenge
"""
import json
import sys
from collections import Counter
from pathlib import Path

from abilities import planted_items
from skin import sk

STATE = Path("soft_pressure.json")


def _s():
    return json.loads(Path("scenario.json").read_text(encoding="utf-8"))


def _load():
    base = {"suspects": {}, "challenge": {}, "locks": {"suspects": False, "challenge": False}, "commitments": {}}
    if not STATE.exists():
        return base
    data = json.loads(STATE.read_text(encoding="utf-8"))
    for k, v in base.items():
        data.setdefault(k, v)
    return data


def evidence_list(s):
    items = [(it["no"], it["title"]) for it in s["evidence"] if it["day"] <= 4]
    n = max([no for no, _ in items] + [0])
    for k, p in enumerate(planted_items(), 1):
        items.append((n + k, "Evidence addendum (" + p["item"] + " at " + p["id"] + ")"))
    return items


def humans(s):
    return [p["name"] for r, p in s["players"].items() if r != s["archivist"]["role"]]


def record_suspects(s, who, a, b):
    names = [p["name"] for p in s["players"].values()]
    match = lambda x: next((n for n in names if n.lower() == x.lower()), None)
    w = next((n for n in humans(s) if n.lower() == who.lower()), None)
    if not w or not match(a) or not match(b) or match(a) == match(b):
        raise ValueError("Use an investigator's name, then two different player names.")
    st = _load()
    if (st.get("locks") or {}).get("suspects"):
        raise ValueError("Day 3 suspects are locked. The Archivist has sealed this round.")
    st["suspects"][w] = [match(a), match(b)]
    STATE.write_text(json.dumps(st, indent=2), encoding="utf-8")
    return f"Sealed · Day 3 suspects · {match(a)} + {match(b)}."


def record_challenge(s, who, no):
    w = next((n for n in humans(s) if n.lower() == who.lower()), None)
    if not w or int(no) not in [n for n, _ in evidence_list(s)]:
        raise ValueError("Use an investigator's name and a listed evidence number.")
    st = _load()
    if (st.get("locks") or {}).get("challenge"):
        raise ValueError("Day 4 challenge is locked. The Archivist has sealed this round.")
    st["challenge"][w] = int(no)
    STATE.write_text(json.dumps(st, indent=2), encoding="utf-8")
    return f"Sealed · Day 4 challenge · E{int(no)}."


def suspects_recap(s):
    st = _load()["suspects"]
    if not st:
        return "*TOP SUSPECTS — RECORDED*\n\nNo declarations were recorded."
    tally = Counter(n for pair in st.values() for n in pair)
    lines = [f"• {w}: {a} and {b}" for w, (a, b) in st.items()]
    top = ", ".join(f"{n} ({c})" for n, c in tally.most_common(3))
    return ("*TOP SUSPECTS — RECORDED*\n\n" + "\n".join(lines) + f"\n\n*Most named:* {top}\n\n_These are on the record. They come back on Day 5._")


def challenge_open(s):
    lst = "\n".join(f"E{n}. {t}" for n, t in evidence_list(s))
    return ("*DAY 4 — EVIDENCE CHALLENGE*\n\nOne piece of public evidence may be misleading, planted or unreliable. "
            "Vote for the *one* you trust least by DMing the game master its number before *20:30*.\n\n" + lst +
            "\n\n_The Archivist may comment but does not have to confirm or deny._")


def challenge_result(s):
    st = _load()["challenge"]
    if not st:
        return "*EVIDENCE CHALLENGE — RESULT*\n\nNo votes were recorded."
    tally = Counter(st.values())
    titles = dict(evidence_list(s))
    top = max(tally.values())
    winners = [n for n, c in tally.items() if c == top]
    lines = [f"E{n} {titles[n]}: {c} vote(s)" for n, c in tally.most_common()]
    return ("*EVIDENCE CHALLENGE — RESULT*\n\n" + "\n".join(lines) + "\n\nMost challenged: " +
            ", ".join(f"E{n}" for n in winners) + ".\n\n_Whether the group was right is revealed on Day 5._")


def final_vote_close(s):
    # Same wording the server posts automatically (scheduled_releases.py).
    return ("*FINAL VOTING CLOSED*\n\nAll final answers are now locked. "
            "The Killer and final scores will be revealed at 21:00.")


def final_reveal(s):
    # wrap_up_day5.py replaces this drop with the written reveal. If it is still
    # dynamic, the reveal has not been built yet: say so instead of crashing.
    return "*FINAL REVEAL — NOT BUILT YET*\n\nRun wrap_up_day5.py before 21:00 to write the reveal."


DYNAMIC = {"suspects_recap": suspects_recap, "challenge_open": challenge_open, "challenge_result": challenge_result,
           "final_vote_close": final_vote_close, "final_reveal": final_reveal}


def dynamic_message(kind, s):
    if kind not in DYNAMIC:
        raise ValueError(f"Unknown dynamic message type: {kind}")
    return sk(DYNAMIC[kind](s), s)


def set_moment_lock(kind: str, locked: bool) -> dict:
    if kind not in ("suspects", "challenge"):
        raise ValueError("kind must be suspects or challenge")
    st = _load()
    st.setdefault("locks", {})
    st["locks"][kind] = bool(locked)
    STATE.write_text(json.dumps(st, indent=2), encoding="utf-8")
    label = "Day 3 suspects" if kind == "suspects" else "Day 4 challenge"
    return {
        "ok": True,
        "kind": kind,
        "locked": bool(locked),
        "message": f"{label} locked." if locked else f"{label} reopened.",
    }


def moment_status(s, who: str) -> dict:
    st = _load()
    w = next((n for n in humans(s) if n.lower() == (who or "").lower()), None)
    return {
        "suspects": (st.get("suspects") or {}).get(w) if w else None,
        "challenge": (st.get("challenge") or {}).get(w) if w else None,
        "locks": st.get("locks") or {"suspects": False, "challenge": False},
        "commitments": (st.get("commitments") or {}).get(w) if w else {},
    }


def set_commitment(s, who: str, key: str, value: str) -> dict:
    """Lock a private path (lookout_path / double_dealer) once chosen."""
    w = next((n for n in humans(s) if n.lower() == (who or "").lower()), None)
    if not w:
        raise ValueError("Player not on the cast.")
    key = (key or "").strip().lower()
    value = (value or "").strip().lower()
    if key == "lookout_path" and value not in ("private", "shared"):
        raise ValueError("Lookout path must be private or shared.")
    if key == "double_dealer" and value not in ("a", "b"):
        raise ValueError("Double-Dealer choice must be A or B.")
    st = _load()
    st.setdefault("commitments", {})
    st["commitments"].setdefault(w, {})
    if key in st["commitments"][w] and st["commitments"][w][key] and st["commitments"][w].get(key + "_locked"):
        raise ValueError("That private choice is already sealed.")
    st["commitments"][w][key] = value
    st["commitments"][w][key + "_locked"] = True
    STATE.write_text(json.dumps(st, indent=2), encoding="utf-8")
    if key == "lookout_path":
        try:
            from score import ensure_sheet
            sheet = ensure_sheet(s)
            sheet.setdefault("submissions", {}).setdefault(w, {})
            sheet["submissions"][w]["lookout_path"] = value
            Path("final_sheet.json").write_text(json.dumps(sheet, indent=2), encoding="utf-8")
        except Exception:
            pass
    return {
        "ok": True,
        "player": w,
        "key": key,
        "value": value,
        "message": f"Sealed · private choice · {key} = {value}.",
    }


if __name__ == "__main__":
    a = sys.argv[1:]
    s = _s()
    try:
        if a[:1] == ["suspects"] and len(a) == 4:
            print(record_suspects(s, a[1], a[2], a[3]))
        elif a[:1] == ["challenge"] and len(a) == 3:
            print(record_challenge(s, a[1], a[2]))
        elif a[:1] == ["evidence"]:
            print("\n".join(f"E{n}. {t}" for n, t in evidence_list(s)))
        elif a[:1] == ["recap"] and len(a) == 2 and a[1] in ("suspects", "challenge"):
            print(dynamic_message("suspects_recap" if a[1] == "suspects" else "challenge_result", s))
        else:
            sys.exit(__doc__)
    except ValueError as e:
        print("Cannot record:", e)
