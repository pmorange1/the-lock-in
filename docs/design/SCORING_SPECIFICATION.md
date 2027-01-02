# THE LOCK-IN — SCORING SPECIFICATION

**Version:** 1.0  
**Status:** Design specification — Archivist criteria provisional  
**Branch:** `v2-foundation`  
**Last updated:** 27 December 2026

---

## 1. Purpose

This document defines the scoring system for The Lock-In.

It establishes:
- Guest scoring.
- Role objective scoring.
- Personal ambition scoring.
- Mystery outcome scoring.
- Archivist scoring.
- Achievement validation.
- Trusted event requirements.
- Duplicate prevention.
- Final score calculation.
- Score explanations and publication.

The scoring system must be automated, deterministic and transparent.

The Archivist must not subjectively award points.

---

## 2. Fundamental scoring principles

1. Every point must have a predefined achievement criterion.
2. Every achievement must be independently verifiable.
3. Scoring must use trusted gameplay events.
4. Private conversation contents must never be inspected.
5. Repeated actions must not create unlimited scoring opportunities.
6. The same event must not be reused to farm an achievement.
7. Challenges and perks do not directly award points.
8. Activity and participation alone do not earn points.
9. Technical failures must not automatically penalise players.
10. Final scores must be reproducible from the recorded game history.

Scoring must reward meaningful gameplay outcomes rather than administrative compliance.

---

## 3. Guest scoring structure

Every guest has a maximum of six points.

| Component | Maximum |
|---|---:|
| Role objective | 2 |
| Personal ambition | 2 |
| Mystery outcome | 2 |
| **Total** | **6** |

Each component is assessed independently.

A guest may complete their role objective while failing their ambition, or solve the mystery while failing both.

No component should automatically determine another.

---

## 4. Role objective scoring

Each role objective contains two distinct stages.

| Achievement | Points |
|---|---:|
| Stage 1 | 1 |
| Stage 2 | 1 |
| **Maximum** | **2** |

Results:

| Outcome | Points |
|---|---:|
| Both stages completed | 2 |
| One stage completed | 1 |
| Neither stage completed | 0 |

Each stage must have:
- A unique achievement identifier.
- A predefined qualifying event.
- A validation rule.
- Any required target or information reference.
- A completion condition.
- A failure or expiry condition where relevant.

The detailed role criteria are defined in `ROLE_AND_ABILITY_SPECIFICATION.md`.

---

## 5. Personal ambition scoring

There are seven ambition types:

1. Protect.
2. Expose.
3. Obtain.
4. Influence.
5. Settle a Score.
6. Secure an Alliance.
7. Conceal.

Each type has three variations.

There are twenty-one variations in total.

Each variation contains exactly two distinct milestones.

| Achievement | Points |
|---|---:|
| Milestone 1 | 1 |
| Milestone 2 | 1 |
| **Maximum** | **2** |

### 5.1 Ambition requirements

Every ambition must:
- Have two independently achievable milestones.
- Avoid duplicating the role objective.
- Be compatible with the assigned role.
- Use verifiable gameplay events.
- Avoid private conversation contents.
- Avoid requiring one specific player to cooperate.
- Be feasible within the scenario and game duration.

### 5.2 Ambition allocation

The system must validate ambition suitability before publication.

A player must not receive an ambition that is impossible or materially incompatible with their role.

The exact twenty-one milestone definitions must be maintained in the ambition catalogue and validated against the scenario.

---

## 6. Mystery outcome scoring

Mystery outcome scoring rewards the result of the final vote.

| Outcome | Guest players | Killer |
|---|---:|---:|
| Solved | 2 | 0 |
| Partial solution | 1 | 1 |
| Unsolved | 0 | 2 |
| Inconclusive | 0 | 0 |

### 6.1 Solved

The Killer is correctly identified and the motive is correctly identified.

### 6.2 Partial solution

The Killer is correctly identified but the motive is incorrect.

### 6.3 Unsolved

The Killer is not correctly identified.

### 6.4 Inconclusive

Fewer than three valid votes are submitted.

Inconclusive is neutral.

Neither the guests nor the Killer receive mystery outcome points.

### 6.5 Voting integrity

The system must validate:
- Eligible voters.
- Game membership.
- Voting period.
- Duplicate submissions.
- Valid vote values.
- Final vote count.

