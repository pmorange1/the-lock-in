# The Lock-In — replacement frontend files

Replace these three files in your repository:
- `web/index.html`
- `web/app.js`
- `web/styles.css`

No backend files are changed. The UI uses the existing API routes in `api/main.py`.
Role assignment is deliberately not exposed as a manual control: the existing engine remains responsible for random draws and its role-balance / anti-combination rules.

After replacing the files, redeploy/restart the app and hard-refresh the browser. Start a new case from **New case**. Existing active game data remains in the repository unless you generate a new case.

The frontend expects the existing endpoints:
`/api/cases`, `/api/games`, `/data.json`, dossier, soft-pressure, abilities, and Day 5 reveal routes.
