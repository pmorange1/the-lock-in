# THE LOCK-IN — PERKS AND CHALLENGES SPECIFICATION

**Version:** 1.0  
**Status:** Design specification — individual mechanics provisional  
**Branch:** `v2-foundation`  
**Last updated:** 27 December 2026

---

## 1. Purpose

This document defines the supporting gameplay systems that create additional choices and opportunities beyond the core role abilities.

It covers:

- Perks.
- Counter-perks.
- Challenges.
- Voluntary opportunities.
- Archivist Insight.
- Eligibility and restrictions.
- Expiry and usage limits.
- Interactions with roles and scoring.
- Technical validation requirements.

These systems must complement the core social deduction experience rather than compete with it.

---

## 2. Fundamental principles

Every perk, challenge or opportunity must:

1. Create a meaningful gameplay choice.
2. Be understandable without specialist knowledge.
3. Have a defined purpose.
4. Have clear eligibility rules.
5. Have appropriate limits.
6. Respect canonical facts.
7. Respect mandatory game rules.
8. Avoid subjective Archivist judgement.
9. Avoid private conversation monitoring.
10. Avoid unnecessary administrative work.

No mechanic should exist simply to increase activity or make the game appear busier.

---

# PART A — PERKS

## 3. What perks are

Perks provide limited in-game advantages.

They are not points, achievements or personal objectives.

A perk may change a player's available options or create an advantage within a defined situation.

Perks should create interesting decisions and opportunities for counterplay.

### 3.1 Scoring

Perks award no direct points.

Using a perk does not automatically satisfy a role objective or personal ambition.

A perk-generated event may contribute to another achievement only where that achievement explicitly permits it and the event independently satisfies its criteria.

---

## 4. Perk categories

The proposed perk categories are:

1. Information.
2. Protection.
3. Investigation.
4. Influence.
5. Movement and custody.
6. Disruption.

These are design categories, not a final approved list of individual perks.

### 4.1 Information perks

These provide a limited information advantage.

They must not:
- Reveal the complete mystery.
- Provide unrestricted access to role knowledge.
- Bypass protected information.
- Create new canonical facts.

### 4.2 Protection perks

These provide limited protection against a defined gameplay effect.

They must not:
- Provide permanent immunity.
- Override mandatory disclosures.
- Make a player untouchable.
- Remove all meaningful counterplay.

### 4.3 Investigation perks

These support the discovery or examination of existing information.

They must not:
- Automatically solve the mystery.
- Provide an Investigator's answer.
- Manufacture evidence.
- Confirm an unverified theory.

### 4.4 Influence perks

These provide a limited advantage in negotiation or social interaction.

They must not:
- Force another player to participate.
- Guarantee agreement.
- Override another player's fundamental choices.
- Award points for spending influence.

### 4.5 Movement and custody perks

These affect eligible movement, possession or custody opportunities.

They must:
- Respect item identity.
- Preserve custody history.
- Record valid changes.
- Prevent repeated farming.

### 4.6 Disruption perks

These introduce a limited complication or change to an eligible situation.

They must:
- Have a defined target and effect.
- Have an expiry or duration.
- Preserve mandatory game functions.
- Allow meaningful counterplay.
- Avoid rewriting established events.

---

## 5. Perk definition requirements

Every individual perk must have a complete definition.

| Field | Requirement |
|---|---|
| Perk ID | Unique identifier |
| Name | Player-readable name |
| Category | One of the approved categories |
| Description | Clear explanation |
| Eligibility | Who may receive or use it |
| Activation | How it is used |
| Cost | Any applicable resource cost |
| Uses | Maximum permitted uses |
| Effect | Exact gameplay change |
| Duration | How long the effect lasts |
| Expiry | When it stops being available |
| Counterplay | Permitted responses |
| Event | Trusted event required |
| Scoring | Confirmation that it awards no direct points |

No perk should be implemented without a complete definition.

---

## 6. Perk eligibility and allocation

