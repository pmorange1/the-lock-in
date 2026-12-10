# Replayability variations (`variations.py`)

Groups who play more than once learn the classic night: the murder is always at 23:14, toxicology always lands on Day 2 evening, the coaster always arrives on Day 3. Four variations now change from game to game, on top of the role draw. All four are drawn **after** every existing random draw, so a given seed still produces the same roles, door plan, secrets and PINs as before.

| Variation | Options | Where players notice it |
| :-- | :-- | :-- |
| Night clock | 13 starts: the whole night shifted −45 to +15 minutes in 5-minute steps | Every night time in every message: door logs, dossiers, the reveal |
| Murder method | Dosed glass, switched glass, poisoned rim, poisoned ice | Toxicology item, the sound on the victim's phone mic, one private clue, the Killer's own account |
| Release plan | Classic, Physical first, Digital first, Slow burn | Which day and hour each evidence item drops |
| Red herring | One innocent player × 4 footprints (browser search, washed glass, raised voices, stairwell torch) | A public "red herring" evidence item and a private alibi in that player's dossier |

## 1. Night clock
- The engine keeps one canonical clock (23:14 is always "the moment"), so door logic, abilities and tests are unchanged.
- `skin.py` moves every time between 21:30 and 01:59 by the game's `clock_offset` when text is rendered. Daytime schedule times (09:30, 12:00–13:00, 17:00, 20:30, 21:00) never move.
- Durations are preserved (the blackout is still twelve minutes, the Wi-Fi twist still counts real minutes).
- The latest start is +15 so the body is always found before midnight, which every case's cold open promises.
- Times a player types (Lookout's Hallway Watch, Lock Specialist's Sensor Ping) are read on the game's clock and converted back with `to_canonical()`. Error messages quote the game's clock.
- Rumour text is wrapped with `skin.verbatim()` so the player's words are never token-filled or shifted.
- Stored as `scenario["case"]["clock_offset"]`. Games saved before this change have no offset and play on the classic clock.

## 2. Murder method
| Method | Toxicology says | Phone mic hears | Private clue |
| :-- | :-- | :-- | :-- |
| Dosed glass (weight 3) | Poison dropped into the glass at 23:14 | a glass clink | the batch upstairs was clean; it went into the glass after 23:10 |
| Switched glass (2) | Poisoned glass is not the one the victim poured | two glasses set down | the victim's own glass had a chipped base; the one found did not |
| Poisoned rim (2) | Poison is a film on the rim; the drink is nearly clean | a fingertip squeak around a glass | the victim was still sipping happily at 23:12 |
| Poisoned ice (2) | Poison strongest in the meltwater; the ice tray is clean | a single ice cube dropping | one cloudy, darker ice cube in the freezer door at 22:40, gone by midnight |

- The private clue goes to the Keyholder if in play (as before), otherwise the first upstairs role in play (Record Keeper, Lookout, Witness, Fraud Partner, ...).
- Cases with `"vessel_switch": true` (Wedding) always use the switched glass, because their scenario bonus is about the switch.
- The method is not a scoring item. Day 5's final call asks for it as part of the evidence answer so the reveal lands.
- Stored as `scenario["variants"]["murder_method"]`. Older games fall back to the case flag.

## 3. Release plan
| Plan | Day 2 | Day 3 | Day 4 |
| :-- | :-- | :-- | :-- |
| Classic | Door 1, Door 2, toxicology | coaster, glove, envelope, PIN puzzle, red herring, twist | Wi-Fi, draft |
| Physical first | Door 1, coaster, glove, envelope, red herring | Door 2, toxicology, PIN puzzle, twist | Wi-Fi, draft |
| Digital first | Door 1, Door 2, Wi-Fi | toxicology, PIN puzzle, red herring, twist | coaster, glove, envelope, draft |
| Slow burn | Door 1, toxicology, red herring | Door 2, PIN puzzle, Wi-Fi, twist | coaster, glove, envelope, draft |

Rules every plan keeps: Door 1 opens Day 2 at 09:30; the unsent draft (the motive) lands Day 4; Door 2 comes before the PIN puzzle; the twist never arrives before the item it is about (it moves to 20:00 that day if needed). Evidence numbers (E1, E2, ...) follow release order. Stored as `scenario["release_plan"]`.

## 4. Red herring
- One player who is not the Killer or the Archivist carries an innocent but suspicious footprint, published as its own evidence item tagged `red herring` (players never see the tag).
- Players the evidence does not already point at are three times as likely to be picked, so suspicion spreads out rather than piling onto the usual suspects.
- The stairwell torch (23:15) is never given to someone who was below Door 1 at that minute.
- Their dossier gets the true, innocent explanation; the Archivist file and the Day 5 reveal both name it. It adds +1 to that player's suspicion score in the Archivist's run tips.
- Stored as `scenario["red_herring"] = {"role", "kind"}`.

## Forcing a variation
`build_scenario(..., forced={"murder_method": "ice", "clock_offset": -20, "release_plan": "slow_burn", "red_herring": {"role": "witness", "kind": "search"}})`. These keys are not passed to the night planner, so they never weaken its consistency filters.

## Also fixed
The player and GM evidence endpoints (`/api/public/evidence`, `/api/games/current/evidence`, `web/data.json`) returned evidence text with raw `<<tokens>>`. They now fill the case words and apply the night clock, like every other message.

## Tests
`selftest.py` checks every one of the 2,000 runs for: method text in toxicology and the mic line; release order, numbering and the twist/subject rule; the red herring's public item and private alibi; Door 1 log times on the game's clock; daytime schedule times unchanged. It also round-trips every night minute for every offset, checks a typed Hallway Watch time and its error message, checks a rumour keeps the player's exact words, and asserts every method, plan, footprint and offset appears.
