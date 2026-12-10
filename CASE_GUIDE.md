# Making a case pack

A case pack swaps the story's words without touching the evidence engine.

1. `python case_tools.py new mycase` copies the template to `cases/mycase.json`.
2. Edit the **values**; keep every key. Add a `bonus` block (see docs/SCENARIO_CONDITIONS.md).
3. `python case_tools.py check mycase` renders 25 test games and reports missing keys or unfilled tokens.
4. `python case_tools.py preview mycase` prints the Day 1 briefing and a dossier.
5. `python start_fresh_game.py --case mycase`.

## Grammar rules for values
- `lower` is read as "went down to **the basement**"; `his` is "his", "her" or "their".
- `cash_name` goes before "envelope": "cash kitty envelope". `hall_short` follows "the". `hall_adj` is the hyphenated form.
- `cold_open` must not assume any single role exists; end it with the money going missing.
- `lock2` may contain other tokens such as `<<pin_host>>`.
- `"vessel_switch": true` (top level) makes the Killer always swap the glass. Without it, the murder method is drawn each game (see docs/REPLAYABILITY.md).