Perks must be allocated through predefined scenario rules.

Eligibility may depend on:
- Role.
- Scenario.
- Game stage.
- A recorded gameplay condition.
- A previously established opportunity.

The system must validate eligibility before offering a perk and again before execution.

A player must not be able to use a perk belonging to another player or another game.

---

## 7. Perk limits and expiry

Every perk must have a defined use limit.

Limits may include:
- One use per game.
- One use per game day.
- A fixed number of uses.
- A specific opportunity.
- A defined period of availability.

Unused perks may expire.

Perks must not be accumulated indefinitely unless the scenario explicitly supports it.

---

## 8. Counter-perks

A powerful perk must have meaningful counterplay.

Counter-perks are not simply automatic cancellation.

They should create a response or alternative opportunity.

For example:
- A protection advantage may create a limited investigative route around it.
- An information advantage may create a verification opportunity.
- A movement advantage may create a custody challenge.
- A disruption advantage may create a recovery or response opportunity.

These are illustrative relationships, not approved individual mechanics.

### 8.1 Counter-perk requirements

A counter-perk must define:
- The original perk it can respond to.
- Its own eligibility.
- Its activation conditions.
- Its limits.
- Its effect.
- Its expiry.
- Whether the original effect remains partially active.

Neither perk should create an unlimited chain of counter-actions.

---

## 9. Perk stacking

The system must prevent excessive stacking.

Scenario validation must examine:
- Multiple protection effects.
- Multiple information advantages.
- Multiple investigation advantages.
- Multiple disruption effects.
- Repeated movement or custody changes.
- Perk combinations with role abilities.
- Perk combinations with Archivist interventions.

Where stacking is allowed, the combined effect must be explicitly defined.

No player should gain permanent immunity or unrestricted control through combinations of perks.

---

# PART B — CHALLENGES AND OPPORTUNITIES

## 10. What challenges are

Challenges are optional, structured gameplay opportunities.

They should create reasons for players to:
- Talk.
- Negotiate.
- Investigate.
- Cooperate.
- Challenge assumptions.
- Make difficult choices.
- Respond to social pressure.

They should feel like a bonus part of the story, not compulsory tasks.

---

## 11. Challenge principles

Every challenge must follow these rules:

1. Participation is voluntary.
2. Declining carries no automatic penalty.
3. Ignoring a challenge carries no automatic penalty.
4. Participation alone earns no points.
5. Completion criteria are defined before the challenge is offered.
6. Results are objectively measurable.
7. No subjective Archivist approval is required.
8. Repeated completion cannot be farmed.
9. Challenges must not require private message monitoring.
10. Challenges must not make the core game dependent on participation.

A challenge must never become an obligation simply because a player has received it.

---

## 12. Challenge categories

The proposed categories are:

### 12.1 Discussion

Encourage players to examine a question, compare accounts or discuss an established event.

### 12.2 Negotiation

Create an opportunity to exchange commitments, concessions or information.

### 12.3 Investigation

Encourage players to examine existing evidence or identify a meaningful uncertainty.

### 12.4 Social pressure

Create a structured situation in which players must decide how to respond to a request, allegation or developing situation.

### 12.5 Cooperation

Give players an opportunity to work together voluntarily.

### 12.6 Choice

Present a meaningful decision with defined consequences.

These categories describe the type of interaction, not a requirement to complete every category in each game.

---

## 13. Challenge definition requirements

Every challenge must contain:

| Field | Requirement |
|---|---|
| Challenge ID | Unique identifier |
| Name | Player-readable name |
| Description | Clear explanation |
| Category | Approved category |
| Issuer | Authorised source |
| Eligible players | Defined recipients |
| Availability | Start condition |
| Deadline | If applicable |
| Participation | Explicitly voluntary |
| Completion | Measurable criteria |
| Partial result | If supported |
| Failure | Defined outcome |
| Consequence | Any permitted game effect |
| Expiry | When it closes |
| Event | Trusted validation record |

