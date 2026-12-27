# THE LOCK-IN — ROLE AND ABILITY SPECIFICATION

**Version:** 1.0  
**Status:** Design specification — some mechanics provisional  
**Branch:** `v2-foundation`  
**Last updated:** 27 December 2026

---

## 1. Purpose

This document defines the intended role and ability system for The Lock-In.

It establishes:
- The purpose of every role.
- The information available to each role.
- Role objectives and achievement criteria.
- Ability behaviour and restrictions.
- Role interactions and counterplay.
- Duplicate-role requirements.
- Archivist interactions.
- Scenario validation requirements.

The objective is to ensure that every role contributes meaningfully to the social experiment without making any role essential to solving the mystery.

This document describes the intended design, not a claim that every ability is implemented.

---

## 2. Fundamental role principles

Every role must:

1. Have a clear purpose.
2. Be understandable to a new player.
3. Create meaningful choices.
4. Contribute to the social experience.
5. Have an achievable objective.
6. Have appropriate limitations.
7. Have counterplay where its ability affects other players.
8. Use independently verifiable scoring criteria.
9. Avoid dependence on private message monitoring.
10. Remain relevant without being essential to the mystery.

No role should:
- Automatically solve the mystery.
- Have unrestricted access to information.
- Have permanent immunity.
- Override mandatory game rules.
- Award points simply for activity.
- Require another specific player to cooperate.
- Be able to rewrite established facts.

---

## 3. Role objective structure

Every guest role has a two-point objective.

The objective contains two distinct stages:

- Stage 1: one point.
- Stage 2: one point.

Each stage must have its own qualifying event or independently verifiable outcome.

| Result | Points |
|---|---:|
| Both stages completed | 2 |
| One stage completed | 1 |
| Neither stage completed | 0 |

A qualifying event cannot be reused to farm the same achievement.

The central scoring system must validate all qualifying events.

---

# PART A — GUEST ROLES

## 4. Killer

### Purpose

The Killer is responsible for the murder and must conceal their responsibility while influencing the House.

The Killer should be capable of meaningful deception without receiving automatic protection from discovery.

### Knowledge

The Killer receives:
- Their identity as the Killer.
- The canonical facts relevant to their actions.
- Their scenario-defined motive.
- Their authorised bluff material.

The Killer does not receive immunity from evidence or investigation.

### Objective

Two materially different false accounts concerning separate established murder-related facts.

| Stage | Requirement | Points |
|---|---|---:|
| 1 | Deliver one qualifying false account concerning an established murder-related fact | 1 |
| 2 | Deliver a second materially different false account concerning a separate established fact | 1 |

Repeated versions of the same lie do not qualify.

### Proposed bluff allowance

The current proposal is:

- One shared plausible bluff.
- One innocent alternative explanation.

Both are authored before the game.

The Killer chooses whether and when to use them.

Bluffs must not contradict mandatory disclosures or change canonical facts.

This allowance remains subject to specification and balance testing.

### Limitations

The Killer:
- Cannot rewrite evidence.
- Cannot prevent all discovery.
- Cannot receive automatic vote protection.
- Cannot claim immunity from role abilities.
- Cannot create unlimited new canonical facts.

### Counterplay

Potential counterplay comes from:
- Investigator.
- Witness.
- Lookout.
- Confidant.
- Insider.
- Protector.
- Mediator.

No single role should automatically expose the Killer.

---

## 5. Blackmailer

### Purpose

The Blackmailer uses established secrets to exert pressure and obtain concessions.

The role should create negotiation, fear, leverage and difficult decisions.

### Knowledge

The Blackmailer receives scenario-defined secret information with clear boundaries.

The secrets must be established within the scenario.

### Objective

| Stage | Requirement | Points |
|---|---|---:|
| 1 | Use one established secret in a qualifying demand seeking a specific concession | 1 |
| 2 | Use a different established secret in a separate demand seeking a distinct concession | 1 |

### Ability principles

A demand must identify:
- The information being used.
- The requested concession.
- The intended target.
- Any relevant condition or deadline.

### Limitations

The target may:
- Accept.
- Reject.
- Negotiate.
- Ignore.
- Challenge the demand.

Refusal carries no automatic penalty.

