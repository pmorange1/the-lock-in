"""Case packs: every story-specific word in the game text is a <<token>> filled from cases/<id>.json."""
import json
import re
from pathlib import Path

CASE_DIR = Path(__file__).parent / "cases"
TOKEN = re.compile(r"<<([a-z_0-9]+)(?:\|(cap|upper))?>>")


def list_cases():
    return sorted(p.stem for p in CASE_DIR.glob("*.json") if not p.stem.startswith("_"))


def load_case(case_id):
    path = CASE_DIR / f"{case_id}.json"
    if not path.exists():
        raise ValueError(f"Unknown case {case_id!r}. Available: {', '.join(list_cases())}")
    case = json.loads(path.read_text(encoding="utf-8"))
    case["id"] = case_id
    return case


def skin(text, case):
    """Fill <<tokens>> (values may contain tokens). `case` is a case dict or its tokens dict."""
    tokens = case.get("tokens", case)
    # Games saved before PINs were randomised used 419 and 882.
    tokens = {"pin_host_code": "419", "pin_inner_code": "882", **tokens}

    def sub(m):
        key, mod = m.group(1), m.group(2)
        if key not in tokens:
            raise KeyError(f"case is missing token <<{key}>>")
        val = tokens[key]
        if mod == "cap":
            return val[:1].upper() + val[1:]
        return val.upper() if mod == "upper" else val

    for _ in range(5):
        new = TOKEN.sub(sub, text)
        if new == text:
            break
        text = new
    return text


def sk(text, s):
    return skin(text, s["case"])
