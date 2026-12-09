# The Lock-In — UI Layer

## Archivist Companion (web/)

Modern GM dashboard matching the Lovable design language, wired to the engine.

```bash
# Static only
cd web && python3 -m http.server 8765

# Full stack (API serves UI + engine)
pip install -r requirements.txt
uvicorn api.main:app --reload --port 8000
# open http://localhost:8000
```

## FastAPI (`api/`)

Thin adapter over the pure-Python engine. Also serves `web/` at `/`.

## Streamlit GM dashboard (`gm_dashboard/`)

```bash
pip install -r gm_dashboard/requirements.txt
streamlit run gm_dashboard/app.py
```

## One-click deploy

- **Render:** Connect this repo → uses `render.yaml`
- **Railway:** Connect this repo → uses `Dockerfile` / `railway.toml`

Health check: `GET /health`