The Archivist and Game Master cannot secretly alter the result.

The exact voting rules and tie handling must be defined before implementation.

---

## 7. Archivist scoring

The Archivist has a maximum of six points.

| Component | Maximum |
|---|---:|
| Agenda objectives | 2 |
| Strategic judgement | 2 |
| Consequence management | 2 |
| **Total** | **6** |

Each component contains two distinct one-point achievements.

### 7.1 Agenda objectives

The Archivist receives one of five hidden agendas:

- Loyal.
- Corrupt.
- Chaotic.
- Self-interested.
- Vengeful.

Each agenda has two distinct objectives.

The agenda is revealed after the game closes.

Agenda objectives must:
- Be scenario-supported.
- Be measurable.
- Have predefined success criteria.
- Be achievable through legitimate shared actions.
- Avoid requiring a named player to cooperate.
- Avoid rewarding rule violations.

### 7.2 Strategic judgement

This component is intended to reward meaningful strategic decisions.

It must not award points merely for:
- Spending influence.
- Performing routine actions.
- Making announcements.
- Using every available action.
- Remaining online.

The two achievements and their validation rules remain provisional.

### 7.3 Consequence management

This component is intended to reward the effective handling of meaningful consequences created during gameplay.

It must not reward activity for its own sake or require subjective approval.

The two achievements and their validation rules remain provisional.

### 7.4 Archivist fairness

The Archivist must not:
- Alter the truth.
- Manipulate votes.
- Change scores.
- Falsify evidence.
- Suppress mandatory disclosures.
- Inspect private conversations.
- Create unauthorised opportunities to score.

Technical failures outside the Archivist's control must not automatically remove points.

---

## 8. Achievement definitions

Every scoring achievement must be defined before the game begins.

An achievement definition must contain:

| Field | Purpose |
|---|---|
| Achievement ID | Unique identifier |
| Game ID | Game to which it belongs |
| Participant | Eligible player |
| Component | Role, ambition, mystery or Archivist |
| Stage | First or second milestone |
| Description | Player-readable explanation |
| Qualifying event | Required gameplay event |
| Validation rule | Deterministic success criteria |
| Dependencies | Required prior events or state |
| Expiry | Deadline, if applicable |
| Point value | Normally one |
| Status | Pending, completed, failed or expired |

Achievement definitions must be frozen when the game is published, subject only to an explicit recorded correction process.

---

## 9. Trusted gameplay events

Scoring must consume authoritative server-side events.

An event must contain:
- Unique event ID.
- Game ID.
- Event type.
- Authenticated actor.
- Optional target.
- Trusted source.
- Validated metadata.
- Server-generated UTC timestamp.
- Event sequence.
- Idempotency information where required.

The client must not be allowed to invent a qualifying event.

A player claiming to have completed an action is not sufficient evidence.

### 9.1 Accepted event sources

Potential trusted sources include:
- Role abilities.
- Evidence interactions.
- Voting.
- Perk use.
- Challenge completion.
- Archivist actions.
- Scheduled game processing.
- Authorised structured interactions.

Each source must be registered and validated.

### 9.2 Private conversations

Private conversation content must never enter the scoring system.

The system may validate narrowly defined gameplay events where authorised, but it must not inspect, search or analyse private messages.

---

## 10. Event validation

Before an event can contribute to scoring, the system must verify:

1. The game exists.
2. The game is in the correct state.
3. The actor is authenticated.
4. The actor belongs to the game.
5. The actor is permitted to perform the action.
6. The event type is registered.
7. The source is trusted.
8. Required metadata is valid.
9. The event is not a duplicate.
10. Required scenario conditions are satisfied.

Invalid events must not affect scoring.

---

## 11. Duplicate prevention

Scoring must be idempotent.

Repeated requests, retries, scheduler duplication or recalculation must not create additional points.

Each achievement must have:
- A unique ID.
- A defined completion rule.
- References to the qualifying events.
- A record of its final outcome.

The same event must not satisfy multiple stages of the same objective unless the specification explicitly permits it.

Different objectives may refer to the same event only where their independent criteria genuinely allow it and the design explicitly approves that use.

No achievement may be completed repeatedly.

---

## 12. Partial completion

Partial completion must be explicitly defined.

A partial achievement is not a discretionary judgement.

It must have a measurable condition.