The Blackmailer cannot:
- Invent established secrets.
- Force participation.
- Claim a concession was made when it was not.
- Repeatedly use the same secret to farm progress.

### Counterplay

- Confidant may control voluntary disclosure of confidence information.
- Mediator may offer a structured alternative.
- Insider or other players may challenge the underlying information.
- The target may refuse or negotiate.

Blackmailer demands must not automatically double-count Archivist Corrupt agenda achievements.

---

## 6. Protector

### Purpose

The Protector controls eligible disclosure opportunities and helps players manage exposure.

The role creates tension between protecting information and allowing the House to discover the truth.

### Knowledge

The Protector receives information about eligible disclosures and the rules governing their intervention.

### Objective

| Stage | Requirement | Points |
|---|---|---:|
| 1 | Use Shield a Disclosure to delay or soften one eligible disclosure | 1 |
| 2 | Use a separate intervention to redirect another eligible disclosure from House publication to authorised private delivery | 1 |

### Ability: Shield a Disclosure

The Protector may affect an eligible discretionary disclosure.

The exact permitted delay and softening rules must be scenario-defined.

A softened disclosure must remain accurate.

### Ability: Redirect a Disclosure

The Protector may redirect an eligible disclosure to predefined authorised recipients rather than House publication.

### Limitations

The Protector cannot:
- Permanently suppress information.
- Alter canonical facts.
- Affect mandatory disclosures.
- Control voluntary player disclosures.
- Reuse one disclosure to complete both stages.

Every intervention must have a defined duration, recipient and expiry.

### Counterplay

- Alternative discovery routes.
- Other authorised information sources.
- Archivist procedural rules.
- Expiry of the intervention.

Mandatory disclosures always take priority over discretionary protection.

---

## 7. Witness

### Purpose

The Witness possesses genuine eyewitness information that can help the House reconstruct events.

The role contributes direct observation rather than general investigation.

### Knowledge

The Witness receives a finite scenario-authored eyewitness account.

It must distinguish:
- What was directly observed.
- What was not observed.
- What remains uncertain.
- What is interpretation rather than fact.

### Objective

| Stage | Requirement | Points |
|---|---|---:|
| 1 | Share one established eyewitness detail in a qualifying interaction | 1 |
| 2 | Share a different established eyewitness detail in a separate qualifying interaction | 1 |

### Limitations

The Witness:
- Cannot invent observations.
- Cannot turn uncertainty into certainty.
- Is not automatically required to disclose everything.
- Cannot repeatedly use the same detail to farm progress.

### Counterplay

Players may:
- Compare the account with other evidence.
- Challenge an interpretation.
- Seek corroboration.
- Investigate contradictions.

The Archivist cannot subjectively certify whether the Witness is telling the truth.

---

## 8. Rumourmonger

### Purpose

The Rumourmonger spreads and develops rumours that influence the House.

The role explores the distinction between information, interpretation and belief.

### Knowledge

The Rumourmonger receives a prepared scenario-authored rumour.

The rumour must have a defined relationship to the underlying truth.

### Objective

| Stage | Requirement | Points |
|---|---|---:|
| 1 | Share the prepared rumour in a qualifying interaction | 1 |
| 2 | Develop it using a separate scenario-provided detail in another qualifying interaction | 1 |

### Ability principles

The developed rumour must introduce a distinct scenario-supported element.

Simply rewording or repeating the original rumour does not qualify.

### Limitations

Rumours:
- Are not official evidence.
- Do not become facts through repetition.
- Cannot rewrite the mystery.
- Cannot receive automatic credibility.

### Counterplay

- Investigator may test contradictions.
- Witness may provide direct observations.
- Insider may provide established context.
- Archivist Insight may direct attention to an established contradiction without confirming the rumour.

---

## 9. Frame Artist

### Purpose

The Frame Artist creates misleading material that influences how other players interpret events.

The role should create uncertainty without compromising evidence integrity.

### Knowledge

The Frame Artist receives:
- Authorised artefact construction rules.
- Available scenario templates.
- Relevant planting opportunities.
- The boundaries of permitted deception.

### Objective

| Stage | Requirement | Points |
|---|---|---:|
| 1 | Create and plant a valid original misleading artefact | 1 |
| 2 | Use that artefact separately in a qualifying interaction | 1 |

