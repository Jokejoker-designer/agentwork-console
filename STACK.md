# AI OS Dashboard — stack map (curated repos)

## Why :8080 refused before

| Port | Service |
|------|---------|
| **8080** | **Agentwork Console v2** (ops UI) — primary |
| 8081 | MAF DevUI (optional) |
| ~~8080~~ | Old console port (retired) |

Open: **http://127.0.0.1:8080/**

---

## What Console v2 includes now

| Tab | Capability |
|-----|------------|
| Timeline | Codex-style steps/commands + x16 crew |
| **Flow** | **Langflow-inspired** palette + canvas + Playground (local JSON flows) |
| Graph | Obsidian-like knowledge graph (vis-network) |
| Design | Open Design 14-role UI crew |
| Sessions live | Claude/Codex/Grok host processes + registered sessions |
| Tokens | Ledger in/out/cost by agent + manual log |
| Workspace | File reader (E:\), media preview, allowlisted terminal, browser bookmarks |
| Stack / Repos | Integration map (Langflow · LobeHub · MAF · …) |

---

## Curated repos → how they plug in

### 1. Core orchestration

| Repo | Role next to AGENTWORK |
|------|------------------------|
| [microsoft/agent-framework](https://github.com/microsoft/agent-framework) | **Installed** on `E:\standards\maf\.venv` — standard + DevUI |
| [langchain-ai/langgraph](https://github.com/langchain-ai/langgraph) | Optional graph engine for long workflows / HITL checkpoints |
| [crewAIInc/crewAI](https://github.com/crewAIInc/crewAI) | Map roles → TrustLayer x16 characters |

### 2. Visual graph (Obsidian-like)

| Repo | When to add |
|------|-------------|
| [Poolchaos/AgentForge](https://github.com/Poolchaos/AgentForge) | Drag-drop React Flow canvas |
| [Nuraj250/AgentMesh](https://github.com/Nuraj250/AgentMesh) | Cytoscape + Socket.IO realtime |
| [DahunHan/lattice](https://github.com/DahunHan/lattice) | Auto-scan project graph |
| Console Graph tab | **Now** — crew/session/event graph without extra install |

### 3. Chat + session ops

| Repo | When to add |
|------|-------------|
| [CopilotKit/open-multi-agent-canvas](https://github.com/CopilotKit/open-multi-agent-canvas) | ChatGPT-like multi-agent chat |
| [builderz-labs/mission-control](https://github.com/builderz-labs/mission-control) | Kanban + fleet + cost dashboards |
| [Onelevenvy/flock](https://github.com/Onelevenvy/flock) | Desktop harness + ReactFlow |

### 4. Observability / tokens

| Repo | When to add |
|------|-------------|
| [langfuse/langfuse](https://github.com/langfuse/langfuse) | Deep LLM traces & automatic token accounting |
| Console Tokens tab + `POST /api/tokens` | **Now** — manual/agent-emitted ledger on `E:\agents\tokens\` |

---

## Langflow lessons (applied, not cloned)

| Langflow concept | AGENTWORK |
|------------------|-----------|
| Component palette | `/api/flows/components` + tab Flow left rail |
| Workspace canvas | vis-network nodes (x16 / OD / HITL / I/O) |
| Playground | `POST /api/flows/{id}/playground` dry-run |
| Export JSON | `E:\agents\workflows\flows\*.json` |
| DESIGN doc | `E:\agents\ui-design\design-systems\langflow-DESIGN.md` |

Source org: https://github.com/langflow-ai

## Recommended build order

1. **Console v2** (done) — hub ops, live processes, tokens, files, graph  
2. **Flow tab** (done) — Langflow-inspired builder + templates  
3. **Langfuse** (self-host) — automatic token/trace fidelity  
4. **LangGraph or keep MAF** — production workflow engine  
5. **Open Multi-Agent Canvas or Mission Control** — chat/kanban UX  
6. **AgentForge / AgentMesh** — full React Flow drag-edge if needed  

---

## Agent emit APIs (for live monitoring)

```http
POST http://127.0.0.1:8080/api/events
POST http://127.0.0.1:8080/api/tokens
POST http://127.0.0.1:8080/api/sessions
```

```powershell
powershell -File E:\scripts\emit-agent-event.ps1 -Agent claude -Kind step -Title "..." -Status running
```
