
# The Lock-In — Technical Implementation Blueprint

**Version:** 1.0  
**Date:** 27 December 2026  
**Status:** Target architecture and migration blueprint  
**Branch:** `v2-foundation`

---

## 1. Purpose

This document defines how The Lock-In's agreed gameplay design should be implemented.

It separates:

- What the application should ultimately do.
- What the repository already provides.
- What remains incomplete.
- The order in which implementation should proceed.

This is a technical target, not a claim that every described feature is already implemented.

The game must remain free and must not use AI as part of gameplay.

---

## 2. Technical principles

The implementation must follow these principles:

1. One authoritative record of gameplay events.
2. Server-side validation of every consequential action.
3. Deterministic, automated scoring.
4. Persistent and recoverable scheduled processing.
5. Game-scoped permissions and information boundaries.
6. Private conversations excluded from gameplay scoring.
7. Immutable canonical facts and evidence provenance.
8. Reliable persistence across application restarts and deployments.
9. Clear separation between game rules, application logic and presentation.
10. No unnecessary administrative systems or duplicated sources of truth.

The technical architecture must support the social experience without making players interact with technical processes.

---

## 3. Target architecture

The target architecture consists of the following components.

### 3.1 Account and membership service

Responsible for:

- Permanent player accounts.
- Authentication and session management.
- Upcoming game creation and enrolment.
- Game membership.
- Role-specific access permissions.
- Account-to-game identity.

Every gameplay request must establish the authenticated account and its membership in the relevant game.

### 3.2 Game manifest

Each game must have a versioned manifest containing:

- Game identity and status.
- Scenario and mystery definition.
- Cast and role assignments.
- Personal ambitions.
- Role knowledge and information boundaries.
- Evidence and provenance.
- Role abilities.
- Perks and challenges.
- Archivist agenda and available actions.
- Schedule and deadlines.
- Scoring rules.
- Archive configuration.

The manifest must be validated before publication.

Once published, its version must be preserved. Changes must follow an explicit, recorded process.

### 3.3 Gameplay event service

This is the authoritative record of gameplay.

Each event should contain:

- Unique event ID.
- Game ID.
- Event type.
- Authenticated actor.
- Optional target.
- Registered source.
- Validated metadata.
- Server-generated UTC timestamp.
- Sequence number.
- Idempotency key where appropriate.

Events must be append-only.

Corrections must be represented by subsequent events, not silent edits to history.

The service must reject:

- Unauthorised actors.
- Cross-game events.
- Client-invented trusted events.
- Fabricated timestamps.
- Duplicate actions.
- Invalid event types.
- Unregistered sources.
- Private message content.
- Unrecognised or prohibited metadata.

### 3.4 Gameplay services

Separate services should manage:

- Role abilities.
- Evidence and disclosures.
- Perks and counter-perks.
- Challenges and opportunities.
- Archivist actions.
- Voting.
- Relationships and consequences.
- Scheduled releases.

Each service must use the same trusted event pathway.

Feature-specific state should be derived from, or kept transactionally consistent with, the authoritative event history.

### 3.5 Scoring service

The scoring service must:

- Consume trusted gameplay events.
- Apply published scoring criteria.
- Track each achievement independently.
- Prevent duplicate scoring.
- Support provisional progress.
- Calculate final scores automatically.
- Produce an explanation for every awarded point.

It must never score private message content or rely on subjective Archivist approval.

### 3.6 Scheduler and execution service

The scheduler identifies actions that are due.

The execution service independently validates and applies them.

This separation prevents a scheduled task from bypassing gameplay rules.

### 3.7 Archive service

The Archive is the permanent historical record of a completed game.

It must preserve:

- The published game manifest.
- Roles and ambitions.
- Canonical evidence.
- Evidence provenance.
- Discovery and disclosure history.
- Relevant gameplay events.
- Archivist actions.
- Voting and outcomes.
- Individual objective results.
- Final scoring and explanations.

Private player-to-player conversation content must never be included.

---

## 4. Event processing and reliability

The standard action pathway is:

1. Receive the player's request.
2. Authenticate the account.
3. Validate game membership and permissions.
4. Validate the relevant game state.
5. Validate the action against its rules.
6. Create the trusted event.
7. Persist the event.
8. Apply the resulting state change.
9. Confirm the action to the player.

Event persistence and state changes should be atomic wherever possible.

Where a single transaction is not possible, recovery must be designed so that an interrupted action cannot silently apply twice or disappear from the history.

### Idempotency

Repeated requests must not create duplicate consequences.

This applies to:

