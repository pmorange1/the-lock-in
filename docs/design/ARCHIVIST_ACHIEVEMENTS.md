# Archivist actions, achievements and scoring

Status: **implemented on `v2-foundation`, not deployed.** Items marked
**PROVISIONAL** are proposals that need the owner's decision before they
count in a real game.

Code: `lockin/archivist_effects.py` (what each action does),
`lockin/archivist_scoring.py` (the six points), tests in
`tests/test_archivist_effects.py`.

## How an action now works

1. The Archivist picks an action and its details (record, guest, notice…)
   on the GM screen. The server checks them **before** any resource is
   spent; a bad request costs nothing.
2. The action is reserved. It can be changed (`PATCH …/plan`) or cancelled
   until it takes effect.
3. It takes effect either when the Archivist presses **Make effective now**,
   or at its scheduled time, run by the background worker every 30 seconds
   (no one needs to be online).
4. The effect happens once. It cannot be undone afterwards.
5. If delivery fails for a technical reason, the action is logged as a
   technical failure and its resources are refunded. Technical failures never
   count for or against the Archivist's score.

Requests with no `params` still make a plain resource reservation with no
effect, so older clients keep working.

## What each of the 13 actions does

| Action | Effect | Counterplay / limit |
|---|---|---|
| Information release | Sends one prepared House record, word for word, to the House or privately to one guest | Only records with a House route; never solution records |
| Accelerated release | Publishes an unreleased prepared record to the House now | Must not already be published |
| Publish evidence | Publishes a prepared record to the House | As above |
| Highlight evidence | House announcement drawing attention to a published record | Published records only |
| Connect evidence | House places two published records side by side, with **no claim** about the link | Each pair once |
| Procedural announcement | Posts one of four fixed House notices (rules, deadlines, correction, ballot) | Fixed wording; House never improvises rules |
| Information announcement | Restates a published record to the House | Published records only |
| Standard challenge | Opens a public optional opportunity (open question, evidence review) | Anyone may decline, no penalty |
| Special challenge | Personal trial (reward: one prepared record) or formal hearing for one guest | Guest may decline; no confession required |
| Major complication | *Contested record* (cleared by any guest citing a second record) or *split release* (one record to two guests) | Stated on creation; closes after 24 h |
| Major intervention | Restore a guest's access after a verified failure, or extend an open opportunity by 12 h | Never touches votes, scores or truth |
| Structured interaction | Creates a formal offer to one guest (existing offer store) | Guest accepts or declines |
| Insight | Private summary for the Archivist from public records only (what's unreleased, never highlighted, still open) | Never reads private messages or sealed ballots |

Guests see open House opportunities at
`GET /api/account/games/{id}/house-opportunities` and respond at
`POST …/house-opportunities/{opportunity_id}/respond`. Personal ones are
only shown to their guest; nobody sees who else responded.

## The six points

All checks run fresh from server records each time; nothing is ticked by hand.

### Agenda (2) — only the assigned agenda is scored

| Agenda | Point 1 | Point 2 |
|---|---|---|
| Loyal | Fair access restored (agenda event `fair_access_restoration`) | A timely intervention, or a correction notice, resolved a procedural problem |
| Corrupt | A record the Archivist chose to release was both highlighted and connected | A guest voluntarily honoured an accepted formal offer (`archivist_commitment_secured`) |
| Chaotic | Final vote divided: 3+ valid ballots, 3+ different accused, no majority on the Killer | At least two different kinds of opportunity/complication took effect |
| Self-interested | At game close, no trusted `disclosure` event about `archivist_stake` exists | A guest voluntarily accepted a formal offer |
| Vengeful | The House solved the case (Killer and motive) | A formal hearing was opened and completed (answered, declined or expired) |

### Strategic judgement (2) — **PROVISIONAL**

1. **Relevant release** — a record the Archivist released was later used by a
   guest in an evidence challenge or discovery event.
2. **Disciplined play** — at least 3 effective actions over at least 2 days,
   with no strategic failures.

### Consequence management (2) — **PROVISIONAL**

1. **Complications settled** — at least one complication, and all were
   settled before the final ballot opened.
2. **Offers concluded** — at least one personal challenge or hearing, and all
   reached a result before the final ballot opened.

## Decisions needed from the owner

1. **Agenda wording in the game builder disagrees with the design docs.**
   `game_builder.ARCHIVIST_AGENDAS` says Corrupt = "prevent the guests from
   reaching the correct solution" and Loyal = "guide guests to the correct
   solution". The Role & Ability Specification (§20) says Corrupt = use
   authority for personal advantage, Loyal = protect fair access. Scoring
   follows the specification. The builder text (shown in the Archivist's file)
   has **not** been changed. Which is right?
2. **Self-interested and Vengeful need a scenario stake / grievance** written
   before the game (§20.4). Nothing in case generation creates one yet, so
   "stake protected" relies on a `disclosure` event tagged `archivist_stake`
   that no guest flow produces today.
3. **Strategic judgement and consequence management criteria** above are
   proposals. "Disciplined play" has an activity threshold, which the scoring
   spec warns against; a replacement idea is welcome.
4. **Chaotic point 1 rewards an unsolved case** and Vengeful point 1 rewards a
   solved one. That is intended (they pull against each other) but means the
   final vote decides one Archivist point.
5. **Complication catalogue is small** (two). More can be added to
   `COMPLICATIONS` once their counterplay is agreed.
6. The old score screen still asks the GM to tick "The Archivist's own secret
   stayed undisclosed". It should be replaced by the automatic check once
   decision 2 is settled.
