
# The Lock-In — Design Route and Development Plan

**Version:** 1.0  
**Date:** 27 December 2026  
**Branch:** `v2-foundation`  
**Status:** Design audit completed; further specification, testing and implementation required

---

## 1. Purpose

This document records the design and development route for The Lock-In.

It provides:

- The original design direction.
- The principles used to make decisions.
- The completed design audits.
- The major decisions reached.
- The current repository position.
- Outstanding design questions.
- The proposed implementation sequence.
- The tests and evidence required before release.

It is intended to keep future development consistent and prevent decisions being lost between implementation stages.

This document describes the design route, not a claim that the whole game has already been implemented.

---

## 2. The starting point: the design direction

The Lock-In is being redesigned as:

**A living social experiment.**

The central experience is relationships, secrets, manipulation, alliances, betrayal and suspicion.

Evidence supports the story but should not dominate the experience.

The game should be:

- Easy to start playing.
- Difficult to master.
- Immersive.
- Mobile-first.
- Social rather than administrative.
- Free to play.
- Independent of AI during gameplay.

The Archivist should be an active participant with their own objectives and meaningful decisions, not simply an administrator.

The technical systems should support the experience without becoming the experience.

---

## 3. Design standards

The following standards govern the project.

### 3.1 Gameplay

- Social interaction drives the experience.
- Evidence provides support and investigative opportunities.
- No single role should automatically solve the mystery.
- Players should have meaningful choices.
- Refusal to participate in optional activities must not create unfair penalties.
- A quiet player must remain able to play successfully.
- The Killer must have legitimate opportunities to conceal their involvement.

### 3.2 Fairness

- Canonical facts remain reliable.
- Evidence provenance is preserved.
- No role receives absolute immunity.
- No ability permanently suppresses essential information.
- Every consequential ability has limits, expiry or counterplay.
- Major conclusions should have alternative discovery routes.
- Technical failure must not be treated as player failure.

### 3.3 Scoring

- Guest maximum: six points.
- Archivist maximum: six points.
- Scoring is automated and deterministic.
- Every point has a published criterion.
- No subjective Archivist approval.
- No points for activity alone.
- Perks and challenges do not award points.
- Private conversation content is never scored.

### 3.4 Privacy

- Private player-to-player conversations remain private.
- The Archivist cannot read them.
- The GM does not automatically gain access.
- Private conversation content is excluded from scoring, event records and Archive publication.
- Server permissions must protect hidden information.

### 3.5 Experience

- Mobile-first interface.
- Today is the main active-game destination.
- Important notifications must be visible and useful.
- Avoid unnecessary screens and administrative workflows.
- Preserve the immersive editorial visual direction.
- Avoid wall-of-text interfaces.

---

## 4. The agreed game structure

The game contains:

- Fifteen guest roles.
- One separate Archivist participant.
- One central mystery.
- Individual role objectives.
- Individual personal ambitions.
- Shared evidence and information.
- Optional challenges and opportunities.
- Perks and counter-perks.
- Archivist interventions.
- Automated voting, scoring and closure.
- A permanent post-game Archive.

The minimum guest count is five.

Role allocation and scenario eligibility must be validated before publication.

---

## 5. Completed design audit route

Phases 1–6 have been completed as structured design audits.

**Important:** These phases are paper/design analyses. They are not evidence of completed quantitative simulations, real-player trials or implementation verification.

### Phase 1 — Complete player journey

Audited the complete experience:

1. Game creation.
2. Enrolment.
3. Role and ambition allocation.
4. Game publication.
5. Opening and orientation.
6. Daily gameplay.
7. Investigation and social interaction.
8. Voting and resolution.
9. Scoring and results.
10. Post-game Archive.

Agreed direction:

- Permanent accounts and game enrolment.
- Minimum five guests.
- One Archivist.
- Clear role and ambition information.
- Automated daily processing.
- Today as the main player destination.
- Private conversations kept separate from gameplay scoring.
- Full historical Archive after closure.