- Repeated player taps.
- Network retries.
- Concurrent requests.
- Scheduler retries.
- Scoring recalculation.
- Game closure.
- Archive publication.

Unique event IDs, unique constraints and idempotency keys should be used where appropriate.

---

## 5. Database and persistence

### Target

Move towards one unified SQLite operational database for game operations.

The database should hold:

- Accounts and memberships.
- Game manifests.
- Role assignments.
- Gameplay events.
- Evidence and provenance.
- Archivist resources and actions.
- Perks and challenges.
- Scheduled tasks and reservations.
- Scoring records.
- Archive records.

The event history remains authoritative. Derived state and snapshots should be rebuildable where practical.

### Transaction requirements

Use:

- Database transactions.
- Foreign-key relationships.
- Unique constraints.
- Versioned schema migrations.
- Safe concurrent-write handling.
- Idempotency controls.
- Backup and restoration procedures.

### Existing persistence

The repository audit identified an existing SQLite account store alongside separate JSON game and event stores.

Evidence persistence also requires attention: the reviewed implementation supports explicit save/load, but does not yet automatically persist every mutation.

This fragmented arrangement should be consolidated carefully.

**Do not destructively replace existing Railway data.**

Before migration:

1. Identify all existing persistent data.
2. Create and verify a backup.
3. Document the current schema and data relationships.
4. Build and test the migration.
5. Verify account and game records after migration.
6. Retain a recovery route until the migration is confirmed.

A Railway volume provides persistence, not a complete backup strategy.

---

## 6. Authentication, permissions and privacy

All permissions must be enforced by the server.

### Guests

Guests may access:

- Their own role and ambition.
- Information authorised for them.
- Public House information.
- Their own gameplay records.
- Permitted game actions.
- Published results and Archive.

### Archivist

The Archivist may access authorised institutional information and perform permitted game actions.

The Archivist must not:

- Read private player-to-player conversations.
- Change canonical facts.
- Rewrite event history.
- Change votes or scores.
- Bypass mandatory releases.
- Alter published rules.
- Access information outside the Archivist's defined permissions.

### GM

The GM may create, prepare, publish and manage games through authorised controls.

GM status must not automatically grant access to private player conversations.

### Private messaging

Private conversation content must remain accessible only to the conversation participants.

It must not be used in:

- Scoring.
- Achievement verification.
- Gameplay event metadata.
- Archivist monitoring.
- Archive publication.
- Application logs.

Structured gameplay actions may produce narrowly defined event metadata, but this must not expose the underlying private conversation.

### Hidden information

The server must not send undiscovered evidence, hidden roles, protected information or the Archivist's agenda to unauthorised clients.

Hiding information in the interface is not sufficient if the underlying data has already been delivered to the device.

---

## 7. Trusted event sources

Every gameplay event must originate from an authorised server-side source.

Expected sources include:

- Role ability service.
- Evidence service.
- Voting service.
- Perk service.
- Challenge service.
- Archivist service.
- Scheduler.
- Structured interaction service.

The server must validate that the source is authorised to create the requested event.

A client request is not proof that an action occurred.

Ordinary conversation must not be treated as a verified gameplay event.

The event system should record only the specific structured actions needed by game rules.

---

## 8. Automated scoring implementation

The scoring engine must use the agreed six-point model.

### Guests

- Role objective: 0–2.
- Personal ambition: 0–2.
- Mystery outcome: 0–2.

### Archivist

- Agenda objectives: 0–2.
- Strategic judgement: 0–2.
- Consequence management: 0–2.

Each one-point achievement must have:

- A unique achievement ID.
- Published eligibility criteria.
- Defined full, partial and failed outcomes.
- Required event types.
- Valid event references.
- Duplicate-prevention rules.
- A deterministic validation function.

Every awarded point must have an auditable explanation.

No points are awarded simply for:

- Being active.
- Sending messages.
- Spending resources.
- Completing optional challenges.
- Using perks.
- Performing routine administrative actions.

The exact Archivist achievements and some other scoring details remain subject to further design and balance work.

---

## 9. Scheduler and automated processing

The scheduler must support multiple games and survive application restarts.

It should automate:

- Game-day openings.
- Mandatory information releases.
- Daily resource replenishment.
- Scheduled Archivist actions.
- Challenge and opportunity expiry.
- Perk expiry.
- Voting deadlines.
- Game closure.
- Final scoring.
- Archive publication.

### Scheduled task records

Each task should contain:

- Unique task ID.
- Game ID.
- Action type.
- Scheduled execution time.
- Current status.
- Resource reservation, if applicable.
- Attempt information.
- Resulting event ID.

### Execution safeguards

