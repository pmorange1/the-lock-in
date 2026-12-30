
"""Versioned motive catalogue and answer matching for the final ballot.

Plan section 15 / PR #7 correction P1: the ballot must not accept any string.
Each game offers a fixed list of motives taken from this catalogue. A guest
either picks an option or types an answer; a typed answer counts only when it
matches one allowed wording for exactly one offered motive. Matching is
deterministic: the same answer always gives the same result.
"""

import re
import unicodedata

CATALOGUE_VERSION = 1

# key: (ballot label, allowed wording variants)
MOTIVES = {
    "financial_gain": (
        "Money or financial gain",
        ("money", "greed", "financial gain", "debt", "debts", "insurance",
         "insurance payout", "financial", "profit"),
    ),
    "inheritance": (
        "An inheritance",
        ("inheritance", "will", "estate", "inherit", "change will",
         "changed will", "legacy"),
    ),
    "exposure": (
        "Keeping a secret from being exposed",
        ("secret", "exposure", "keep secret", "keeping secret",
         "cover up", "cover-up", "silence", "silence them", "hide secret"),
    ),
    "blackmail": (
        "Escaping blackmail",
        ("blackmail", "being blackmailed", "escape blackmail",
         "end blackmail", "stop blackmail"),
    ),
    "revenge": (
        "Revenge for an old wrong",
        ("revenge", "vengeance", "payback", "old wrong", "grief",
         "retribution"),
    ),
    "jealousy": (
        "Jealousy",
        ("jealousy", "jealous", "envy", "envious", "love triangle"),
    ),
    "betrayal": (
        "Retaliation for a betrayal",
        ("betrayal", "betrayed", "broken trust", "retaliation"),
    ),
    "ambition": (
        "Ambition or stolen credit",
        ("ambition", "career", "stolen credit", "credit", "promotion",
         "power", "status"),
    ),
    "humiliation": (
        "Preventing a humiliation",
        ("humiliation", "shame", "embarrassment", "public humiliation",
         "recording"),
    ),
    "protect_another": (
        "Protecting someone else",
        ("protect someone", "protecting someone", "protect family",
         "protecting family", "protect child", "protection"),
    ),
    "stop_plan": (
        "Stopping the victim's plan",
        ("stop plan", "stop announcement", "prevent announcement",
         "announcement", "victim plan", "stop victim plan"),
    ),
}

# Motive keys used by the live case packs (motives.py) mapped to the catalogue.
LEGACY_MOTIVES = {
    "affair": "exposure",
    "credit": "ambition",
    "grief": "revenge",
    "humiliation": "humiliation",
    "betrayal": "betrayal",
}

MIN_BALLOT_OPTIONS = 3
_FILLER = {"the", "a", "an", "to", "for", "of", "his", "her", "their", "victims"}


class MotiveError(ValueError):
    pass


def normalise(text):
    """Lowercase, strip accents and punctuation, drop filler words."""
    if not isinstance(text, str):
        return ""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    words = re.sub(r"[^a-z0-9]+", " ", text.lower()).split()
    return " ".join(word for word in words if word not in _FILLER)


def _build_index():
    index = {}
    for key, (label, variants) in MOTIVES.items():
        for wording in (key.replace("_", " "), label) + variants:
            form = normalise(wording)
            owner = index.setdefault(form, key)
            if owner != key:
                raise MotiveError(
                    f"Wording '{wording}' is claimed by {owner} and {key}."
                )
    return index


_INDEX = _build_index()


def canonical(motive):
    """Return the catalogue key for a key, legacy key or allowed wording."""
    if motive in MOTIVES:
        return motive
    if motive in LEGACY_MOTIVES:
        return LEGACY_MOTIVES[motive]
    return _INDEX.get(normalise(motive))


def ballot_options(keys):
    """Validate one game's offered motives and return them for the ballot."""
    keys = list(keys)
    if len(keys) != len(set(keys)):
        raise MotiveError("Each motive may be offered only once.")
    unknown = [key for key in keys if key not in MOTIVES]
    if unknown:
        raise MotiveError(f"Unknown motives: {', '.join(unknown)}.")
    if len(keys) < MIN_BALLOT_OPTIONS:
        raise MotiveError(
            f"Offer at least {MIN_BALLOT_OPTIONS} motives so motive alone "
            "does not give the answer away."
        )
    return [dict(key=key, label=MOTIVES[key][0]) for key in keys]


def match_answer(answer, offered):
    """Match a ballot answer against this game's offered motive keys.

    Returns the motive key, or None when the answer matches nothing offered.
    """
    key = canonical(answer)
    return key if key in set(offered) else None
