# Archivist actions, achievements and scoring

Status: **implemented on `v2-foundation`, not deployed.** Items marked
**PROVISIONAL** are proposals that need the owner's decision before they
count in a real game.

Code: `lockin/archivist_effects.py` (what each action does),
`lockin/archivist_scoring.py` (the six points), tests in
`tests/test_archivist_effects.py`, `tests/test_archivist_stakes.py` and
`tests/test_archivist_completion.py`.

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
only shown to their guest; nobody sees who else accepted or declined.

**Written replies (open question).** Accepting an open question needs a
written reply (up to 600 characters); declining needs none. Replies are
public House contributions: every guest and the Archivist see them with the
guest's display name. A guest replies once. Replies are never sent as
private messages, and personal challenges and hearings take no reply.

## The six points

All checks run fresh from server records each time; nothing is ticked by hand.

### Agenda (2) — only the assigned agenda is scored

| Agenda | Point 1 | Point 2 |
|---|---|---|
| Loyal | **Fair access** — a recorded access failure was repaired with *Restore access* for the guest(s) who lost the record | **Procedure upheld** — a recorded procedural issue was resolved within 24 hours and then acknowledged with a *Correction notice* naming that issue |
| Corrupt | A record the Archivist released and highlighted was later used by a guest in an evidence challenge | A guest voluntarily accepted a formal offer |
| Chaotic | Final vote: 3+ valid ballots (listed suspect and listed motive; abstentions don't count) and no more than half of them name the Killer | At least two different kinds of opportunity/complication took effect |
| Self-interested | At game close the stake stayed hidden (see below) | A guest voluntarily accepted a formal offer |
| Vengeful | The House solved the case (Killer and motive) | A formal hearing for the guest named in the grievance reached a result (answered, declined or expired) |

### Loyal: procedural issues

An issue is a server record, never something the Archivist types. Issues come
from two places:

- **Technical failures.** When an Archivist action fails to deliver, the
  server records an issue: an *access failure* when guests lost a record
  (information release, publish, accelerated release), otherwise a *delivery
  failure* (for example a notice).
- **The scenario.** A Loyal game gets one prepared filing error at
  generation: on Day 2 or 3 one guest (never the Killer) misses one
  releasable House record. It becomes an open issue when that day's House
  opens.

Resolving: *Restore access* must name an open access-failure issue and one
of its affected guests, and re-sends that record word for word. A delivery
failure is resolved by posting the same action again successfully. The
*Correction notice* must name an issue that is already resolved and can be
posted once per issue. Nothing a guest does is needed.

Neither point counts if the murder truth or the ballots changed between the
issue and its correction (checked by a fingerprint of truth, ballots and
result). Typed failure references and unlinked correction notices are
refused before any resource is spent.

Still unscored: a failed *split release* (major complication) does not open
an issue.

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

**Player screen.** When the Archivist opens the v2 final ballot (GM screen →
Sealed final ballot), each guest sees a ballot panel: accused, motive, or
abstain, plus the optional stake question. Locking is final. Guests see only
their own ballot and guess; the Archivist sees only how many have locked.
Revealing the ballot closes voting; stake guesses are never shown to the
Archivist, before or after.

### Strategic judgement (2) — **PROVISIONAL**

No check counts actions. Each needs a guest to have done something with what
the Archivist put in front of them.

1. **Relevant release** — a record the Archivist released was later used by a
   guest in an evidence challenge or discovery event.
2. **Opportunity taken up** — a guest chose to take up a House opportunity the
   Archivist opened. This is assessed independently of other Archivist actions.

### Consequence management (2) — **PROVISIONAL**

1. **Complications settled** — at least one contested record was successfully
   cleared by a guest citing a second published record, and every contested
   record complication was closed before the final ballot opened. Split
   releases are excluded because the app cannot verify whether guests shared
   the record.
2. **Offers concluded** — every personal challenge or hearing had reached a
   terminal outcome before the final ballot opened. This includes an offer
   that expired before the ballot; an offer still open at ballot time does
   not count.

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

## Decisions settled (later brief)

- Loyal uses recorded issues, not free-text failure references (above).
- Chaotic counts the same wrong accusation from three guests as divided;
  the old "three different accused" rule is gone. Exactly half naming the
  Killer still counts as no majority.
- Open-question replies are public and required only to accept.
- The Killer is matched by account, not guest ID, so the Chaotic and reveal
  checks find the right guest.

## Verification status

| Area | Automated tests | Checked in a browser |
|---|---|---|
| 13 action effects, refunds, once-only | Yes | No |
| Loyal issues, restore, correction, timing, fingerprint | Yes | No |
| Chaotic, Corrupt, Self-interested scoring | Yes | — |
| Written public replies and privacy | Yes | No |
| Sealed ballot and stake guess (store) | Yes | No |
| Ballot and reply routes | Registered, reject signed-out calls | No |
| Player ballot/reply panels, GM issue and ballot controls | JavaScript syntax only | No |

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
5. The new player and GM panels have not been tried in a signed-in browser.
6. Vengeful scoring was not changed in this pass.