1. Validate the action when scheduled.
2. Reserve required resources.
3. Revalidate immediately before execution.
4. Execute in the recorded order.
5. Persist the resulting event.
6. Mark the task complete.
7. Prevent duplicate execution.

If a scheduled action becomes invalid before execution, cancel it without substitution and release its reservation.

If an optional opportunity expires, do not execute it late.

Missed mandatory processing may be recovered after a restart, provided the action remains valid.

Technical failures should not automatically penalise the Archivist or a guest.

Strategic failures remain subject to the agreed resource rules.

### Time handling

Store authoritative timestamps in UTC.

Display times in the game's configured time zone.

Handle daylight-saving changes explicitly.

The game schedule should remain flexible rather than requiring excessive manual scheduling.

---

## 10. Scenario validation

Before publication, the server must validate:

- Minimum five guests.
- Exactly one Archivist.
- Valid Killer allocation.
- Valid role assignments.
- Duplicate-role safeguards.
- Distinct knowledge for duplicate roles.
- Objective feasibility.
- Personal ambition feasibility.
- Mystery consistency.
- Alternative discovery routes.
- Evidence provenance.
- Ability conflicts.
- Perk and counter-perk compatibility.
- Archivist agenda eligibility.
- Sufficient opportunities for the selected game duration.

A game that fails validation must not be published as ready to play.

A failed validation must not destroy the prepared game.

---

## 11. Game closure and Archive reliability

Game closure must be a controlled, recoverable process.

The server should:

1. Close voting and eligible opportunities.
2. Stop new gameplay actions.
3. Validate outstanding events.
4. Finalise guest objectives.
5. Finalise personal ambitions.
6. Calculate mystery outcomes.
7. Finalise Archivist achievements.
8. Calculate final scores.
9. Publish results.
10. Publish the Archive.
11. Mark the game complete.

Closure must be idempotent.

If processing is interrupted, it must resume safely without duplicate scores or duplicate Archive entries.

Completed Archives must not be silently rewritten.

Cancelled and voided games must remain distinguishable from completed games.

A voided game must not publish misleading completion scores.

---

## 12. Repository audit snapshot

The following reflects the repository audit performed on 26–27 December 2026. It is a snapshot, not a live verification of the current branch.

### Existing foundations

The audit identified:

- Permanent account authentication and session management.
- Upcoming game creation and enrolment.
- A 15-role catalogue.
- Role allocation and duplicate safeguards.
- Personal ambition definitions.
- Ability catalogue and contracts.
- Game-scoped event ledger.
- Evidence and provenance foundations.
- Access-control foundations.
- Relationship, consequence and perk foundations.
- A scheduled release worker.

### Partial implementation

The audit identified incomplete areas:

- Trusted event adapters exist as a framework but are not automatically registered across gameplay services.
- Evidence persistence requires more complete automatic integration.
- Manual Archivist achievement verification remains.
- Perk foundations do not yet match the agreed final semantics.
- Private messaging has privacy foundations but needs fuller persistence and integration.
- Route-level access control requires further audit.
- Archivist gameplay does not yet implement the agreed shared action economy.
- The scheduled release worker is not yet a complete multi-game scheduler.
- Scenario validation is partial.
- The Archive lacks the full individual objective and scoring record.
- The new player experience is incomplete.
- Operational persistence remains fragmented across SQLite and JSON stores.

### Five major migration issues

**A. Competing role systems**

The legacy role draw and the newer role catalogue do not fully agree.

The definitive 15-role catalogue should replace the obsolete system and temporary compatibility fallbacks.

**B. Manual achievement verification**

The old pending/verified/rejected achievement workflow must be replaced by deterministic scoring from trusted gameplay events.

**C. Unconnected event adapters**

The trusted event framework must be registered and integrated with the actual gameplay services.

**D. Fragmented persistence**

The operational data model should move towards unified transactional persistence.

**E. Incomplete Archive**

The Archive must include objective outcomes, scores, provenance, discovery history and the institutional record while protecting private conversations.

### Useful foundations to retain

The audit identified useful foundations in:

- `lockin/roles.py`
- `lockin/allocation.py`
- `lockin/ability_catalogue.py`
- `lockin/ability_contract.py`
- `lockin/personal_objectives.py`
- `lockin/game_events.py`
- `lockin/game_event_store.py`
- `lockin/gameplay_events.py`
- `lockin/evidence.py`
- `lockin/evidence_store.py`
- `lockin/access.py`
- `lockin/relationships.py`
- `lockin/consequences.py`
- `lockin/perks.py`

Retain a module because it provides useful functionality, not merely because it is old. Obsolete legacy systems should be removed or replaced.

