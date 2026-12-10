# Generation rules (implements DESIGN_LOCK_IN section 4 and BALANCE.md)

Nothing major is hard-coded across runs. `scenario.py` draws roles, then derives the night, the logs and the public evidence from the roles that are actually in play.

## 1. The draw (`draw.py`)
1. Seats = every player, including the Archivist. The Killer is always drawn. The Archivist holds one random access or financial role (Router, Lock Specialist, Lookout, Keyholder, Kitty Thief, Skimmer, Fraud Partner or Blackmailer), so their secret and night footprint change every game.
2. Category counts come from the player-count table in BALANCE.md. One role per seat, so the table's minimums can exceed the seats at 7-8 players; the engine then relaxes the Access minimum first, then Wildcard, Information, Financial.
   Resulting mixes (Access / Financial / Information / Wildcard): 5p 2/1/1/0; 6p 2-3/1-2/1-2/0-2; 7p 2/2/1/1; 8p 2/2/2/1.
3. Roles are drawn inside each category. A case's scenario-bonus role is forced in when the count allows it.

## 2. Filters
- At most 2 noise roles (Frame Artist, Rumourmonger, Misinformed, Chaos Agent).
- No Double-Dealer with Chaos Agent at 6 players or fewer.
- Protector never protects the Killer; Blackmailer never targets the Killer; Double-Dealer's rival target is never the Killer.
- The Killer always has overlapping footprints: the Skimmer is always in play, so at least one non-Killer can own each tell.
- Consistency filter: at least one of Keyholder or Lock Specialist is in play (otherwise nobody explains the inner door).
- Public tells (Wi-Fi gap, coaster, glove finger) may point at the Killer at most twice per run.

## 3. The night plan (`scenario._plan`)
| Decision | Options (only from roles in play) |
| :-- | :-- |
| Door 2 method | `pin` (needs Keyholder) or `lock` (needs Lock Specialist: the 23:10 opening leaves the latch ajar). Both present: 3:2 |
| 23:10 second typist | Skimmer, Kitty Thief or the Killer scouting (only when a Lock Specialist exists) |
| Wi-Fi gap owner | Killer, Skimmer, plus Lock Specialist / Router / Kitty Thief if present |
| Coaster owner | Killer, Skimmer, plus Lock Specialist / Kitty Thief (planted) if present |
| Glove finger | only if a Kitty Thief exists: Kitty Thief, Killer (plant), Router (plant) |
| One-tap decoy | Keyholder (leaves on the Killer's tap) or Lock Specialist (follows the Skimmer in) or none |
| Killer exit | tailgate behind the Kitty Thief at 23:20; else a wedged door; else tailgate behind the Skimmer |
- With no Kitty Thief and no Lock Specialist the Killer must use the coaster (nobody else to follow).
- Without a Router the blackout is a power flicker. Without a Kitty Thief the missing money is the Skimmer's.

## 3b. Replayability variations (`variations.py`, see REPLAYABILITY.md)
Drawn after everything above: a night clock (−45 to +15 minutes), a murder method (dosed glass, switched glass, poisoned rim, poisoned ice), an evidence release plan (Classic, Physical first, Digital first, Slow burn) and one innocent red herring with its own evidence item.

## 4. Evidence rules
- Door 1 log is built tap by tap; extra people on one tap never appear in it.
- A public item exists only if its source exists (no glove or envelope without a Kitty Thief; no Router line without a Router).
- Every strong tell has two or more possible owners.
- Each item carries a reliability tag (reliable / red herring / planted / ambiguous) used by the Day 4 Evidence Challenge reveal.

## 5. Implementation decisions (please confirm)
- DESIGN_LOCK says "16 + Archivist": the pool lists 16 roles plus the Killer; both are implemented.
- The Archivist's role is random among eligible roles. Information and wildcard roles are excluded because they conflict with full knowledge.
- With no Skimmer, Kitty Thief or Lock Specialist the engine falls back to a coaster wedge set at the Killer's own 23:04 exit, so the night always works.
- The Killer's secret is their emotional motive (5 motives drawn per run); their knowledge is how they did it. Killer scoring: +3 not named, +2 the method stays secret, +1 the motive stays hidden, +1 scenario bonus. No double counting.
- The Killer also holds private notes about one other player's secret (the victim's notes).
- Scenario bonus: if achieved, every player scores +1 (Archivist too).
- Archivist scoring: agenda +2, own secret hidden +1, scenario bonus +1. The Archivist does not vote.
- A secret is exposed when `EXPOSURE_THRESHOLD` (default 2) other players correctly name it (game_config.py).
- Objective checks follow ROLES.md literally. Several are very easy for innocent roles by design (e.g. Router: "or not named Killer").
