"""Railway/Render entrypoint — reads PORT from the environment (no shell expansion needed)."""
import os

import uvicorn

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run("api.main:app", host="0.0.0.0", port=port, proxy_headers=True)