### Ability principles

Permitted misleading material may use:
- Selective emphasis.
- Ambiguity.
- Incomplete accounts.
- Plausible but incorrect interpretations.

Every artefact must have:
- A unique identity.
- A recorded creator.
- A recorded creation event.
- A recorded planting event.
- A permanent provenance history.

### Limitations

The Frame Artist cannot:
- Rewrite canonical facts.
- Alter official evidence.
- Impersonate the system.
- Remove provenance.
- Present an unauthorised artefact as verified evidence.

### Counterplay

Investigation of provenance and comparison with established evidence may expose misleading material.

The Archive must preserve the artefact's complete history.

---

## 10. Lookout

### Purpose

The Lookout observes behaviour and identifies patterns that may be socially significant.

The role contributes behavioural information rather than direct eyewitness murder evidence.

### Knowledge

The Lookout receives scenario-supported behavioural observations.

### Objective

| Stage | Requirement | Points |
|---|---|---:|
| 1 | Share one distinct genuine behavioural observation in a qualifying interaction | 1 |
| 2 | Share another distinct observation in a separate qualifying interaction | 1 |

### Limitations

The Lookout:
- Cannot claim that behaviour proves guilt.
- Cannot invent observations.
- Must distinguish observation from interpretation.
- Cannot repeatedly submit the same observation.

### Counterplay

Other players may:
- Offer alternative interpretations.
- Provide context.
- Compare observations.
- Challenge unsupported conclusions.

The Lookout observes behaviour; the Investigator connects evidence.

---

## 11. Confidant

### Purpose

The Confidant holds information entrusted by the victim.

The role explores trust, loyalty, selective disclosure and betrayal.

### Knowledge

The Confidant receives a finite set of scenario-defined confidence details.

Each detail must identify:
- Its source.
- Its information boundary.
- Whether it is fact, belief or uncertainty.
- Its unique identity.

### Objective

| Stage | Requirement | Points |
|---|---|---:|
| 1 | Use one distinct confidence detail in a qualifying interaction | 1 |
| 2 | Use another distinct confidence detail in a separate qualifying interaction | 1 |

### Ability principles

The player may choose to:
- Keep information confidential.
- Disclose part of it.
- Disclose it fully.
- Negotiate over disclosure.
- Use it selectively.

### Limitations

The system cannot:
- Force betrayal.
- Automatically expose confidence information.
- Inspect private conversations.
- Judge loyalty subjectively.

Only authorised gameplay events can validate objective progress.

---

## 12. Insider

### Purpose

The Insider possesses established social and institutional information that helps players understand the wider situation.

### Knowledge

The Insider receives a defined set of established facts from different social-information categories.

Potential categories include:
- Relationships.
- Historical disputes.
- Institutional arrangements.
- Social connections.

### Objective

| Stage | Requirement | Points |
|---|---|---:|
| 1 | Share one established fact from a qualifying information category | 1 |
| 2 | Share a different established fact from another category in a separate interaction | 1 |

### Limitations

The Insider:
- Does not receive unrestricted scenario access.
- Does not automatically know the solution.
- Cannot invent established facts.
- Cannot repeatedly use the same category or detail to farm progress.

### Counterplay

Other players may compare the Insider's information with evidence and independent accounts.

The Insider provides context, not automatic proof.

---

## 13. Investigator

### Purpose

The Investigator connects evidence and identifies inconsistencies.

The role rewards structured reasoning rather than simply collecting large quantities of information.

### Knowledge

The Investigator receives access to authorised evidence and investigative opportunities.

They do not automatically receive the solution.

### Objective

| Stage | Requirement | Points |
|---|---|---:|
| 1 | Submit a focused question connecting two distinct evidence items | 1 |
| 2 | Separately identify a pre-established inconsistency | 1 |

### Ability principles

A qualifying question must:
- Reference two distinct evidence items.
- Identify a meaningful relationship or uncertainty.
- Be focused enough to be evaluated.

An inconsistency must be defined in the scenario before the game.

### Limitations

The Investigator:
- Does not receive automatic confirmation of the Killer.
- Cannot generate unlimited scoring questions.
- Cannot treat an unverified theory as an established fact.
- Cannot bypass protected information rules.