### Phase 2 — Individual role audit

All fifteen guest roles were reviewed individually.

The audit covered:

- Role purpose.
- Knowledge.
- Abilities.
- Objective criteria.
- Full and partial completion.
- Counterplay.
- Exploits.
- Overlap with other roles.
- Scoring feasibility.

The existing two-stage objective direction was retained with safeguards.

The Killer's finite, scenario-authored bluff allowance was proposed for further testing.

The role specification records the detailed recommendations.

### Phase 3 — Cross-role interaction audit

The audit examined:

- Information flow.
- Role combinations.
- Duplicate roles.
- Ability conflicts.
- Perk interactions.
- Challenges.
- Scoring overlap.
- Archivist interaction with guests.

Agreed principles:

- No single role monopolises essential information.
- Duplicate roles require distinct knowledge and objectives.
- Powerful abilities need meaningful counterplay.
- Repeated actions cannot be farmed for points.
- Canonical facts and provenance remain reliable.
- A central conflict-resolution system is needed.

### Phase 4 — Core gameplay systems audit

Eight systems were reviewed.

1. Game-day rhythm.
2. Resource economy.
3. Archivist action catalogue.
4. Evidence and disclosure lifecycle.
5. Perks and counter-perks.
6. Challenges, opportunities and Insight.
7. Game lifecycle and participation safeguards.
8. Endgame, scoring and Archive.

Agreed direction:

- Prepare the next day in advance.
- Automate routine processing.
- Allow most player interaction from midday onwards.
- Keep optional activities genuinely optional.
- Preserve evidence history.
- Make game closure automated and recoverable.

### Phase 5 — Technical architecture and automation audit

The repository was compared against the target design.

The audit covered:

- Accounts and membership.
- Game manifests.
- Gameplay events.
- Trusted event sources.
- Evidence persistence.
- Scoring.
- Scheduling.
- Database architecture.
- Authentication and privacy.
- Archive generation.
- Testing and recovery.

The main technical migration issues were identified:

1. Competing role systems.
2. Manual achievement verification.
3. Trusted event adapters not integrated across gameplay services.
4. Fragmented persistence.
5. Incomplete Archive functionality.

The technical blueprint records the target architecture and migration sequence.

### Phase 6 — Scenario stress testing

Eight scenarios were reviewed:

1. Quiet House.
2. Highly social House.
3. Resistant Killer.
4. Strong Investigator.
5. Uncooperative House.
6. Weak Archivist.
7. Strong Archivist.
8. Short and long games.

All were assessed through paper analysis.

The design retained the core principles but requires actual quantitative testing and real-player trials.

---

## 6. Major design decisions

### 6.1 The Archivist

Five hidden agendas remain:

- Loyal.
- Corrupt.
- Chaotic.
- Self-interested.
- Vengeful.

Guests must not know which agenda the Archivist holds.

All agendas use the same shared action toolkit and resource rules.

Agenda differences are expressed through objectives and scoring, not exclusive powers.

The Archivist is an active participant but cannot:

- Change canonical facts.
- Rewrite event history.
- Manipulate votes or scores.
- Falsify evidence.
- Override mandatory rules.
- Read private player conversations.

### 6.2 Archivist scoring

Maximum six points:

- Agenda objectives: 0–2.
- Strategic judgement: 0–2.
- Consequence management: 0–2.

The exact achievements remain to be finalised and tested.

### 6.3 Archivist resources

The current working proposal is:

- Two routine actions per game day.
- Starting influence of three.
- One additional influence each new game day.
- Maximum stored influence of four.
- One optional Insight opportunity per day, costing one influence.

Individual action costs and the overall economy remain provisional until the full action catalogue is tested.

### 6.4 Insight

Insight is an optional, scenario-authored investigative prompt.

It may direct attention towards established facts or investigative opportunities.

It must never supply the solution, invent facts or reveal protected information.

Unused opportunities expire.

### 6.5 Perks and challenges