Where a role objective contains two independent stages, completing one stage awards one point.

The system must not invent additional partial credit beyond the published criteria.

---

## 13. Challenges and perks

Challenges and perks do not directly award points.

A challenge may create a qualifying gameplay event only where a separate role or ambition objective explicitly recognises that event.

Participation alone is never a scoring achievement.

Perks provide in-game advantages only.

Spending a perk or resource does not automatically earn points.

---

## 14. Technical failures

The system must distinguish:

- Player failure.
- Player choice.
- Invalid action.
- Expired opportunity.
- Technical failure.
- Scheduler failure.
- Database failure.

A genuine technical failure must not automatically count as a failed player achievement.

The system must preserve enough information to recover and revalidate the affected action.

A failed request must not create a partial or duplicate achievement.

---

## 15. Provisional scoring

During gameplay, the system may display provisional progress.

Provisional progress must be clearly distinguished from final scores.

The player should be able to understand:
- Which achievements are complete.
- Which remain outstanding.
- Which opportunities have expired.
- Why an achievement has or has not been validated.

Provisional results may change before finalisation if later trusted events affect eligibility.

---

## 16. Final scoring

Final scoring occurs during automated game closure.

The process must:

1. Stop new scoring actions.
2. Validate the authoritative event history.
3. Evaluate role objectives.
4. Evaluate personal ambitions.
5. Determine the mystery outcome.
6. Evaluate Archivist agenda objectives.
7. Evaluate Archivist strategic judgement.
8. Evaluate Archivist consequence management.
9. Calculate participant totals.
10. Record an explanation for every point.
11. Finalise the results.
12. Publish the results and Archive.

The process must be safe to repeat after interruption.

Repeated execution must produce the same result.

---

## 17. Score audit record

Every awarded point must have an auditable record.

The record should contain:

- Game ID.
- Participant ID.
- Achievement ID.
- Component.
- Rule version.
- Point value.
- Qualifying event references.
- Validation outcome.
- Reason for award.
- Finalisation timestamp.

Failed achievements should retain their outcome and reason where appropriate.

The audit record must not expose private message contents.

---

## 18. Score presentation

Players should see:
- Their total score.
- Their component scores.
- The achievement criteria.
- Which milestones were completed.
- A clear explanation of each awarded point.

The Archive should explain final scoring in sufficient detail to make results understandable.

The interface must not expose hidden information before the authorised reveal stage.

---

## 19. Voided and cancelled games

A voided or cancelled game must not be treated as a completed game.

The system must:
- Preserve the event history.
- Record the reason and status.
- Prevent misleading final scores.
- Preserve any required administrative history.
- Keep the game distinct from a completed Archive.

A voided game must not silently receive normal mystery outcome scoring.

---

## 20. Required tests

The scoring system must be tested for:

- Full role objective completion.
- Partial role objective completion.
- Failed role objective.
- Full ambition completion.
- Partial ambition completion.
- Ambition incompatibility.
- Solved mystery.
- Partial mystery.
- Unsolved mystery.
- Inconclusive voting.
- Archivist objective completion.
- Technical failure during an action.
- Duplicate event submission.
- Repeated scoring execution.
- Scheduler retry.
- Game closure interruption.
- Invalid or unauthorised event.
- Attempted private-message scoring.
- Cross-game event submission.
- Post-finalisation modification.

Testing must verify that every result is deterministic.

---

## 21. Outstanding decisions

The following remain unresolved:

1. Exact two achievements for each Archivist agenda.
2. Exact strategic judgement achievements.
3. Exact consequence management achievements.
4. Final voting and tie-handling rules.
5. Full definitions of all twenty-one ambition variations.
6. Final event schema and registered source catalogue.
7. Exact handling of exceptional technical failures.
8. Any permitted cross-objective event reuse.
9. Final provisional-score display rules.

These must be settled before the scoring engine is considered complete.

---

## 22. Definition of success

The scoring system succeeds when:

- Every point has a published rule.
- Every point is objectively verifiable.
- No manual approval is required.
- Private conversations remain private.
- Repeated events cannot be farmed.
- Technical failures are handled fairly.
- Scores can be reproduced from the event history.
- Players can understand their results.
- The Archivist cannot manipulate the outcome.

**The system records what players achieve. It does not decide what they deserve.**