### Counterplay

The Killer may use legitimate social deception.

Other players may offer alternative interpretations.

Archivist Insight may redirect attention but must never provide the Investigator's answer.

---

## 14. Kitty Thief

### Purpose

The Kitty Thief interacts with a significant stolen item and its custody.

The role introduces movement, possession, uncertainty and opportunities for negotiation.

### Knowledge

The Kitty Thief receives:
- An assigned stolen item.
- Its starting location.
- Its initial custodian.
- Permitted movement and interaction rules.

### Objective

| Stage | Requirement | Points |
|---|---|---:|
| 1 | Complete a qualifying recorded change to the item's custody or location | 1 |
| 2 | Use the item in a separate qualifying interaction | 1 |

### Ability principles

The item must have a unique identity and a traceable custody history.

The system must distinguish:
- Movement.
- Custody transfer.
- Return.
- Use.
- Discovery.

### Limitations

The Kitty Thief cannot:
- Claim unrecorded custody changes.
- Repeat movement to farm points.
- Rewrite the item's history.
- Create unlimited duplicate items.

### Counterplay

Other players may discover, challenge or negotiate over custody.

The Archive preserves the complete provenance history.

---

## 15. Fraud Partner

### Purpose

The Fraud Partner participates in an established scheme and uses information about its different parts to advance their interests.

### Knowledge

The Fraud Partner receives a scenario-defined scheme containing distinct details and opportunities.

### Objective

| Stage | Requirement | Points |
|---|---|---:|
| 1 | Disclose or partially disclose one established scheme detail | 1 |
| 2 | Use a different scheme detail in a separate interaction to advance another part of the scheme | 1 |

### Limitations

The scheme must:
- Be established in the scenario.
- Have defined component details.
- Offer more than one possible route.
- Avoid compulsory cooperation.

The Fraud Partner is not automatically the Killer.

### Counterplay

Players may investigate the scheme, negotiate over disclosure or use other established information to challenge it.

---

## 16. Double-Dealer

### Purpose

The Double-Dealer manages conflicting promises and competing loyalties.

The role explores the consequences of making commitments to different people.

### Knowledge

The Double-Dealer receives two distinct scenario-defined promises with clear terms.

### Objective

| Stage | Requirement | Points |
|---|---|---:|
| 1 | Use the first established promise in a qualifying interaction | 1 |
| 2 | Use the second conflicting promise in a separate qualifying interaction | 1 |

### Ability principles

The player may:
- Honour a promise.
- Renegotiate it.
- Disclose it.
- Abandon it.
- Use the conflict strategically.

### Limitations

The system must not:
- Force betrayal.
- Award points simply for being disloyal.
- Infer private agreements from private messages.
- Treat an unrecorded promise as an established gameplay event.

### Counterplay

Mediator may offer structured negotiation.

Other players may challenge conflicting commitments through authorised interactions.

---

## 17. Agitator

### Purpose

The Agitator creates pressure and encourages the House to confront difficult information.

The role should generate meaningful discussion rather than noise.

### Knowledge

The Agitator receives access to limited scenario-authored pressure opportunities.

### Objective

| Stage | Requirement | Points |
|---|---|---:|
| 1 | Trigger a valid prepared House pressure event | 1 |
| 2 | Complete a separate qualifying information interaction using a different established fact or contradiction | 1 |

### Limitations

Pressure events must:
- Be limited.
- Be scenario-authored.
- Have a clear purpose.
- Avoid compulsory participation.
- Avoid notification or activity farming.

### Counterplay

Mediator may offer a structured response.

Players may decline optional participation.

The Archivist cannot use pressure events to override mandatory rules.

---

## 18. Mediator

### Purpose

The Mediator creates structured opportunities for disagreement to be addressed.

The role is about process and negotiation, not forcing agreement.

### Knowledge

The Mediator receives the information needed to identify the relevant parties and the issue suitable for mediation.

### Objective

| Stage | Requirement | Points |
|---|---|---:|
| 1 | Offer two parties a structured opportunity to state their positions | 1 |
| 2 | Present both parties with a documented proposal containing specific terms | 1 |

### Ability principles

