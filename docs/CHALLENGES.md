# Daily and signature challenges (optional)

Switched on per game in GM Setup ("Daily challenges"). Off by default; games without it play exactly as before.

## Settled rules

| Rule | Setting | Why |
| --- | --- | --- |
| Rewards per player | **2 per game**, and **at most 1 lead** (Insight) | Keeps challenges a nudge, not a second evidence track. |
| Killer and Shields | **The Killer can never hold a Shield.** A Shield reward becomes a refreshed daily power instead. | A Shield would let the Killer cancel the naming that solves the case. |
| Visibility | **Answers are posted to the case feed by default.** | Challenges should create table talk. |
| First case pack | **Wedding** is listed first and is the default case. | Recommended for the first playtest. |

## What posts where

| Challenge | Goes to |
| --- | --- |
| Day 1 Anonymous note | Case feed, unsigned |
| Day 2 Pass a clue | **Privately** to the chosen guest (it is a private message by design) |
| Day 3 Pair two guests | Case feed, signed |
| Day 4 Public statement | Case feed, signed |
| Day 5 Vouch for someone | Case feed, signed |
| Signature moves | Case feed (anonymous or signed), except the Blackmailer's note, which goes privately to one guest |

Taking part or skipping is never shown to anyone. A case pack may override a day's wording in `cases/<id>.json` under `"challenges"`, and may set `"public": false` on a day to keep it private.
