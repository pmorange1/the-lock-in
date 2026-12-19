"""Extra evidence drawn from rotating pools, so no two runs stack the same clues.

Every item restates or supports a fact the engine already treats as true
(the 23:05-23:17 blackout, the 23:14 Door 2 event, the 23:12 call, the
22:55 envelope swap). None of them names the Killer, and none adds a
timeline the existing evidence does not already support.
"""
import random
import re

from evidence import WIFI_WINDOWS, below_at

SLOTS = [(2, "11:00"), (2, "16:30"), (3, "11:00"), (3, "18:00"), (4, "11:30"), (4, "16:00")]
PICK = 3


def _head(title):
    """Uppercase the headline but keep <<tokens>> intact, using the |upper filter."""
    parts = re.split(r"<<(\w+)>>", title)
    return "".join(f"<<{p}|upper>>" if i % 2 else p.upper() for i, p in enumerate(parts))


def _item(key, pool, title, body, summary, truth, rel="reliable"):
    return dict(key=key, pool=pool, title=title, text=f"*EVIDENCE \u2014 {_head(title)}*\n\n{body}",
                summary=summary, reliability=rel, truth=truth)


def _motion(s):
    return _item("motion", "digital", "Door 2 motion sensor",
                 "The motion sensor by Door 2 logged movement at `23:14` for about 40 seconds. It does not record who.",
                 "Something moved by Door 2 at 23:14.",
                 "Matches the 23:14 Door 2 event. It identifies no one.")


def _power(s):
    # With a Router in play the outage was a router reset, not a power cut (see the Door 2 blackout item).
    cause = "dropped off the network" if "router" in s["ids"] else "lost power"
    return _item("campower", "digital", "Security system log",
                 f"The <<camera>> unit {cause} at `23:05` and came back at `23:17`. There is no footage for the gap.",
                 "The <<camera>> was off from 23:05 to 23:17.",
                 "Confirms the blackout window.")


def _call(s):
    return _item("calllog", "digital", "Call log",
                 "<<victim>>'s phone shows a call that ended at `23:12`. The other party is withheld.",
                 "<<victim>>'s last call ended at 23:12.",
                 "Matches the call time in the Wi-Fi logs. The other party is unknown.")


def _bar(s):
    herring = (s.get("red_herring") or {}).get("role")  # never hand the decoy a free alibi
    pool = [r for r in s["ids"]
            if r not in ("killer", s["archivist"]["role"], herring) and r not in WIFI_WINDOWS
            and r not in below_at(s, "23:12")]
    if not pool:
        return None
    r = random.Random(repr(sorted(s["ids"].items()))).choice(sorted(pool))
    who = str(s["ids"][r])
    return _item("bartab", "digital", "Drinks tablet",
                 f"The house drinks tablet logged an order from *{who}* at `23:12`, entered upstairs.",
                 f"{who} placed an order upstairs at 23:12.",
                 f"{who} was upstairs at 23:12, so they were not below then.")


def _photos(s):
    if "kitty_thief" not in s["ids"]:
        return None
    # The swap left the envelope just as full (it was stuffed with newspaper), so the tell is the seal, not the size.
    return _item("giftphotos", "physical", "Photos of the <<cash_label>>",
                 "Two photos in the shared album show the <<cash_label>>. At `22:41` its flap is sealed with a sticker. "
                 "At `23:20` the sticker is gone and the flap is tucked in by hand. Nothing in the album falls in between.",
                 "The envelope was resealed by hand some time between 22:41 and 23:20.",
                 "The 22:55 swap falls inside that gap.")


def add_pool_items(s, items):
    rng = random.Random(repr((sorted(s["ids"].items()), s["motive"]["short"], s["variants"])))
    cands = [i for i in (b(s) for b in (_motion, _power, _call, _bar, _photos)) if i]
    chosen = rng.sample(cands, min(PICK, len(cands)))
    for it, (day, hour) in zip(chosen, rng.sample(SLOTS, len(chosen))):
        it["day"], it["hour"] = day, hour
    items = items + chosen
    items.sort(key=lambda it: (it["day"], it["hour"]))
    for k, it in enumerate([i for i in items if i["day"] <= 4], 1):
        it["no"] = k
    return items
