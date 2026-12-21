# The Lock-In — Game Master Edition

A 5-day WhatsApp social-deduction murder mystery for **5 to 8 players: the Archivist (you) plus 4 to 7 investigators**.
The scripts generate everything; you send it by hand. Design spec: `docs/DESIGN_LOCK_IN.md`.

## What this version does
- **17 roles, drawn per run** from the player-count table. Evidence is generated only from roles that are in play. No clue is hard-coded across runs.
- **The Archivist holds a different role every game**, so nobody can learn which secret is theirs.
- **Emotional motives**: five per run (the affair, the stolen credit, the old wrong, the recording, the betrayal), revealed through an unsent draft and what the Killer was overheard doing.
- **Easier to follow**: every dossier opens with a one-line summary and what you want, the Day 1 rules explain the night in 60 seconds, and a Case Board recap goes out each evening.
- **4 case packs** (`wedding`, `cotswolds`, `chalet`, `offsite`). Start with **Wedding**: it is the default and the recommended first game, each with its own scenario bonus. Make your own: `CASE_GUIDE.md`.
- **Five-day structure**: orientation, core evidence, contradictions + Top Suspects (Day 3), uneven private intel + Evidence Challenge (Day 4), final debate, reveal and scores.
- **Fixed public scoring**, plus an Archivist with one of five hidden agendas.
- **Role abilities** resolved with one command (`ABILITIES.md`).

## Setup (5 min)
1. Edit `game_config.py`: players (the Archivist plus 4-7 others), phones (`+44...`), `ARCHIVIST_NAME`, `START_DATE`.
2. `python start_fresh_game.py --list-cases`, then `python start_fresh_game.py` (Wedding by default; `--case chalet` etc. for the others; add `--variant vengeful` to pick your agenda).
3. Read `archivist_master_file.txt`: the truth, cast, evidence provenance, who knows what.
4. Optional: `python selftest.py` (about 2,000 random runs plus full pipelines).

## During the game
| Task | Command |
| :-- | :-- |
| Next drops | `python dispatch_due_batch.py --next` |
| Collect what is due | `python dispatch_due_batch.py` (`--preview` does not mark sent) |
| Resolve an ability | `python ability.py use "Name" trace "#3"` |
| Office-hours limit | `python office_hours.py ask "Name"` |
| Day 3 suspects | `python soft_pressure.py suspects "Name" "A" "B"` |
| Day 4 challenge vote | `python soft_pressure.py challenge "Name" 4` |
| Day 5 reveal | `python wrap_up_day5.py` (queues the 21:00 reveal) |
| Day 5 scores | `python score.py init`, fill `final_sheet.json`, `python score.py calc` |

Soft-pressure drops fill themselves in at send time from what you recorded. DMs include a tap-to-send link when a phone is set.

## UI layer (Archivist Companion)

| Path | What |
|------|------|
| `api/` | FastAPI — engine API + serves Companion UI at `/` |
| `web/` | Archivist Companion (Lovable-style GM dashboard) |
| `DEPLOY.md` | One-click Render / Railway / Docker |
| `README_UI.md` | UI details |

```bash
pip install -r requirements.txt
python start_fresh_game.py --seed 42 --case cotswolds   # optional sample game
uvicorn api.main:app --reload --port 8000
# open http://localhost:8000
```

### One-click deploy
- **Render** — connect this repo (uses `render.yaml`)
- **Railway** — deploy from GitHub (uses `Dockerfile`)
- **Docker** — `docker build -t the-lock-in . && docker run -p 8000:8000 the-lock-in`

See **[DEPLOY.md](DEPLOY.md)** for step-by-step.

## Docs
`docs/` holds the design documents plus `GENERATION_RULES.md`, `SOFT_PRESSURE.md` and `SCENARIO_CONDITIONS.md`.