A challenge cannot be published without its outcome being defined.

---

## 14. Challenge outcomes

A challenge may have:

- Completed.
- Partially completed.
- Declined.
- Ignored.
- Withdrawn.
- Expired.
- Invalidated by a technical failure.

These statuses must not be treated as equivalent.

In particular:

- Declined does not mean failed.
- Ignored does not mean failed.
- Withdrawal does not automatically mean failure.
- Technical failure must not be treated as player failure.

A challenge may have a gameplay consequence where the scenario explicitly defines one.

It does not directly award points.

---

## 15. Preventing challenge farming

The system must prevent players from repeatedly completing trivial challenges to gain an advantage.

Controls may include:
- Unique challenge IDs.
- One completion per player.
- Limited availability.
- Distinct qualifying actions.
- Target restrictions.
- Cooldowns where justified.
- Scenario-specific eligibility.

Challenge completion must not automatically count as role objective progress unless the role specification explicitly allows it.

---

## 16. Opportunities

An opportunity gives a player or group a choice.

Unlike a challenge, an opportunity does not necessarily ask the player to complete a task.

It may offer:
- Access to an interaction.
- A negotiation.
- A disclosure decision.
- A limited advantage.
- A response to a developing situation.

Opportunities must be:
- Clearly explained.
- Voluntary.
- Time-limited where appropriate.
- Supported by predefined outcomes.
- Recorded when accepted or acted upon.

Declining an opportunity must not automatically penalise a player.

---

## 17. Challenges versus opportunities

| System | Primary purpose |
|---|---|
| Role objective | Reward fulfilment of a role's purpose |
| Personal ambition | Reward a player's individual strategic interest |
| Challenge | Invite an optional structured action |
| Opportunity | Present a choice or opening |
| Perk | Provide a limited in-game advantage |
| Insight | Direct attention towards an investigative possibility |

These systems must remain distinct.

One must not become a substitute for another.

---

# PART C — ARCHIVIST INSIGHT

## 18. Purpose of Insight

Insight is an optional investigative prompt available to the Archivist.

It uses privileged scenario knowledge to direct attention without providing the answer.

Insight is intended to make the Archivist an active participant in the investigation.

It should create a new way for players to think about existing information.

---

## 19. Insight principles

Insight may:
- Identify a blind spot.
- Encourage reconsideration.
- Open an investigative avenue.
- Create a useful question.

Insight cannot:
- Introduce new factual information.
- Name the Killer.
- Reveal the motive.
- Supply an Investigator's answer.
- Reveal protected player information.
- Confirm a rumour.
- Manufacture evidence.
- Suggest an unverified connection.
- Create a new evidence channel.
- Suppress mandatory disclosures.

The distinction is fundamental:

**Insight may change what players think to investigate. It must never change what they know to be true.**

---

## 20. Insight catalogue

Insight must be scenario-authored.

Each prompt must have:
- A unique ID.
- A category.
- A player-readable prompt.
- A defined investigative purpose.
- The established information it references.
- Eligibility conditions.
- A validation that it does not reveal the solution.
- A record of previous use.

The system must not generate new Insight text through AI.

The same prompt must not be repeated in the same game, including through disguised rewording.

If no suitable prompt is available, the opportunity expires.

---

## 21. Insight eligibility

The system must determine which prompts are available based on:
- Current game stage.
- Information already released.
- Relevant evidence availability.
- Previously used prompts.
- Scenario restrictions.
- Eligible recipients.

The Archivist cannot select an ineligible prompt.

The system should prevent Insight from revealing information that is not yet authorised for the relevant recipients.

---

## 22. Insight delivery

Insight is public to the House by default.

A scenario may support private delivery only where it defines:
- Eligible recipients.
- The permitted information boundary.
- The delivery method.
- The expiry.
- The relevant event record.

Delivery rules must be identical across all five Archivist agendas.

---

## 23. Insight limits and cost

The current working proposal is:

