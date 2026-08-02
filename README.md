# Agentwork Console

Local multi-agent **ops workspace** UI (FastAPI + static SPA) for the [AGENTWORK](https://github.com/Jokejoker-designer) hub.

Default URL: **http://127.0.0.1:8080/**

Inspired by Codex timeline, Langflow-style Flow tab, LobeHub-style rail, TrustLayer x16 crew.

## Features

| Area | What you get |
|------|----------------|
| Home | KPI strip, quick actions, fleet snapshot |
| Flow | Langflow-inspired palette + playground (local JSON flows) |
| Agents | x16 TrustLayer characters + host process list |
| Chat | Multi-session chat / room ops (when hub sessions present) |
| Library | Per-system docs / images / prompts / skills |
| Workspace | Files, terminal allowlist, links preview |
| Graph / Timeline / Tokens | Ops observability |
| Settings | Theme, poll, folders, weights (stored client + optional server file) |

## Requirements

- Python 3.11+
- Windows recommended (process/session helpers); Linux/mac may work for API + UI subset
- Optional hub layout (see below)

## Quick start

```bash
git clone https://github.com/Jokejoker-designer/agentwork-console.git
cd agentwork-console
python -m venv .venv

# Windows
.venv\Scripts\activate
pip install -r requirements.txt

# Point at your hub root (folder with agents/, memory/, …)
set AGENTWORK_HUB=E:/
set PYTHONPATH=%CD%;%CD%\..

uvicorn app:app --host 127.0.0.1 --port 8080
```

Open http://127.0.0.1:8080/

Copy example settings if you want a server-side defaults file:

```bash
copy user-settings.example.json user-settings.json
```

## Environment

| Variable | Default | Meaning |
|----------|---------|---------|
| `AGENTWORK_HUB` | `E:/` | Hub root (`agents/`, `memory/`, `logs/`, …) |
| `PYTHONPATH` | — | Include this repo so `agentwork_runtime` imports resolve |

Minimal hub folders (created on start if missing under hub):

```text
{HUB}/agents/events
{HUB}/agents/traces
{HUB}/agents/workflows/flows
{HUB}/agents/sessions
{HUB}/agents/tokens
{HUB}/logs
```

Optional for full UX:

```text
{HUB}/agents/characters/registry.yaml   # x16 crew
{HUB}/memory/plan/MASTER_PLAN.md
{HUB}/standards/maf/COMPLIANCE.md
```

## Project layout

```text
agentwork-console/
  app.py                 # FastAPI backend
  static/                # SPA (index.html, app.js, styles.css)
  agentwork_runtime/     # helpers (sessions, library, projects, …)
  user-settings.example.json
  requirements.txt
  STACK.md               # design / stack notes
```

## Security notes

- This is a **local ops console**. Do not expose `:8080` to the public internet without auth and network controls.
- Terminal and workspace APIs are intended for a trusted machine.
- Do not commit `user-settings.json` with private paths or secrets.

## Related

- Microsoft Agent Framework concepts (agent, tools, session, middleware, HITL)
- TrustLayer x16 character crew (registry-driven multi-agent roles)

## License

Apache-2.0 (or as declared by the owner of this repository).

## Author

[@Jokejoker-designer](https://github.com/Jokejoker-designer)

## Design — Console v3

Detailed UX/UI layout specification (dark ops, rail + topbar + KPI + 14 tabs):

- [docs/UX-UI-SPEC-v3.md](docs/UX-UI-SPEC-v3.md)

The shipped GitHub tree is currently the FastAPI + static **ops console** (v2-compatible backend). The v3 React+Tailwind shell is specified in that doc for handoff / next rebuild.
