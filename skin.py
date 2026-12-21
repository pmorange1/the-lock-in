"""Case packs: every story-specific word in the game text is a <<token>> filled from cases/<id>.json."""
import json
import re
from pathlib import Path

from variations import shift_text

CASE_DIR = Path(__file__).parent / "cases"
TOKEN = re.compile(r"<<([a-z_0-9]+)(?:\|(cap|upper))?>>")
# Player-written text (rumours) is wrapped in these markers so it is never token-filled or clock-shifted.
VERB_OPEN, VERB_CLOSE = "\x02", "\x03"
VERBATIM = re.compile("\x02(.*?)\x03", re.S)


def verbatim(text):
    return f"{VERB_OPEN}{text.replace(VERB_OPEN, '').replace(VERB_CLOSE, '')}{VERB_CLOSE}"


FIRST_CASE = "wedding"  # the recommended first case pack: listed first and used when none is chosen


def list_cases():
    """Case ids, the recommended first pack first, then the rest alphabetically."""
    ids = sorted(p.stem for p in CASE_DIR.glob("*.json") if not p.stem.startswith("_"))
    return sorted(ids, key=lambda c: c != FIRST_CASE)


def load_case(case_id):
    path = CASE_DIR / f"{case_id}.json"
    if not path.exists():
        raise ValueError(f"Unknown case {case_id!r}. Available: {', '.join(list_cases())}")
    case = json.loads(path.read_text(encoding="utf-8"))
    case["id"] = case_id
    return case


def skin(text, case):
    """Fill <<tokens>> (values may contain tokens), then move night times onto this game's clock.
    `case` is a case dict or its tokens dict."""
    kept = []

    def keep(m):
        kept.append(m.group(1))
        return f"\x02{len(kept) - 1}\x03"

    text = VERBATIM.sub(keep, text)
    tokens = case.get("tokens", case)
    # Games saved before PINs were randomised used 419 and 882.
    tokens = {"pin_host_code": "419", "pin_inner_code": "882", **tokens}

    def sub(m):
        key, mod = m.group(1), m.group(2)
        if key not in tokens:
            raise KeyError(f"case is missing token <<{key}>>")
        val = tokens[key]
        if val is None:
            val = ""
        elif not isinstance(val, str):
            val = str(val)
        if mod == "cap":
            return val[:1].upper() + val[1:]
        return val.upper() if mod == "upper" else val

    for _ in range(5):
        new = TOKEN.sub(sub, text)
        if new == text:
            break
        text = new
    text = shift_text(text, case.get("clock_offset", 0))
    return VERBATIM.sub(lambda m: kept[int(m.group(1))], text)


def sk(text, s):
    return skin(text, s["case"])