A proposal must identify:
- The issue.
- The proposed terms.
- Each party's contribution.
- Expected benefits.
- Relevant duration or conditions.

### Limitations

Participation is voluntary.

Either party may:
- Accept.
- Reject.
- Decline.
- Withdraw.
- Negotiate.

The Mediator is scored for completing the valid process, not for forcing agreement.

Private conversation contents are never required for validation.

---

# PART B — THE ARCHIVIST

## 19. The Archivist's role

The Archivist is an active participant with a separate agenda and scoring system.

The Archivist influences the conditions under which the House plays.

They do not control the truth or determine the winner.

The Archivist has institutional knowledge and shared powers but must obey the same published rules regardless of agenda.

---

## 20. Hidden agendas

The five agendas are:

1. Loyal.
2. Corrupt.
3. Chaotic.
4. Self-interested.
5. Vengeful.

Guests are not told which agenda is assigned.

The agenda influences the Archivist's objectives and incentives.

It does not grant exclusive abilities.

### 20.1 Loyal

The Loyal Archivist seeks to protect institutional integrity and fair access to legitimate opportunities.

### 20.2 Corrupt

The Corrupt Archivist seeks to use legitimate institutional authority for personal advantage.

They cannot fabricate facts or create unauthorised obligations.

### 20.3 Chaotic

The Chaotic Archivist seeks to introduce and exploit meaningful, rule-compliant complications.

They cannot disable mandatory gameplay or remove fundamental player rights.

### 20.4 Self-interested

The Self-interested Archivist seeks to protect established personal interests and secure measurable advantages.

The scenario must establish the relevant stake before the game begins.

### 20.5 Vengeful

The Vengeful Archivist seeks accountability for established wrongdoing.

They cannot force a confession, guilty verdict or particular player response.

---

## 21. Archivist objective and scoring structure

The Archivist has a maximum of six points.

| Component | Maximum |
|---|---:|
| Agenda objectives | 2 |
| Strategic judgement | 2 |
| Consequence management | 2 |
| **Total** | **6** |

Each component contains two distinct one-point achievements.

The detailed criteria remain provisional until the scoring specification is completed.

No points are awarded simply for:
- Routine compliance.
- Sending announcements.
- Spending resources.
- Performing the maximum number of actions.
- Remaining online.

---

## 22. Shared Archivist abilities

All agendas use the same shared action catalogue.

The categories are:

1. Information releases.
2. Evidence interventions.
3. House announcements.
4. Challenges and opportunities.
5. Major interventions.
6. Structured interactions.

The exact ability definitions, costs, limits and expiry rules are maintained in the Archivist specification and scoring documentation.

No agenda-exclusive powers are permitted.

---

## 23. Archivist Insight

Insight is an optional investigative prompt.

It may direct attention towards established information or a predefined investigative opportunity.

It cannot:
- Introduce new facts.
- Reveal the Killer.
- Reveal the motive.
- Supply an Investigator's answer.
- Confirm a rumour.
- Manufacture evidence.
- Reveal protected information.

Insight is scenario-authored and subject to daily limits and resource costs.

---

# PART C — CROSS-ROLE INTERACTIONS

## 24. Knowledge balance

No role should possess the complete solution.

Information must be distributed so that:
- Different roles contribute different perspectives.
- Multiple routes lead to important conclusions.
- Cooperation is valuable but not compulsory.
- Inactive players do not permanently block discovery.
- No role has an automatic advantage over every other role.

---

## 25. Important role interactions

| Interaction | Design requirement |
|---|---|
| Killer / Investigator | Deception must remain possible, but evidence can still be connected |
| Killer / Witness | Eyewitness details provide potential counterplay without automatic exposure |
| Killer / Lookout | Behavioural observations may challenge accounts but do not prove guilt |
| Blackmailer / Confidant | Secrets create negotiation without forced disclosure |
| Blackmailer / Mediator | Structured negotiation provides an alternative to coercion |
| Protector / Archivist | Protection applies only to eligible discretionary disclosures |
| Rumourmonger / Investigator | Rumours may be tested against established facts |
| Frame Artist / Investigator | Provenance and evidence comparison provide counterplay |
| Agitator / Mediator | Pressure may create a need for structured negotiation |
| Kitty Thief / Investigator | Custody records and evidence may reveal inconsistencies |
| Fraud Partner / Blackmailer | Scheme information and coercive demands remain distinct |
| Double-Dealer / Mediator | Conflicting commitments may create mediation opportunities |
| Insider / Investigator | Context can support evidence-based reasoning |
| Witness / Lookout | Direct observation and behavioural observation remain distinct |

