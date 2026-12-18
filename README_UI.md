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

## Styles

Both apps share one design system. Load order is the same in each page:

| File | What it holds |
| --- | --- |
| `web/shared/css/tokens.css` | Palette, type, spacing, radii and the context variables |
| `web/shared/css/base.css` | Reset, page background, headings, small utilities |
| `web/shared/css/components.css` | Buttons, fields, cards, tags, sheets/modals, toast, tab bar |
| `web/css/gm.css` | Archivist desk only |
| `web/player/css/player.css` | Player app only |

One rule keeps contrast right: **night** surfaces are navigation and status,
**paper** surfaces are anything you read or fill in. Components read context
variables (`--fg`, `--fg-2`, `--field-bg`, `--btn-bg`…) that flip inside paper
surfaces, so the same button or field works on either. Avoid `!important` and
inline `style=""`; `[hidden]` is the only global override.

## One-click deploy

- **Render:** Connect this repo → uses `render.yaml` (attach a persistent disk and set `DATA_DIR`, or games and accounts reset on every deploy)
- **Railway:** Connect this repo → uses `Dockerfile` / `railway.toml`

Health check: `GET /health`
