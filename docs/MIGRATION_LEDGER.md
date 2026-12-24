# Migration ledger

Tracks the move to the Game Bible v1.1, Design Standard v1.1 and Technical
Implementation Plan v1.0. One row per change. Nothing here is merged or deployed
without the owner's approval.

## Phase 1: protect and prepare (verified 24 Dec 2026)

| Check | Result |
| --- | --- |
| Repository | `pmorange1/the-lock-in`, default branch `main` (the plan's "not found" worry is resolved) |
| `main` at time of check | `dbad3f4` (Add account token validation in app.js) |
| Open PRs | #5 and #6 (both draft; challenges and rotating clues). The plan says neither merges as-is. |
| Files on `main` | 114 files, 46 top-level Python modules |
| Railway deploy commit | Not checked in this pass |
| Backup and restore test of `/data` | **Not done.** Needs Railway access; must happen before any data change |
| Database and route inventory | Not done in this pass |

## Phase 2–7 skeleton: `lockin/` package (this PR)

New code built next to the live game. The live app does not import it, so nothing
players see changes. Every module is pure Python with tests in
`tests/test_lockin_core.py`, run by CI.

| Module | Bible section | State |
| --- | --- | --- |
| `lockin/scenarios.py` | 4, 5 | The five foundations, generation order, 10-attempt cap. Data only |
| `lockin/roles.py` | 6 | Role catalogue, public guide, allocation checks (5–10 guests, one Killer, Misinformed hidden, Archivist outside the draw) |
| `lockin/outcomes.py` | 12 | **Working:** locked Killer+motive ballot, quorum 3, strict majority of valid votes, partial recognition, tie, inconclusive, Killer role victory, 2/1/0 objectives |
| `lockin/relationships.py` | 10.1 | **Working:** Trust/Strained/Broken per person, meaningful events only, recovery needs recognition, append-only history |
| `lockin/consequences.py` | 10.2–10.3 | **Working:** mutual commitments, renegotiation, breach only if formal, accusations with reply and no repeats without new support, disclosures with corrections kept alongside the original, visibility |
| `lockin/perks.py` | 11.3 | **Working:** one unused perk, single use, durations, counters that can't be countered, all expire at game end |
| `lockin/messaging.py` | 7.5, 10.4, 13 | **Working (in memory):** direct and group, all-member approval, no pre-join history, rejoin restores nothing, block, Archivist has no access, close at game end |
| `lockin/schedule.py` | 8 | **Working:** Europe/London 09:00/12:00/21:00, day themes, release log that never repeats and does nothing while paused |

## Next steps (not started)

1. Phase 1 safety: Railway backup and isolated restore test; route and database inventory.
2. Storage: SQLite tables for conversations, messages, ballots, consequences and perks in `account_store.py`, each checked against the account and game membership.
3. Story generator (`story_engine.py`): victim first, then gathering, guest network, murder truth, knowledge maps.
4. Evidence v2: immutable originals, provenance, two routes per essential fact.
5. Player app: four tabs (Today, Evidence, Messages, Your Dossier); Archivist app: four areas.
6. Retire PINs, room codes, magic links and access logs only after dependency scans.

## Contradictions and decisions to resolve

- **Role count:** Game Bible 6 says "15 guest roles plus a hidden Misinformed condition", but its catalogue lists 14 roles besides Misinformed. A test is marked as an expected failure until the 15th role is named, or the count corrected.
- **Motive list for the ballot** (Plan 15): the ballot takes a motive key; the list of motives and how answers are matched aren't decided yet.
- Retention periods, account deletion and the Archive, Archivist absence fallback, portrait consent, and void-game records are still open (Plan 15).