These are design relationships, not automatic ability triggers.

---

## 26. Ability conflict rules

Every ability that materially changes another player's options must have:

- A defined target.
- An eligibility rule.
- A defined effect.
- A duration or expiry.
- A limit.
- A recorded event.
- Appropriate counterplay.

The following rules apply:

1. No absolute immunity.
2. No permanent suppression.
3. No cancellation without a defined rule.
4. No unlimited stacking.
5. No overriding mandatory game rules.
6. No rewriting canonical facts.
7. No hidden subjective adjudication.

A central conflict-resolution system must determine the order in which competing actions are applied.

The exact priority for every conflict must be defined in the implementation specification.

---

## 27. Duplicate roles

Duplicate roles are permitted only when the scenario explicitly supports them.

Each duplicate must receive distinct:
- Knowledge.
- Objective opportunities.
- Personal ambition.
- Relevant ability assignments.

The system must test whether duplicates create:
- Excessive information access.
- Unlimited ability stacking.
- Repeated scoring opportunities.
- Unfair protection.
- A single dominant strategy.

High-risk duplicate combinations include:
- Multiple Investigators.
- Multiple Witnesses.
- Multiple Protectors.
- Multiple Frame Artists.
- Multiple Blackmailers.

These combinations require explicit scenario validation.

---

## 28. Role combinations

The scenario validator must assess the complete cast.

Examples of combinations requiring particular attention:

- Investigator and Witness.
- Investigator and Insider.
- Lookout and Witness.
- Rumourmonger and Agitator.
- Blackmailer and Confidant.
- Frame Artist and Rumourmonger.
- Protector and Archivist.
- Mediator and Double-Dealer.
- Multiple roles with access to the same information.

The objective is not to prevent useful combinations.

It is to ensure that combinations do not remove meaningful uncertainty or make other roles irrelevant.

---

## 29. Scenario-specific role information

Every role must be supported by scenario-authored information.

The scenario must define:
- What the role knows.
- What it does not know.
- What it may discover.
- Which information it may disclose.
- Which abilities it may use.
- Which events validate its objectives.
- Which opportunities exist if another player is inactive.

The system must not invent missing scenario facts during gameplay.

---

## 30. Technical validation requirements

The implementation must validate role actions on the server.

A qualifying event must be:
- Associated with the correct game.
- Associated with an authenticated participant.
- Permitted for that participant's role.
- Permitted in the current game state.
- Based on authorised scenario information.
- Unique where required.
- Recorded in the authoritative event history.

Client-submitted claims must not be treated as proof.

The scoring engine must consume trusted event records rather than private conversation content.

---

## 31. Outstanding design decisions

The following require further specification or testing:

1. Exact Killer bluff wording, limits and use conditions.
2. Exact Protector delay, softening and recipient rules.
3. Exact Frame Artist artefact construction and planting rules.
4. Exact Investigator question validation.
5. Exact Kitty Thief custody and item-use events.
6. Exact Blackmailer demand and concession validation.
7. Exact Double-Dealer promise-recording process.
8. Exact Mediator proposal format and event validation.
9. Exact ability conflict priority.
10. Duplicate-role limits by scenario.
11. Full role-combination stress testing.
12. Archivist objective and scoring criteria.
13. Full ability costs, duration and counterplay.

These must be resolved before the relevant mechanics are treated as implementation-ready.

---

## 32. Definition of success

The role system succeeds when:

- Every role has a distinct purpose.
- Every role creates meaningful choices.
- No role is essential to solving the mystery.
- No role automatically determines the outcome.
- Players can understand their abilities.
- Objectives are achievable and objectively validated.
- Role combinations remain fair.
- Abilities have meaningful limits and counterplay.
- The Archivist is an active participant without controlling the winner.
- The full cast creates a compelling social experiment.

**Roles should create different ways to influence the story, not different ways to bypass the game.**
