"""The role draw engine: player-count table (design lock section 7) plus anti-combination filters."""
from roles import ACCESS, ELIGIBLE_ARCHIVIST, FINANCIAL, INFO, NOISE, WILD

TABLE = {  # (min, max) per category; the Killer is always 1 and is not listed
    5: dict(access=(2, 2), financial=(1, 1), information=(1, 1), wildcard=(0, 1)),
    6: dict(access=(2, 3), financial=(1, 2), information=(1, 2), wildcard=(0, 2)),
    7: dict(access=(3, 3), financial=(2, 2), information=(1, 2), wildcard=(1, 2)),
    8: dict(access=(3, 3), financial=(2, 2), information=(2, 2), wildcard=(1, 2)),
}
CATS = (("access", ACCESS), ("financial", FINANCIAL), ("information", INFO), ("wildcard", WILD))
OWNERS = {"lock_specialist", "router", "kitty_thief", "skimmer"}   # roles that can own a public tell besides the Killer


def compositions(total):
    """All (access, financial, information, wildcard) counts that fill every seat but the Killer's.
    One role per seat means the table minimums can exceed the seats at 7-8 players; the access
    minimum is relaxed first, then wildcard, information, financial."""
    b = {k: list(v) for k, v in TABLE[total].items()}
    seats = total - 1
    for _ in range(8):
        out = [(a, f, i, w) for a in range(b["access"][0], b["access"][1] + 1)
               for f in range(b["financial"][0], b["financial"][1] + 1)
               for i in range(b["information"][0], b["information"][1] + 1)
               for w in range(b["wildcard"][0], b["wildcard"][1] + 1) if a + f + i + w == seats]
        if out:
            return out
        for k, floor in (("access", 2), ("wildcard", 0), ("information", 1), ("financial", 1)):
            if b[k][0] > floor:
                b[k][0] -= 1
                break
    raise ValueError(f"no role composition for {total} players")


def _pick(rng, pool, k, must):
    must = [m for m in must if m in pool]
    if len(must) > k:
        return None
    return must + rng.sample([p for p in pool if p not in must], k - len(must))


def filters_ok(roles, total):
    r = set(roles)
    return (len(r & NOISE) <= 2                                   # at most two noise roles
            and not ("double_dealer" in r and "chaos_agent" in r and total <= 6)
            and ("keyholder" in r or "lock_specialist" in r)      # consistency: someone can open the inner door
            and "killer" in r and bool(r & OWNERS) and bool(r & ELIGIBLE_ARCHIVIST))


def draw_roles(total, rng, require=()):
    """Return the roles in play: the Killer plus total-1 others (one of them is held by the Archivist).
    Raises ValueError if the required roles cannot fit this player count."""
    for _ in range(3000):
        comp = rng.choice(compositions(total))
        pools = [(pool, k) for (_, pool), k in zip(CATS, comp)]
        picked = []
        for (pool, k) in pools:
            got = _pick(rng, pool, k, [m for m in require if m in pool])
            if got is None:
                break
            picked += got
        else:
            roles = ["killer"] + picked
            if filters_ok(roles, total):
                return roles
    raise ValueError(f"cannot satisfy {list(require)} with {total} players")
