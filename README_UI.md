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

## Shared theme

Both the Archivist desk (`web/index.html`) and the player app (`web/player/index.html`)
load `web/shared/lockin.css` last. It holds the shared palette, type, controls,
header and bottom tab bar, so change the look there first.

## One-click deploy

- **Render:** Connect this repo → uses `render.yaml` (attach a persistent disk and set `DATA_DIR`, or games and accounts reset on every deploy)
- **Railway:** Connect this repo → uses `Dockerfile` / `railway.toml`

Health check: `GET /health`
