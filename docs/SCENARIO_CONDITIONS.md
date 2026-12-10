# Scenario conditions (DESIGN_LOCK sections 6 and 8)

Each case pack announces one bonus on Day 1. If it is achieved every player scores +1.

| Case | Bonus | Required role | Resolved by |
| :-- | :-- | :-- | :-- |
| cotswolds | The group also correctly identifies who took the main kitty | Kitty Thief | majority of submissions name that player's secret |
| chalet | The group correctly names who created the blackout window | Router | majority name the Router's secret |
| offsite | The Fraud Partner is correctly identified (whether or not they are the Killer) | Fraud Partner | majority name their secret |
| wedding | The group realises the poison vessel was switched | none (the Killer always switches the glass in this case) | majority of submissions mention it (`mentions_bonus`) |

## Fallback
If the required role cannot fit the player count (Kitty Thief and Fraud Partner at 5 players), the run uses: *+1 if the group correctly explains how the Killer got through Door 2.* It is resolved by `mentions_bonus` and the Archivist file says so.

## Adding a case
Add `"bonus": {"key": ..., "requires": [roles], "text": ...}` to the case JSON. Keys `kitty_identified`, `blackout_creator` and `fraud_partner_identified` resolve from secret exposure; any other key resolves from `mentions_bonus`. Set `"vessel_switch": true` to force the switched-glass method every game; otherwise the method varies (docs/REPLAYABILITY.md).