- Perks provide in-game advantages, not points.
- Powerful perks require meaningful counter-perks.
- Challenges are optional.
- Participation alone earns no points.
- Completion must be measurable.
- Declining must not create a penalty.

### 6.6 Archive

The Archive must preserve the historical story:

- Evidence and provenance.
- Discovery and disclosure.
- Role events.
- Archivist actions.
- Voting.
- Objectives and ambitions.
- Final scores and explanations.

Private conversations are excluded.

---

## 7. Current repository position

The repository audit was performed on 26–27 December 2026.

At the time of that audit, the `v2-foundation` branch head was recorded as:

`14dd99627afa9a18a1ab219a8dbcbc66045772cf`

The audit identified useful existing foundations.

### Built foundations

- Permanent account authentication.
- Upcoming games and enrolment.
- Fifteen-role catalogue.
- Role allocation safeguards.
- Personal ambition definitions.
- Ability catalogue and contracts.
- Game-scoped event ledger.

### Partial foundations

- Trusted event adapters.
- Evidence persistence.
- Automated scoring.
- Perks.
- Private messaging.
- Route-level access control.
- Archivist gameplay.
- Scheduled processing.
- Scenario validation.
- Archive.
- New player experience.

### Missing or requiring substantial migration

- Fully integrated trusted event processing.
- Deterministic automated scoring.
- Complete Archivist action economy.
- Persistent multi-game scheduler.
- Unified operational persistence.
- Complete Archive scoring and objective history.
- Complete new player experience.

These findings must be rechecked against the current branch before implementation decisions are made.

The repository audit is not a security certification or proof of complete test coverage.

---

## 8. Remaining design work

The broad gameplay audit is complete, but several detailed specifications remain.

### 8.1 Archivist

- Finalise the six-point achievement criteria.
- Finalise strategic judgement and consequence management achievements.
- Complete the shared action definitions.
- Set exact action costs and limits.
- Define intervention duration and expiry.
- Define counterplay for each intervention.
- Validate all five agendas against different scenarios.

### 8.2 Guest roles

- Finalise individual ability contracts.
- Test Killer bluff limits.
- Complete duplicate-role combinations.
- Validate all role objectives against scenario opportunities.
- Confirm ability conflict priorities.

### 8.3 Personal ambitions

- Complete detailed criteria for all seven ambition types.
- Validate all twenty-one variations.
- Check that every milestone is independently achievable.
- Prevent overlap with role objectives.
- Validate against quiet and uncooperative Houses.

### 8.4 Perks and challenges

- Finalise the perk catalogue.
- Define eligibility, uses and expiry.
- Define counter-perks.
- Test stacking and role interactions.
- Finalise challenge categories and measurable criteria.

### 8.5 Mystery and voting

- Validate alternative discovery routes.
- Test different levels of mystery difficulty.
- Finalise voting rules and tie handling.
- Test the minimum valid vote threshold.
- Confirm that the Killer has meaningful concealment without unfair immunity.

### 8.6 Quantitative balance

The resource economy, scoring and role interactions need structured balance testing.

Paper analysis alone is not enough.

---

## 9. Development route

Development should follow this order.

### Stage 1 — Complete documentation

Store and maintain the six design documents:

1. `GAMEPLAY_BIBLE.md`
2. `ROLE_AND_ABILITY_SPECIFICATION.md`
3. `SCORING_SPECIFICATION.md`
4. `PERKS_AND_CHALLENGES_SPECIFICATION.md`
5. `TECHNICAL_IMPLEMENTATION_BLUEPRINT.md`
6. `DESIGN_ROUTE.md`

These documents form the design reference for future implementation.

### Stage 2 — Resolve outstanding design decisions

Complete the detailed specifications listed in Section 8.

Do not build major systems around provisional mechanics.

### Stage 3 — Quantitative design testing

Test:

- Role objective feasibility.
- Personal ambition feasibility.
- Archivist scoring.
- Resource economy across different game lengths.
- Ability stacking.
- Counterplay.
- Mystery difficulty.
- Quiet and highly social Houses.
- Resistant Killer scenarios.
- Weak and strong Archivist decisions.

