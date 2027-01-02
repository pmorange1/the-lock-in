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
| Self-interested | At game close the stake stayed hidden (see below) | A guest voluntarily accepted a formal offer |
| Vengeful | The House solved the case (Killer and motive) | A formal hearing for the guest named in the grievance reached a result (answered, declined or expired) |

### Stakes and grievances (set before the game)

Case generation (`lockin/archivist_stakes.py`, called from
`game_builder.build_game`) writes the agenda's setup into
`archivist_private.json` and the Archivist's master file, using the game's
seeded random generator:

- **Self-interested → a stake.** One of five foundation-specific stakes (for
  example "You signed off inflated expense claims, including your own"). The
  other four are decoys.
- **Vengeful → a grievance.** A wrongdoing by one guest, never the Killer, so
  the grievance can't double-count solving the case.

Nothing in the murder truth, evidence or guest knowledge changes.

**Stake check (automatic).** The final ballot has an optional question, "What
was the Archivist protecting?", with the five options. The guess is locked
with the ballot and stays hidden from the Archivist. The stake counts as
**disclosed** when at least 2 guests guess it correctly *and* they are more
than half of the guests who answered, so lucky guesses rarely count. A trusted
`disclosure` game event citing fact `archivist_stake` also discloses it. It is
judged once the game is closed and the ballot revealed. Games generated before
this change have no stake and can't earn the point.

### Strategic judgement (2) — **PROVISIONAL**

No check counts actions. Each needs a guest to have done something with what
the Archivist put in front of them.

1. **Relevant release** — a record the Archivist released was later used by a
   guest in an evidence challenge or discovery event.
2. **Opportunity taken up** — a guest chose to take up a House opportunity the
   Archivist opened, and no Archivist action ended as a strategic failure.
   (Replaces "Disciplined play", which needed 3+ actions over 2+ days.)

### Consequence management (2) — **PROVISIONAL**

1. **Complications settled** — guests engaged with a complication the
   Archivist created, and none was still open when the final ballot opened.
2. **Offers concluded** — a guest gave an answer (accepted or declined) to a
   personal challenge or hearing, and none was still open when the ballot
   opened. An offer that only expired doesn't count.

## Decisions settled (2 January 2027)

1. **Corrupt** uses the specification wording: "Use legitimate institutional
   authority for personal advantage, without fabricating facts or creating
   unauthorised obligations." The builder's old text ("prevent the guests from
   reaching the correct solution") is gone. Loyal's builder text was not
   changed.
2. **Stakes and grievances** are created during case generation (above).
3. **Strategic judgement and consequence management** no longer use minimum
   action counts (above). They stay provisional.
4. **The manual secret tick is gone.** On the live score screen the
   Archivist's own secret is now checked from the final ballots: players may
   name the Archivist under "Whose secrets did you uncover?", and it counts as
   exposed when 2 or more do (the same rule as every other secret). This
   decides both "secret stayed hidden" and the Self-interested agenda. A tick
   saved by an older screen is ignored.

## Still open

1. **Chaotic point 2** still needs two different kinds of opportunity or
   complication, which is a count of sorts. It is an agenda point, not one of
   the provisional ones, so it was left as it is.
2. **Chaotic point 1 rewards an unsolved case** and Vengeful point 1 rewards a
   solved one. That is intended, but the final vote decides one point.
3. **Complication catalogue is small** (two).
4. **Offers concluded** depends on a named guest answering rather than
   letting the offer expire. The spec's "no named player must cooperate" rule
   is written for agenda points; say if it should apply here too.
5. The v2 final ballot has no player screen yet, so the stake question exists
   in the ballot store only.
