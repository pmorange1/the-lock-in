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
| `lockin/access.py` | 13 | **Working:** one deny-by-default policy shared by records, evidence and messages; the Archivist never reads correspondence |
| `lockin/evidence.py` | 7 | **Working:** originals kept with provenance, discoveries, challenges, sharing never wider than the source. A concealment delays a discovery record but never hides a House original |
| `lockin/perk_actions.py` | 11.3 | Working, but see "Perk semantics" below |
| `lockin/archive.py` | 15 | **Working:** shared story only, messages and notebooks refused, participant-only access with revocation, traceable corrections that can't touch truth, votes or outcomes, four pre-seal checks |
### Added 25–26 Dec 2026

| Module | Bible section | State |
| --- | --- | --- |
| `lockin/allocation.py` | 6 | **Working:** one Killer, other roles dealt from a shuffled deck; a role repeats only after every role is used once, and duplicates need distinct knowledge, objective and ability. No upper guest limit |
| `lockin/ability_catalogue.py`, `ability_contract.py` | 6, 11 | **Working:** one ability per role (15), checked against a fixed contract; using an ability never scores by itself |
| `lockin/personal_objectives.py` | 6.3 | **Working:** 7 ambitions × 3 variations, two milestones each; role bans (Killer never gets Conceal) and separation rules. `ambition_options(role)` is the single entry point the game builder uses |
| `lockin/achievements.py`, `achievement_events.py`, `achievement_store.py` | 12 | **Working:** append-only achievement ledger from recognised events only, stored per game |
| `lockin/game_events.py`, `game_event_store.py`, `gameplay_events.py` | 13 | **Working:** trusted, append-only gameplay events per game, with a lock file and a ban on private content in metadata |
| `lockin/evidence_store.py` | 7 | **Working:** evidence ledger saved and restored per game with provenance and discovery IDs |
| `game_builder.py` (live) | 6.3 | Now gives every guest a personal ambition at build time |

### Fixes in this pass (26 Dec 2026)

- **Game builds were failing.** The live role draw still uses roles the v2 catalogue doesn't have (Keyholder, Lock Specialist, Router, Skimmer, Record Keeper, Chaos Agent, Misinformed). The builder skipped every ambition for those roles and then stopped with "No valid personal ambition exists", so after 10 attempts no game was published. Those roles now get the full ambition list with no extra safeguard until the two role lists are merged.
- **CI no longer ran the engine self-test**, which is why the failure above went unnoticed. `selftest.py` and `case_tools.py check-all` are back in `checks.yml`.
- **Small games always got the same roles.** Allocation dealt roles in catalogue order, so every 5-guest game used Blackmailer, Protector, Witness and Rumourmonger. Roles are now drawn at random.

### Added 30 Dec 2026: PR #7 corrections closed and first game-scoped stores

PR #7 correction checklist (Technical Implementation Plan v1.1 update):

| Priority | Item | State |
| --- | --- | --- |
| P0 | Rejoining a group restores old messages | Fixed earlier (latest membership only); now also tested through the saved store |
| P0 | Ballot writable after unseal | Fixed earlier; the saved ballot also refuses a second unseal |
| P0 | Low quorum counted as a Killer win | Fixed earlier; `inconclusive` never sets `killer_role_victory` (tested in memory and saved) |
| P0 | Direct message after the other person left | Fixed earlier; closes for both (tested in memory and saved) |
| P1 | Archivist view of consequential records | Archivist reads the consequential record through `consequence_store`, never messages or notebooks, and cannot create player records |
| P1 | 14 vs 15 roles | Resolved in code by the Mediator. **The Game Bible role table still lists 14 and needs the Mediator added** |
| P1 | Duplicate-role safeguards | Done in `allocation.py` / `roles.validate_allocation` |
| P1 | Perk effects not connected | **Fixed.** `perk_actions.py` now follows the Bible 11.3 table (see below) |
| P1 | Motive was any string | **Fixed.** `lockin/motive_catalogue.py` (version 1): 11 motives, allowed wording variants, deterministic matching, legacy case-pack keys mapped |
| P2 | Central deny-by-default authorisation | `lockin/membership.py` for every saved v2 store |
| P2 | Records only in process memory | Ballots, conversations and consequences are now saved per game (below) |

Perk semantics (decision taken from the Bible table):

