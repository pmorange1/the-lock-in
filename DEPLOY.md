# Deploy The Lock-In (API + Archivist Companion)

The repo includes:

- **Engine** — pure Python game master toolkit (already in repo root)
- **API** — `api/main.py` (FastAPI; serves `/api/*` and the Companion UI at `/`)
- **UI** — `web/` (Archivist Companion). If missing after clone, use the companion zip from the project artifacts or copy from a full checkout.
- **Streamlit** — `gm_dashboard/` alternative GM surface

## One-click: Render

1. Go to [render.com](https://render.com) → **New** → **Blueprint**
2. Connect `pmorange1/the-lock-in`
3. Render reads `render.yaml` and deploys a free Python web service
4. Open the service URL → Archivist Companion at `/`, API docs at `/docs`, health at `/health`

Or: **New Web Service** → connect repo →

- Build: `pip install -r requirements.txt`
- Start: `uvicorn api.main:app --host 0.0.0.0 --port $PORT`

## One-click: Railway

1. [railway.app](https://railway.app) → **New Project** → **Deploy from GitHub**
2. Select `the-lock-in`
3. Railway uses `Dockerfile` / `railway.toml`
4. Generate a domain → open it

## Docker (any host)

```bash
docker build -t the-lock-in .
docker run -p 8000:8000 the-lock-in
# http://localhost:8000
```

## Local full stack

```bash
pip install -r requirements.txt
# optional: generate a game first
python start_fresh_game.py --seed 42 --case cotswolds
uvicorn api.main:app --reload --port 8000
```

## Notes

- Game artifacts (`scenario.json`, schedules, etc.) are created at runtime on the server filesystem. On free tiers the disk may be ephemeral — regenerate a game after redeploys.
- For a private GM-only deploy, put basic auth in front (Cloudflare Access, Render identity, etc.).
- Companion sample data lives in `web/data.json`; rebuild after `start_fresh_game` when you add a data builder script.
