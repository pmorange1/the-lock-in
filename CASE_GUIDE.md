# Case Guide

How to make or edit a case pack.

## Structure
Each case is a JSON under `cases/`.

Required keys: name, premise, locations, scenario_bonus, etc. See `_template.json` and existing packs.

## Existing packs
- cotswolds
- chalet
- wedding
- offsite

## Creating a new one
Copy `_template.json`, fill in the scenario details, test with `python start_fresh_game.py --case yourcase`.