| Perk | Effect | Counter |
| --- | --- | --- |
| Information | `receive_clue`: a prepared clue now | Challenge: `request_second_source`; the clue stays, the prepared second source goes to both guests |
| Influence | `request_investigation`: a prepared House route, released when the effect ends | Deflect: `narrow_investigation` to a prepared narrower route only |
| Discovery | `unlock_discovery`: a prepared clue, released at the next opening | Conceal: `conceal_discovery` delays it; it still arrives by game end |
| Protection | `shield`: delays a prepared House disclosure about yourself; essential murder facts refused | Expose: `expose` restores the original timing |

`due_releases(day)` is safe to repeat: nothing is released twice. A guest can't counter their own effect. The counter table is now `challenge→information, deflect→influence, conceal→discovery, expose→protection`.

Motive ballot rules: each game offers at least three catalogue motives. A guest picks one or types an answer; a typed answer counts only if it is an allowed wording of one offered motive, otherwise the ballot is refused and not locked. The ballot stores the motive key and the original answer. The true motive must be a catalogue key.

New game-scoped stores (all under `/data/games/<game_id>/`, locked per file, version 1). Nothing in the live app imports them yet:

| Module | File | Access |
| --- | --- | --- |
| `lockin/membership.py` | reads `player_assignments.json`, `game_manifest.json` | Membership from saved assignments only. Non-member, removed member and missing game give the same "Not found." Paused and withdrawn guests read only. A paused, closed or void game is read only |
| `lockin/ballot_store.py` | `final_ballot.json` | Archivist opens once and unseals once; guests lock one ballot; while sealed nobody sees another ballot (Archivist sees only the count) |
| `lockin/messaging_store.py` | `conversations.json` | Guests only; the Archivist has no route in; other people must be guests of the same game; Archivist can close all conversations without reading them |
| `lockin/consequence_store.py` | `consequences.json` | Guests act as themselves; parties must be guests of the game; reads follow the Ledger visibility rules |

New optional fields these stores read (default `active` when absent, so current games are unaffected): `status` on each assignment (`active`, `paused`, `withdrawn`, `removed`) and `lifecycle` on the manifest (`active`, `paused`, `closed`, `void`).

Tests: `tests/test_motive_catalogue.py`, `tests/test_perk_actions.py`, `tests/test_v2_stores.py` (guest vs guest, Archivist, paused, withdrawn, removed, non-member, other game).

Still open from this pass: API routes and screens for these stores; message deletion at game close (needs the retention periods, Plan 15); perk ledger storage; who is Misinformed; the Railway backup and restore test.

## Next steps (not started)

1. Phase 1 safety: Railway backup and isolated restore test; route and database inventory.
2. Storage: ~~conversations, messages, ballots, consequences~~ done 30 Dec 2026 as per-game JSON stores with membership checks; perks and API routes remain.
3. Story generator (`story_engine.py`): victim first, then gathering, guest network, murder truth, knowledge maps.
4. Evidence v2: immutable originals, provenance, two routes per essential fact.
5. Player app: four tabs (Today, Evidence, Messages, Your Dossier); Archivist app: four areas.
6. Retire PINs, room codes, magic links and access logs only after dependency scans.

## Contradictions and decisions to resolve

- **Role count:** resolved in this PR by adding the Mediator as the 15th role. The Game Bible still needs updating to list it.
- ~~**Perk semantics:**~~ resolved 30 Dec 2026 in favour of the Bible table. Previously: the Bible's perk table says Information = an extra prepared clue (countered by Challenge: ask for a second source); Influence = ask the House to investigate (Deflect narrows it); Discovery = unlock an extra clue (Conceal delays it); Protection = shield personal information from a House disclosure (Expose opens a route). `perk_actions.py` currently uses Information to file a challenge, Influence to deflect an accusation, Discovery to conceal, and Protection to expose. Decide which is right before storage is built.
- **Two role lists:** the live draw (`draw.py`, `roles.py`) and the v2 catalogue (`lockin/roles.py`) disagree on seven roles. Decide which live roles map to which v2 roles, or retire them, before the v2 draw replaces the live one.
- **Misinformed is never assigned.** v2 treats it as a hidden condition, but no code yet picks who is Misinformed or what false information they get.
- ~~**Motive list for the ballot**~~ resolved 30 Dec 2026: `lockin/motive_catalogue.py` v1, fixed list plus allowed wording variants.
- Retention periods, account deletion and the Archive, Archivist absence fallback, portrait consent, and void-game records are still open (Plan 15).