---

## 13. Implementation sequence

Implementation should proceed in manageable, independently verifiable stages.

### Stage 1 — Design consolidation

- Complete the Gameplay Bible.
- Complete role and ability specifications.
- Complete scoring specifications.
- Complete perks and challenges specifications.
- Complete this technical blueprint.
- Record unresolved decisions explicitly.

Do not implement mechanics whose rules are still unsettled.

### Stage 2 — Repository migration plan

- Inspect the current branch and identify actual files.
- Map each target feature to its current implementation.
- Identify obsolete code and competing systems.
- Define the migration order.
- Identify data that must be preserved.
- Establish a verified rollback point.

### Stage 3 — Authoritative gameplay foundation

- Establish the central event pathway.
- Register trusted event sources.
- Integrate authentication and permissions.
- Establish reliable persistence.
- Add idempotency and recovery.

### Stage 4 — Core gameplay integration

- Integrate the definitive role catalogue.
- Integrate abilities.
- Integrate evidence and disclosures.
- Integrate personal ambitions.
- Integrate perks and challenges.
- Integrate Archivist actions and Insight.

### Stage 5 — Automated scoring

- Implement deterministic achievement validation.
- Retire manual verification.
- Integrate mystery outcomes.
- Implement Archivist scoring.
- Add auditable score explanations.

### Stage 6 — Scheduling and lifecycle

- Expand scheduled processing.
- Implement resource reservations.
- Integrate voting and deadlines.
- Implement reliable closure and Archive publication.

### Stage 7 — Player and GM experience

- Complete the new player journey.
- Complete the Today-centred player experience.
- Integrate the Archivist experience into the GM application.
- Ensure private messaging remains private.
- Remove obsolete screens and navigation.

### Stage 8 — Verification and release readiness

- Run focused unit and integration tests.
- Verify persistence across restarts.
- Verify permissions.
- Verify scoring.
- Verify scheduler recovery.
- Verify Archive integrity.
- Test complete games with real participants.
- Resolve release-blocking issues before deployment.

---

## 14. Testing standard

Testing should be practical and proportionate.

### Required automated checks

- Role allocation.
- Objective eligibility.
- Event validation.
- Permission boundaries.
- Duplicate action prevention.
- Evidence provenance.
- Scoring criteria.
- Resource accounting.
- Scheduler recovery.
- Game closure.
- Archive integrity.

### Required integration checks

- A player can enrol and enter a published game.
- A role action creates the correct trusted event.
- Evidence changes state correctly and retains provenance.
- Scoring uses validated events.
- Private conversation content cannot enter scoring.
- Scheduled actions execute once.
- A restart does not lose or duplicate gameplay.
- Closing a game produces the correct Archive.

### Failure checks

Test a small set of meaningful failures:

- Application restart during scheduled processing.
- Repeated player request.
- Database write failure.
- Invalid role action.
- Action invalidated before execution.
- Scoring run more than once.
- Interrupted game closure.

Do not create a complicated testing bureaucracy.

Paper design audits must be distinguished from executed automated tests and real player trials.

---

## 15. Security and operational checks

Before release:

- Review all protected API routes.
- Verify account and membership enforcement.
- Review CORS configuration.
- Verify token expiry and revocation.
- Check that hidden information is not exposed in client responses.
- Check logs for private conversation content.
- Verify Railway volume persistence.
- Establish backups and restoration.
- Verify scheduler health and error reporting.
- Verify that technical failures do not silently corrupt scores or history.

Security review and automated tests are necessary; this blueprint is not an independent security certification.

---

## 16. Definition of technical completion

The technical migration is complete when:

- One definitive role system is in use.
- All gameplay actions use trusted server-side validation.
- Events are reliably persisted.
- Scoring is deterministic and automated.
- Manual achievement approval is retired.
- Scheduled processing is persistent and recoverable.
- Resource accounting is reliable.
- Permissions are enforced server-side.
- Private conversations remain inaccessible to GM and Archivist.
- Evidence provenance is preserved.
- Game closure is reliable and idempotent.
- The Archive contains the complete permitted historical record.
- The new player and GM experiences use the agreed design.
- Automated checks and real game trials support release readiness.

---

## 17. Change control

This document describes the agreed target architecture.

Changes must:

1. Identify the affected gameplay rule.
2. Explain the reason for the change.
3. Identify affected services and data.
4. Identify privacy and scoring implications.
5. Update the relevant design specification.
6. Update tests.
7. Record the change.

Implementation convenience must not silently change gameplay rules.

---

**End of Technical Implementation Blueprint**