- One Insight opportunity per game day.
- One influence to use.
- Unused opportunities expire.
- The Archivist is never required to use Insight.

Insight is optional.

It must not become a daily obligation or an automatic scoring opportunity.

The cost and frequency remain subject to resource-economy testing.

---

# PART D — INTERACTION AND VALIDATION

## 24. Interaction with roles

Perks, challenges, opportunities and Insight must complement role abilities.

They must not:
- Replace a role's core purpose.
- Automatically complete a role objective.
- Disable a role ability.
- Reveal another role's protected information.
- Create an unavoidable advantage.
- Remove all counterplay.

Scenario validation must examine the complete combination.

---

## 25. Interaction with Archivist actions

The Archivist may issue authorised challenges and opportunities through the shared action catalogue.

The Archivist cannot:
- Create arbitrary free-text powers.
- Change challenge criteria after publication.
- Award subjective completion.
- Force participation.
- Use challenges to bypass role protections.
- Use Insight to reveal the solution.
- Change a perk's effect after it becomes active.

Scheduled actions may be changed before execution under the applicable scheduling rules.

Once effective, actions are recorded and cannot be silently reversed.

---

## 26. Event recording

Every meaningful perk or challenge action must produce a trusted gameplay event.

The event must include:
- Unique event ID.
- Game ID.
- Actor.
- Target where applicable.
- Perk or challenge ID.
- Action type.
- Validated metadata.
- Server timestamp.
- Resulting state.

Private conversation contents must never be included.

The system must reject client-invented completion claims.

---

## 27. Technical validation

Before a perk, challenge or opportunity is applied, the server must validate:

1. Correct game.
2. Correct game state.
3. Authenticated participant.
4. Eligibility.
5. Available uses.
6. Applicable cost.
7. Expiry.
8. Target eligibility.
9. Conflicting active effects.
10. Required scenario conditions.

The action must be recorded before the system confirms successful execution.

Repeated requests must not duplicate effects or events.

---

## 28. Failure handling

The system must distinguish:

- Player declining.
- Player ignoring.
- Player withdrawing.
- Invalid action.
- Expired opportunity.
- Resource shortage.
- Technical failure.
- Scheduler failure.

A genuine technical failure must not consume a resource permanently or create a false completion.

A valid strategic action that produces an unsuccessful outcome must follow its published cost and consequence rules.

---

## 29. User experience requirements

Perks and challenges must be presented clearly.

Players should be able to see:
- What is being offered.
- Why they are eligible.
- What participation involves.
- Whether participation is optional.
- What the consequences are.
- When the opportunity expires.

Avoid:
- Long instructions.
- Repeated notifications.
- Unnecessary task lists.
- Hidden penalties.
- Ambiguous completion criteria.

Challenges should feel like part of the story.

---

## 30. Outstanding design decisions

The following remain provisional:

1. Individual perk catalogue.
2. Individual counter-perk catalogue.
3. Perk costs and use limits.
4. Perk duration and expiry rules.
5. Permitted perk stacking.
6. Individual challenge catalogue.
7. Challenge completion and partial-completion criteria.
8. Challenge consequences.
9. Individual opportunity catalogue.
10. Insight prompt catalogue.
11. Insight recipient rules.
12. Final Insight cost and daily limits.
13. Exact event schemas.
14. Full role and perk interaction testing.

No unresolved mechanic should be treated as approved merely because its category appears in this document.

---

## 31. Definition of success

This system succeeds when:

- Perks create meaningful advantages.
- Powerful perks have counterplay.
- Challenges encourage interaction without becoming homework.
- Opportunities create genuine choices.
- Insight encourages investigation without revealing answers.
- Players can decline without unfair penalties.
- No system creates points through activity alone.
- No system requires private conversation monitoring.
- All effects are limited, recorded and verifiable.
- These systems enhance the core roles rather than replace them.

**Supporting mechanics should create more interesting decisions, not more things players are obliged to do.**