Record assumptions, test cases, outcomes and changes.

### Stage 4 — Repository migration planning

Before changing implementation:

- Inspect the current branch.
- Verify the current commit.
- Map existing code to the design documents.
- Identify obsolete files and competing systems.
- Identify persistent data that must be preserved.
- Break the migration into small tasks.

Use the definitive new design as the target rather than preserving obsolete systems for compatibility.

### Stage 5 — Core technical foundation

Implement and verify:

- Authoritative event processing.
- Trusted source registration.
- Server-side permissions.
- Reliable database persistence.
- Idempotency.
- Recovery.

### Stage 6 — Gameplay integration

Integrate:

- Roles and abilities.
- Evidence and disclosures.
- Personal ambitions.
- Perks and counter-perks.
- Challenges and opportunities.
- Archivist actions and Insight.

### Stage 7 — Scoring and automation

Implement:

- Deterministic achievement validation.
- Guest scoring.
- Archivist scoring.
- Persistent scheduling.
- Resource accounting.
- Voting deadlines.
- Automated closure.

Retire manual achievement verification.

### Stage 8 — Player and GM experience

Complete:

- Player onboarding.
- Today dashboard.
- Schedule.
- Inbox.
- Cast.
- Scores.
- Ballots.
- Files.
- House chat.
- Private messaging.
- GM and Archivist controls.

Remove obsolete screens and duplicated navigation.

### Stage 9 — Archive and release readiness

Complete the Archive and verify:

- Historical provenance.
- Discovery history.
- Objective outcomes.
- Score explanations.
- Archivist actions.
- Privacy boundaries.
- Closure recovery.

Then conduct real-player trials before treating the redesign as release-ready.

---

## 10. Implementation working method

Development should remain manageable.

For each task:

1. Identify the relevant design rule.
2. Identify the actual repository file.
3. Check the current code before editing.
4. Make one clearly scoped change.
5. Run the relevant tests.
6. Check GitHub Actions.
7. Confirm the result before moving on.
8. Update the documentation if the design changes.

Avoid large, unverified batches of changes.

Do not claim a feature is complete because a supporting module exists. Verify that the feature is connected to the actual application flow.

Preserve useful historical records and existing persistent data during migration.

Remove obsolete code where it conflicts with the new design.

---

## 11. Testing and evidence standard

Keep three categories separate.

### Design analysis

Reasoned reviews of mechanics, role interactions and possible exploits.

Phases 1–6 belong to this category.

### Automated verification

Executed unit, integration and workflow tests that demonstrate technical behaviour.

A passing test only proves what that test actually covers.

### Real-player testing

Games played by participants to evaluate:

- Understanding.
- Engagement.
- Social interaction.
- Mystery difficulty.
- Role fairness.
- Archivist experience.
- Game rhythm.
- Mobile usability.

All three are necessary.

---

## 12. Definition of success

The redesign succeeds when:

- Players can join and understand a game easily.
- Social interaction drives the experience.
- All roles have meaningful objectives.
- The Killer has fair concealment opportunities.
- Players can investigate through multiple routes.
- The Archivist is an active strategic participant.
- No Archivist agenda determines the winner through privileged control.
- Scoring is automated, transparent and explainable.
- Optional challenges remain optional.
- Perks create meaningful choices and counterplay.
- Private conversations remain private.
- Evidence history and provenance are preserved.
- The game runs reliably without constant administration.
- The Archive preserves the complete permitted story.
- The mobile experience is immersive and easy to use.

---

## 13. Document ownership and change control

These six documents form the design reference for The Lock-In.

When a decision changes:

1. Identify the affected design document.
2. Update the relevant rule and rationale.
3. Identify affected roles, scoring and technical systems.
4. Update the implementation plan.
5. Update relevant tests.
6. Record the change.

If a proposal has not been tested or formally agreed, label it provisional.

Do not silently turn a working proposal into a permanent game rule.

---

**End of Design Route**
