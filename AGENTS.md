# AGENTS.md

## Cursor Cloud specific instructions

Agentwork Console is a single-service app: a FastAPI backend (`app.py`) that also
serves a static SPA from `static/`. There are no automated tests, linters, or CI
configured in this repo, and there is no build step (the SPA is plain
HTML/CSS/JS served as-is). "Running the app" is the only validation path.

### Running the dev server

The update script creates a `.venv` with the dependencies from
`requirements.txt`. Start the dev server with (see `README.md` for the original
Windows-oriented instructions):

```bash
AGENTWORK_HUB="$HOME/agentwork-hub" .venv/bin/uvicorn app:app --host 127.0.0.1 --port 8080
```

Then open http://127.0.0.1:8080/.

### Gotchas (non-obvious)

- **Set `AGENTWORK_HUB` to a Linux path.** `app.py` defaults the hub root to
  `E:/` (a Windows drive). On startup it `mkdir -p`s several folders under the
  hub, so with the default a literal directory named `E:` is created in the
  current working directory. Always export `AGENTWORK_HUB` to a real Linux path
  (e.g. `$HOME/agentwork-hub`) before running so hub state lives outside the repo.
- **The `powershell` process helpers fail gracefully on Linux.** The Agents/host
  process list and some session helpers shell out to `powershell`, which does
  not exist here. `GET /api/overview` and `GET /api/sessions` return a process
  entry like `{"name":"error","status":"[Errno 2] ... 'powershell'"}`. This is
  expected on Linux/cloud (README notes process/session helpers are
  Windows-only) and does not block the UI or the rest of the API.
- **Optional hub content is absent by default.** Crew (`registry.yaml`),
  `MASTER_PLAN.md`, and `COMPLIANCE.md` live under the hub and are not part of
  this repo, so those panels show empty/None until a populated hub is provided.

### Smoke test (core functionality)

The "agent emit" APIs are the core write path and are the quickest way to prove
the app works end to end:

```bash
curl -X POST http://127.0.0.1:8080/api/events \
  -H 'Content-Type: application/json' \
  -d '{"agent":"claude","kind":"step","title":"hello","status":"running"}'
curl -X POST http://127.0.0.1:8080/api/tokens \
  -H 'Content-Type: application/json' \
  -d '{"agent":"claude","model":"opus","tokens_in":1200,"tokens_out":340,"cost_usd":0.021}'
curl http://127.0.0.1:8080/api/events   # posted event should read back
```
