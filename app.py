"""
Agentwork Console v2 â€” multi-agent ops dashboard on :8080
- Timeline (Codex-style steps)
- Knowledge graph (crew / sessions / events)
- Live host agent processes
- Token ledger
- Workspace: files, terminal log, browser panel, media
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

HUB = Path(os.environ.get("AGENTWORK_HUB", "E:/"))
CHARACTERS = HUB / "agents" / "characters"
TRACES = HUB / "agents" / "traces"
WORKFLOWS = HUB / "agents" / "workflows"
FLOWS = WORKFLOWS / "flows"
EVENTS = HUB / "agents" / "events"
SESSIONS = HUB / "agents" / "sessions"
TOKENS = HUB / "agents" / "tokens"
JOURNAL = HUB / "memory" / "journal"
HANDOFFS = HUB / "memory" / "handoffs"
PLAN = HUB / "memory" / "plan" / "MASTER_PLAN.md"
COMPLIANCE = HUB / "standards" / "maf" / "COMPLIANCE.md"
INSTALL = HUB / "standards" / "maf" / "INSTALL_STATE.json"
REGISTRY = CHARACTERS / "registry.yaml"
CONSOLE_DIR = Path(__file__).resolve().parent
STATIC = CONSOLE_DIR / "static"
USER_SETTINGS = CONSOLE_DIR / "user-settings.json"
TERM_LOG = HUB / "logs" / "console-terminal.jsonl"

for d in (EVENTS, TRACES, WORKFLOWS, FLOWS, SESSIONS, TOKENS, HUB / "logs"):
    d.mkdir(parents=True, exist_ok=True)

# Bundled package first (repo checkout), then hub runtime
_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
RUNTIME = HUB / "agents" / "runtime"
if str(RUNTIME) not in sys.path:
    sys.path.insert(0, str(RUNTIME))

app = FastAPI(title="Agentwork Console", version="2.0.0")


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_text(path: Path, limit: int | None = None) -> str | None:
    if not path.exists():
        return None
    raw = path.read_text(encoding="utf-8-sig", errors="replace")
    if limit and len(raw) > limit:
        return raw[:limit] + "\n...(truncated)"
    return raw


def _read_json(path: Path) -> Any | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return None


def _load_registry() -> dict[str, Any]:
    try:
        import yaml  # type: ignore

        if not REGISTRY.exists():
            return {"characters": []}
        return yaml.safe_load(REGISTRY.read_text(encoding="utf-8")) or {}
    except Exception as e:
        return {"error": str(e), "characters": []}


def _list_json_files(folder: Path, pattern: str = "*.json", limit: int = 50) -> list[dict[str, Any]]:
    if not folder.exists():
        return []
    files = sorted(folder.glob(pattern), key=lambda p: p.stat().st_mtime, reverse=True)[:limit]
    out = []
    for f in files:
        st = f.stat()
        out.append(
            {
                "name": f.name,
                "path": str(f),
                "mtime": datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat(),
                "size": st.st_size,
                "data": _read_json(f),
            }
        )
    return out


def _list_md_tree(folder: Path, limit: int = 40) -> list[dict[str, Any]]:
    if not folder.exists():
        return []
    files = sorted(folder.rglob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True)[:limit]
    out = []
    for f in files:
        st = f.stat()
        out.append(
            {
                "name": f.name,
                "rel": str(f.relative_to(folder)).replace("\\", "/"),
                "path": str(f),
                "mtime": datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat(),
                "size": st.st_size,
            }
        )
    return out


def _load_events(limit: int = 200) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    stream = EVENTS / "stream.jsonl"
    if stream.exists():
        for line in stream.read_text(encoding="utf-8-sig", errors="replace").splitlines()[-limit:]:
            line = line.strip()
            if not line:
                continue
            try:
                events.append(json.loads(line))
            except Exception:
                continue
    for f in sorted(EVENTS.glob("evt-*.json"), key=lambda p: p.stat().st_mtime)[-limit:]:
        data = _read_json(f)
        if isinstance(data, dict):
            events.append(data)
    seen: set[str] = set()
    uniq: list[dict[str, Any]] = []
    for e in events:
        eid = str(e.get("id") or e.get("event_id") or json.dumps(e, sort_keys=True)[:80])
        if eid in seen:
            continue
        seen.add(eid)
        uniq.append(e)
    uniq.sort(key=lambda x: x.get("ts") or x.get("timestamp") or "", reverse=True)
    return uniq[:limit]


def _token_ledger_path() -> Path:
    return TOKENS / "ledger.jsonl"


def _load_token_entries(limit: int = 500) -> list[dict[str, Any]]:
    path = _token_ledger_path()
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines()[-limit:]:
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except Exception:
            continue
    return list(reversed(rows))


def _token_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_agent: dict[str, dict[str, float]] = {}
    total_in = total_out = total_cost = 0.0
    for r in rows:
        agent = str(r.get("agent") or "unknown")
        tin = float(r.get("tokens_in") or 0)
        tout = float(r.get("tokens_out") or 0)
        cost = float(r.get("cost_usd") or 0)
        total_in += tin
        total_out += tout
        total_cost += cost
        b = by_agent.setdefault(agent, {"tokens_in": 0.0, "tokens_out": 0.0, "cost_usd": 0.0, "calls": 0})
        b["tokens_in"] += tin
        b["tokens_out"] += tout
        b["cost_usd"] += cost
        b["calls"] += 1
    return {
        "total_tokens_in": int(total_in),
        "total_tokens_out": int(total_out),
        "total_tokens": int(total_in + total_out),
        "total_cost_usd": round(total_cost, 6),
        "by_agent": by_agent,
        "entries": len(rows),
    }


def _host_agent_processes() -> list[dict[str, Any]]:
    """Snapshot of Claude / Codex / Grok / related host processes."""
    try:
        import psutil  # type: ignore
    except ImportError:
        # fallback: tasklist parse (Windows)
        return _host_agent_processes_fallback()

    names = re.compile(r"(claude|codex|grok|node|python|uvicorn)", re.I)
    out = []
    for p in psutil.process_iter(["pid", "name", "memory_info", "create_time", "cmdline", "status"]):
        try:
            info = p.info
            name = info.get("name") or ""
            if not names.search(name):
                cmd = " ".join(info.get("cmdline") or [])
                if not names.search(cmd):
                    continue
            else:
                cmd = " ".join(info.get("cmdline") or [])[:200]
            mem = info.get("memory_info")
            rss = getattr(mem, "rss", 0) if mem else 0
            kind = "other"
            low = name.lower()
            if "claude" in low:
                kind = "claude"
            elif "codex" in low:
                kind = "codex"
            elif "grok" in low:
                kind = "grok"
            elif "node" in low:
                kind = "node"
            elif "python" in low or "uvicorn" in low:
                kind = "python"
            out.append(
                {
                    "pid": info.get("pid"),
                    "name": name,
                    "kind": kind,
                    "status": info.get("status"),
                    "rss_mb": round(rss / (1024 * 1024), 1),
                    "started": datetime.fromtimestamp(info.get("create_time") or 0, tz=timezone.utc).isoformat()
                    if info.get("create_time")
                    else None,
                    "cmdline": cmd[:240],
                }
            )
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    out.sort(key=lambda x: (x["kind"], -x["rss_mb"]))
    return out


def _host_agent_processes_fallback() -> list[dict[str, Any]]:
    out = []
    try:
        # PowerShell Get-Process
        ps = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "Get-Process | Where-Object { $_.ProcessName -match 'claude|codex|grok|node|python|uvicorn' } | "
                "Select-Object Id,ProcessName,@{N='MB';E={[math]::Round($_.WS/1MB,1)}},StartTime | ConvertTo-Json",
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if ps.returncode != 0 or not ps.stdout.strip():
            return out
        data = json.loads(ps.stdout)
        if isinstance(data, dict):
            data = [data]
        for row in data:
            name = str(row.get("ProcessName") or "")
            kind = "other"
            low = name.lower()
            if "claude" in low:
                kind = "claude"
            elif "codex" in low:
                kind = "codex"
            elif "grok" in low:
                kind = "grok"
            elif "node" in low:
                kind = "node"
            elif "python" in low:
                kind = "python"
            out.append(
                {
                    "pid": row.get("Id"),
                    "name": name,
                    "kind": kind,
                    "status": "running",
                    "rss_mb": row.get("MB"),
                    "started": str(row.get("StartTime") or ""),
                    "cmdline": "",
                }
            )
    except Exception as e:
        out.append({"pid": 0, "name": "error", "kind": "error", "status": str(e), "rss_mb": 0})
    return out


def _list_sessions() -> list[dict[str, Any]]:
    """Registered sessions on disk + host processes + Grok CLI desktop sessions."""
    registered = []
    for f in sorted(SESSIONS.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:100]:
        data = _read_json(f) or {}
        data.setdefault("id", f.stem)
        data.setdefault("path", str(f))
        registered.append(data)

    # synthesize live host sessions from process groups
    procs = _host_agent_processes()
    by_kind: dict[str, list] = {}
    for p in procs:
        by_kind.setdefault(p["kind"], []).append(p)
    live = []
    for kind in ("claude", "codex", "grok"):
        group = by_kind.get(kind) or []
        if not group:
            continue
        live.append(
            {
                "id": f"live-{kind}",
                "agent": kind,
                "status": "running",
                "source": "host_process",
                "process_count": len(group),
                "rss_mb_total": round(sum(float(x.get("rss_mb") or 0) for x in group), 1),
                "pids": [x["pid"] for x in group[:20]],
                "ts": utcnow(),
                "title": f"{kind} host session ({len(group)} processes)",
            }
        )

    # Grok TUI sessions (cwd + title) so dashboard Agents tab matches CLI
    desktop = []
    try:
        from agentwork_runtime.desktop_sessions import list_desktop_sessions

        for d in list_desktop_sessions(limit=20):
            desktop.append(
                {
                    "id": f"desktop-{d.get('desktop_session_id')}",
                    "agent": d.get("agent") or "grok",
                    "status": d.get("status") or "active",
                    "source": "desktop_cli",
                    "folder": d.get("folder"),
                    "title": d.get("title") or "Grok CLI",
                    "desktop_session_id": d.get("desktop_session_id"),
                    "model": d.get("model"),
                    "ts": d.get("updated") or d.get("created") or utcnow(),
                }
            )
    except Exception:
        pass

    return desktop + live + registered


# ---------- models ----------


class EmitEvent(BaseModel):
    agent: str
    kind: str
    title: str
    body: str = ""
    character_id: str | None = None
    authority: str | None = None
    status: str = "ok"
    project: str | None = None
    session_id: str | None = None
    meta: dict[str, Any] = Field(default_factory=dict)


class TokenEntry(BaseModel):
    agent: str
    model: str = ""
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    session_id: str | None = None
    character_id: str | None = None
    note: str = ""
    project: str | None = None


class SessionUpsert(BaseModel):
    id: str | None = None
    agent: str
    title: str = ""
    status: str = "running"  # running|idle|done|error
    project: str | None = None
    profile: str | None = None
    meta: dict[str, Any] = Field(default_factory=dict)


class TermCommand(BaseModel):
    command: str
    cwd: str = "E:\\"


class BrowserNavigate(BaseModel):
    url: str


# ---------- routes ----------


@app.get("/api/health")
def health() -> dict[str, Any]:
    free_gb = None
    try:
        free_gb = round(shutil.disk_usage(str(HUB)).free / (1024**3), 2)
    except Exception:
        pass
    return {
        "ok": True,
        "version": "2.0.0",
        "hub": str(HUB),
        "port_hint": 8080,
        "free_gb": free_gb,
        "time": utcnow(),
        "maf": _read_json(INSTALL),
    }


@app.get("/api/overview")
def overview() -> dict[str, Any]:
    reg = _load_registry()
    chars = reg.get("characters") or []
    events = _load_events(100)
    last_by_char: dict[str, Any] = {}
    for e in events:
        cid = e.get("character_id") or e.get("agent")
        if cid and cid not in last_by_char:
            last_by_char[cid] = e
    token_rows = _load_token_entries(300)
    return {
        "crew_id": reg.get("crew_id"),
        "crew_size": reg.get("crew_size"),
        "hard_stops": reg.get("hard_stops"),
        "profiles": list((reg.get("spawn_profiles") or {}).keys()),
        "characters": [{**c, "last_event": last_by_char.get(c.get("id"))} for c in chars],
        "event_count": len(events),
        "plan_present": PLAN.exists(),
        "compliance_present": COMPLIANCE.exists(),
        "latest_events": events[:20],
        "traces": _list_json_files(TRACES, limit=12),
        "workflows": _list_json_files(WORKFLOWS, limit=8),
        "journals": _list_md_tree(JOURNAL, limit=12),
        "handoffs": _list_md_tree(HANDOFFS, limit=10),
        "install": _read_json(INSTALL),
        "plan_excerpt": _read_text(PLAN, 2000),
        "sessions": _list_sessions()[:30],
        "tokens": _token_summary(token_rows),
        "processes": _host_agent_processes()[:40],
    }


@app.get("/api/crew")
def crew() -> dict[str, Any]:
    reg = _load_registry()
    return {
        "characters": reg.get("characters") or [],
        "profiles": reg.get("spawn_profiles") or {},
        "authority_tokens": reg.get("authority_tokens") or [],
        "hard_stops": reg.get("hard_stops") or [],
    }


@app.get("/api/character/{char_id}")
def character(char_id: str) -> dict[str, Any]:
    reg = _load_registry()
    match = next((c for c in (reg.get("characters") or []) if c.get("id") == char_id), None)
    if not match:
        raise HTTPException(404, f"Unknown character: {char_id}")
    body_path = CHARACTERS / match["file"]
    return {"meta": match, "body": _read_text(body_path, 12000), "path": str(body_path)}


@app.get("/api/events")
def events(limit: int = Query(150, ge=1, le=500), kind: str | None = None) -> dict[str, Any]:
    items = _load_events(limit)
    if kind:
        items = [e for e in items if e.get("kind") == kind]
    return {"count": len(items), "events": items}


@app.post("/api/events")
def emit(event: EmitEvent) -> dict[str, Any]:
    payload = {
        "id": f"evt-{uuid.uuid4().hex[:12]}",
        "ts": utcnow(),
        "agent": event.agent,
        "kind": event.kind,
        "title": event.title,
        "body": event.body,
        "character_id": event.character_id,
        "authority": event.authority,
        "status": event.status,
        "project": event.project,
        "session_id": event.session_id,
        "meta": event.meta,
    }
    stream = EVENTS / "stream.jsonl"
    with stream.open("a", encoding="utf-8") as f:
        f.write(json.dumps(payload, ensure_ascii=False) + "\n")
    (EVENTS / f"{payload['id']}.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return {"ok": True, "event": payload}


@app.get("/api/graph")
def graph() -> dict[str, Any]:
    """Obsidian-like graph: nodes + edges for crew, sessions, recent events."""
    reg = _load_registry()
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []

    # hub
    nodes.append({"id": "hub", "label": "AGENTWORK E:", "group": "hub", "size": 28})

    # characters
    for c in reg.get("characters") or []:
        cid = c["id"]
        nodes.append(
            {
                "id": cid,
                "label": c.get("name") or cid,
                "group": c.get("team") or "agent",
                "authority": c.get("authority"),
                "slot": c.get("slot"),
                "size": 16,
            }
        )
        edges.append({"from": "hub", "to": cid, "label": "crew"})
        # team links
        team = c.get("team")
        if team:
            tid = f"team-{team}"
            if not any(n["id"] == tid for n in nodes):
                nodes.append({"id": tid, "label": team, "group": "team", "size": 20})
                edges.append({"from": "hub", "to": tid, "label": "team"})
            edges.append({"from": tid, "to": cid, "label": "member"})

    # workflow phases pattern (MAF)
    for phase in ("recon", "red", "blue", "purple", "governance", "harness"):
        pid = f"phase-{phase}"
        nodes.append({"id": pid, "label": phase, "group": "phase", "size": 14})
        edges.append({"from": "hub", "to": pid, "label": "phase"})

    # recent events as small nodes linked to characters
    for e in _load_events(40):
        eid = e.get("id") or uuid.uuid4().hex[:8]
        nodes.append(
            {
                "id": eid,
                "label": (e.get("title") or e.get("kind") or "evt")[:40],
                "group": "event",
                "kind": e.get("kind"),
                "status": e.get("status"),
                "size": 8,
            }
        )
        src = e.get("character_id") or e.get("agent")
        if src and any(n["id"] == src for n in nodes):
            edges.append({"from": src, "to": eid, "label": e.get("kind") or "event"})
        else:
            edges.append({"from": "hub", "to": eid, "label": "event"})

    # live sessions
    for s in _list_sessions()[:15]:
        sid = s.get("id") or uuid.uuid4().hex[:8]
        nodes.append(
            {
                "id": sid,
                "label": s.get("title") or sid,
                "group": "session",
                "status": s.get("status"),
                "size": 12,
            }
        )
        agent = s.get("agent")
        if agent:
            # connect to matching character or hub
            if any(n["id"] == agent for n in nodes):
                edges.append({"from": agent, "to": sid, "label": "session"})
            else:
                edges.append({"from": "hub", "to": sid, "label": s.get("agent") or "session"})

    return {"nodes": nodes, "edges": edges, "generated": utcnow()}


@app.get("/api/sessions")
def sessions() -> dict[str, Any]:
    return {"sessions": _list_sessions(), "processes": _host_agent_processes()}


@app.post("/api/sessions")
def upsert_session(body: SessionUpsert) -> dict[str, Any]:
    sid = body.id or f"sess-{uuid.uuid4().hex[:10]}"
    payload = {
        "id": sid,
        "agent": body.agent,
        "title": body.title or f"{body.agent} session",
        "status": body.status,
        "project": body.project,
        "profile": body.profile,
        "meta": body.meta,
        "updated": utcnow(),
        "created": utcnow(),
    }
    path = SESSIONS / f"{sid}.json"
    prev = _read_json(path)
    if prev and prev.get("created"):
        payload["created"] = prev["created"]
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"ok": True, "session": payload}


@app.get("/api/tokens")
def tokens(limit: int = 200) -> dict[str, Any]:
    rows = _load_token_entries(limit)
    return {"summary": _token_summary(rows), "recent": rows[:limit]}


@app.post("/api/tokens")
def add_token(entry: TokenEntry) -> dict[str, Any]:
    row = {
        "id": f"tok-{uuid.uuid4().hex[:10]}",
        "ts": utcnow(),
        "agent": entry.agent,
        "model": entry.model,
        "tokens_in": entry.tokens_in,
        "tokens_out": entry.tokens_out,
        "cost_usd": entry.cost_usd,
        "session_id": entry.session_id,
        "character_id": entry.character_id,
        "note": entry.note,
        "project": entry.project,
    }
    with _token_ledger_path().open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    # observability / Langfuse bridge
    obs_row = None
    try:
        from agentwork_runtime.observability import record_generation

        obs_row = record_generation(
            agent=entry.agent,
            model=entry.model,
            name="token_usage",
            input_text=entry.note or "",
            output_text="",
            tokens_in=entry.tokens_in,
            tokens_out=entry.tokens_out,
            cost_usd=entry.cost_usd,
            session_id=entry.session_id,
            character_id=entry.character_id,
            metadata={"project": entry.project},
        )
    except Exception as e:
        obs_row = {"error": str(e)}
    # also emit timeline event
    emit(
        EmitEvent(
            agent=entry.agent,
            kind="token",
            title=f"Tokens +{entry.tokens_in}/{entry.tokens_out} ({entry.model or 'model'})",
            body=entry.note or f"cost=${entry.cost_usd}",
            character_id=entry.character_id,
            status="ok",
            project=entry.project,
            session_id=entry.session_id,
            meta={"tokens_in": entry.tokens_in, "tokens_out": entry.tokens_out, "cost_usd": entry.cost_usd},
        )
    )
    return {
        "ok": True,
        "entry": row,
        "observability": obs_row,
        "summary": _token_summary(_load_token_entries(500)),
    }


# ---- Observability / Langfuse ----


class ObsGeneration(BaseModel):
    agent: str
    model: str = ""
    name: str = "generation"
    input_text: str = ""
    output_text: str = ""
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    session_id: str | None = None
    character_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ObsMode(BaseModel):
    mode: str  # local | langfuse


@app.get("/api/observability/status")
def obs_status() -> dict[str, Any]:
    from agentwork_runtime.observability import status as obs_status_fn

    return obs_status_fn()


@app.get("/api/observability/traces")
def obs_traces(limit: int = 100) -> dict[str, Any]:
    from agentwork_runtime.observability import list_local_traces

    return {"traces": list_local_traces(limit)}


@app.post("/api/observability/generation")
def obs_generation(body: ObsGeneration) -> dict[str, Any]:
    from agentwork_runtime.observability import record_generation

    row = record_generation(
        agent=body.agent,
        model=body.model,
        name=body.name,
        input_text=body.input_text,
        output_text=body.output_text,
        tokens_in=body.tokens_in,
        tokens_out=body.tokens_out,
        cost_usd=body.cost_usd,
        session_id=body.session_id,
        character_id=body.character_id,
        metadata=body.metadata,
    )
    emit(
        EmitEvent(
            agent=body.agent,
            kind="obs",
            title=f"Obs: {body.name}",
            body=(body.input_text or "")[:400],
            character_id=body.character_id,
            status="ok",
            session_id=body.session_id,
            meta={"trace_id": row.get("trace_id"), "sink": row.get("sink")},
        )
    )
    return {"ok": True, "row": row}


@app.post("/api/observability/mode")
def obs_set_mode(body: ObsMode) -> dict[str, Any]:
    from agentwork_runtime.observability import load_config, save_config, status as obs_status_fn

    if body.mode not in ("local", "langfuse"):
        raise HTTPException(400, "mode must be local|langfuse")
    cfg = load_config()
    cfg["mode"] = body.mode
    save_config(cfg)
    return {"ok": True, "status": obs_status_fn()}


# ---- Multi-session chat ----


class ChatCreate(BaseModel):
    title: str = "New chat"
    agent: str = "grok"
    character_id: str | None = "lead-orchestrator"
    project: str | None = "agentwork"
    profile: str | None = None
    folder: str | None = None  # e.g. D:\\AI__TRUSTLAYER â€” binds shared project room
    project_id: str | None = None


class ChatMessageIn(BaseModel):
    role: str = "user"
    content: str
    agent: str | None = None
    character_id: str | None = None
    meta: dict[str, Any] = Field(default_factory=dict)
    # optional: also log as generation for observability
    log_obs: bool = False
    model: str = ""
    tokens_in: int = 0
    tokens_out: int = 0
    # when role=user, call local grok CLI and append assistant reply
    auto_reply: bool = True
    reply_timeout_sec: int = Field(default=180, ge=30, le=600)


@app.get("/api/desktop/sessions")
def desktop_sessions(limit: int = Query(40, ge=1, le=100)) -> dict[str, Any]:
    """Grok (and later Claude/Codex) CLI sessions discovered on this machine."""
    from agentwork_runtime.desktop_sessions import grok_home, list_desktop_sessions

    rows = list_desktop_sessions(limit=limit)
    return {
        "count": len(rows),
        "sessions": rows,
        "grok_home": str(grok_home()),
        "hint_vi": "Session CLI (Grok TUI) â€” dÃ¹ng POST /api/chat/sync-desktop Ä‘á»ƒ hiá»‡n trÃªn tab Chat dashboard.",
    }


@app.post("/api/chat/sync-desktop")
def chat_sync_desktop(limit: int = Query(30, ge=1, le=80)) -> dict[str, Any]:
    """Mirror desktop CLI sessions into Console chat list (1:1 visibility)."""
    from agentwork_runtime.desktop_sessions import sync_desktop_to_console

    result = sync_desktop_to_console(limit=limit)
    emit(
        EmitEvent(
            agent="system",
            kind="session",
            title="Sync desktop CLI sessions â†’ Console chat",
            body=(
                f"desktop={result.get('desktop_count')} "
                f"created={len(result.get('created') or [])} "
                f"updated={len(result.get('updated') or [])} "
                f"linked={len(result.get('linked') or [])}"
            ),
            status="ok",
            meta={k: result.get(k) for k in ("created", "updated", "linked", "desktop_count")},
        )
    )
    return result


@app.get("/api/chat/sessions")
def chat_list() -> dict[str, Any]:
    from agentwork_runtime.chat_sessions import list_sessions
    from agentwork_runtime.desktop_sessions import list_desktop_sessions

    console = list_sessions()
    desktop = list_desktop_sessions(limit=40)
    # annotate console rows that match desktop
    desk_by_id = {d.get("desktop_session_id"): d for d in desktop if d.get("desktop_session_id")}
    for s in console:
        dsid = s.get("desktop_session_id")
        if dsid and dsid in desk_by_id:
            s["desktop_live"] = desk_by_id[dsid].get("status") == "running"
            s["desktop"] = desk_by_id[dsid]
        elif s.get("source") == "desktop_cli":
            s["desktop_live"] = False
    # orphan desktop (not yet synced)
    linked_ids = {s.get("desktop_session_id") for s in console if s.get("desktop_session_id")}
    orphans = [d for d in desktop if d.get("desktop_session_id") not in linked_ids]
    return {
        "sessions": console,
        "desktop": desktop,
        "desktop_orphans": orphans,
        "need_sync": len(orphans) > 0,
    }


@app.post("/api/chat/sessions")
def chat_create(body: ChatCreate) -> dict[str, Any]:
    from agentwork_runtime.chat_sessions import create_session

    sess = create_session(
        title=body.title,
        agent=body.agent,
        character_id=body.character_id,
        project=body.project,
        profile=body.profile,
        folder=body.folder,
        project_id=body.project_id,
    )
    emit(
        EmitEvent(
            agent=body.agent,
            kind="session",
            title=f"Chat session created: {sess['title']}",
            body=f"{sess['id']} folder={sess.get('folder')} project_id={sess.get('project_id')}",
            character_id=body.character_id,
            status="running",
            session_id=sess["id"],
            project=body.project,
            meta={"project_id": sess.get("project_id"), "folder": sess.get("folder")},
        )
    )
    return {"ok": True, "session": sess}


@app.get("/api/chat/sessions/{sid}")
def chat_get(sid: str) -> dict[str, Any]:
    from agentwork_runtime.chat_sessions import get_session, list_messages

    sess = get_session(sid)
    if not sess:
        raise HTTPException(404, "session not found")
    return {"session": sess, "messages": list_messages(sid)}


def _find_grok_exe() -> Path | None:
    candidates = [
        Path(os.environ.get("GROK_EXE", "")),
        Path.home() / ".grok" / "bin" / "grok.exe",
        Path(r"C:\Users") / os.environ.get("USERNAME", "") / ".grok" / "bin" / "grok.exe",
    ]
    for p in candidates:
        if p and p.is_file():
            return p
    # PATH
    which = shutil.which("grok")
    if which:
        return Path(which)
    return None


def _build_agent_prompt(sess: dict[str, Any], user_text: str) -> str:
    folder = sess.get("folder") or ""
    char = sess.get("character_id") or "lead-orchestrator"
    title = sess.get("title") or ""
    pid = sess.get("project_id") or ""
    full = (sess.get("mode") or "") == "full_system"
    profile = sess.get("profile") or "claude_supergrok_heavy"
    parts = [
        "You are the AGENTWORK Console host agent operating the multi-agent hub on E:\\.",
        f"Session title: {title}",
        f"Role/character: {char}",
        f"Host agent: {sess.get('agent') or 'grok'}",
        f"Mode: {'FULL_SYSTEM' if full else 'chat'}",
        f"Profile: {profile}",
        f"Working folder: {folder}",
        f"Project room id: {pid}",
        "",
        "Hub surfaces you may use (local only):",
        "- Console http://127.0.0.1:8080/ tabs: Flow, Agents, Projects, Lib, Timeline, Obs, Settings",
        "- TrustLayer x16 crew + Open Design UI crew",
        "- Libraries under E:\\agents\\libraries\\ (incl. ai-agent-book-en multi-agent book)",
        "- Flows under E:\\agents\\workflows\\flows\\",
        "- Project rooms E:\\agents\\projects\\",
        "- Standards E:\\standards\\maf\\COMPLIANCE.md",
        "",
        "Rules:",
        "- Local desktop only (Claude/Codex/Grok). No cloud marketplace.",
        "- MAF authority: Red finds only; Blue patches only after HITL; Purple never patches.",
        "- Multi-agent only when specialization/parallel/debate is worth the cost (book Ch.10).",
        "- Prefer project room KNOWLEDGE over dumping full history.",
        "- Be concrete: paths, commands, P0/P1. Vietnamese OK.",
        "",
        "User slash commands are executed by the hub BEFORE you see them; if the message starts with / it may already be a system result.",
        "",
        "User message:",
        user_text.strip(),
    ]
    if full:
        # compliance hard stops
        try:
            if COMPLIANCE.exists():
                parts.extend(["", "--- COMPLIANCE excerpt ---", (_read_text(COMPLIANCE, 1800) or "")[:1800]])
        except Exception:
            pass
        # character card body
        try:
            from agentwork_runtime.characters import load_character_body

            body = load_character_body(char)
            parts.extend(["", f"--- CHARACTER CARD: {char} ---", body[:3500]])
        except Exception:
            pass
        # crew list short
        try:
            from agentwork_runtime.characters import list_characters, profile_members

            members = set(profile_members(profile))
            crew_lines = []
            for c in list_characters():
                if c.get("id") in members:
                    crew_lines.append(f"- {c.get('id')} Â· {c.get('authority')} Â· {c.get('team')}")
            if crew_lines:
                parts.extend(["", f"--- CREW ({profile}) ---", "\n".join(crew_lines[:20])])
        except Exception:
            pass
        # libraries
        try:
            from agentwork_runtime.library_manager import list_systems

            libs = list_systems()
            parts.extend(
                [
                    "",
                    "--- LIBRARIES ---",
                    "\n".join(
                        f"- {s.get('id')}: docs={((s.get('counts') or {}).get('documents'))} prompts={((s.get('counts') or {}).get('prompts'))}"
                        for s in libs[:12]
                    ),
                ]
            )
        except Exception:
            pass
        # flows
        try:
            flow_names = sorted(p.stem for p in FLOWS.glob("*.json"))[:15] if FLOWS.exists() else []
            if flow_names:
                parts.extend(["", "--- FLOW TEMPLATES ---", ", ".join(flow_names)])
        except Exception:
            pass
    # room knowledge
    if pid:
        kpath = HUB / "agents" / "projects" / pid / "shared" / "KNOWLEDGE.md"
        if kpath.exists():
            try:
                kn = kpath.read_text(encoding="utf-8-sig", errors="replace")[:3500 if full else 2500]
                parts.extend(["", "--- Project room KNOWLEDGE.md (excerpt) ---", kn])
            except Exception:
                pass
    return "\n".join(parts)


def _run_chat_slash(sess: dict[str, Any], text: str) -> dict[str, Any] | None:
    """Execute hub slash commands. Returns {reply, actions} or None if not a command."""
    raw = (text or "").strip()
    if not raw.startswith("/"):
        return None
    # parse
    parts = raw.split(maxsplit=1)
    cmd = parts[0].lower()
    arg = parts[1].strip() if len(parts) > 1 else ""
    actions: list[str] = []
    lines: list[str] = [f"**Hub command** `{cmd}`", ""]

    try:
        if cmd in ("/help", "/?"):
            lines.extend(
                [
                    "### Slash commands (Full hub)",
                    "| Lá»‡nh | Viá»‡c |",
                    "|------|------|",
                    "| `/help` | Trá»£ giÃºp |",
                    "| `/status` | Health + overview hub |",
                    "| `/bootstrap [profile]` | Preflight MAF + session card |",
                    "| `/ops on\\|off` | Báº­t/táº¯t mode full_system |",
                    "| `/plan <goal>` | Táº¡o workflow plan x16 |",
                    "| `/crew` | Liá»‡t kÃª crew profile |",
                    "| `/room` | Tráº¡ng thÃ¡i project room |",
                    "| `/lib` | Libraries |",
                    "| `/flow list` | Flow templates |",
                    "| `/flow run <id> [prompt]` | Playground dry-run |",
                    "| `/sync-cli` | Sync Grok CLI â†’ Chat |",
                    "| `/activate` | Activate full hub (cÃ¹ng nÃºt UI) |",
                    "| `/canvas` | Multi-Agent Canvas (CopilotKit local / upstream) |",
                    "",
                    "Chat thÆ°á»ng (khÃ´ng `/`) + **Auto-reply** â†’ grok CLI vá»›i context full_system.",
                    "Canvas: chá»n agent trÃªn dáº£i Multi-Agent Canvas rá»“i gá»­i tin.",
                ]
            )
        elif cmd == "/status":
            free = None
            try:
                free = round(shutil.disk_usage(str(HUB)).free / (1024**3), 2)
            except Exception:
                free = None
            ov_bits: list[str] = []
            try:
                from agentwork_runtime.chat_sessions import list_sessions as _ls

                ov_bits.append(f"chat_sessions={len(_ls())}")
            except Exception:
                pass
            try:
                from agentwork_runtime.library_manager import list_systems

                ov_bits.append(f"libraries={len(list_systems())}")
            except Exception:
                pass
            lines.extend(
                [
                    f"- Hub: `{HUB}`",
                    f"- Free disk GB: {free}",
                    f"- Folder: `{sess.get('folder')}`",
                    f"- Room: `{sess.get('project_id')}`",
                    f"- Mode: `{sess.get('mode') or 'chat'}`",
                    f"- Character: `{sess.get('character_id')}`",
                    f"- Profile: `{sess.get('profile') or 'claude_supergrok_heavy'}`",
                    f"- {', '.join(ov_bits) if ov_bits else 'â€”'}",
                ]
            )
            actions.append("status")
        elif cmd == "/ops":
            from agentwork_runtime.chat_sessions import update_session

            on = arg.lower() not in ("off", "0", "false", "no")
            update_session(sess["id"], mode="full_system" if on else "chat")
            sess["mode"] = "full_system" if on else "chat"
            lines.append(f"Mode â†’ **{sess['mode']}**")
            actions.append("ops")
        elif cmd in ("/bootstrap", "/activate"):
            from agentwork_runtime.chat_sessions import update_session
            from agentwork_runtime.compliance import preflight
            from agentwork_runtime.characters import session_card

            profile = arg or sess.get("profile") or "claude_supergrok_heavy"
            agent = sess.get("agent") or "grok"
            pf = preflight(agent, profile)
            card = session_card(agent, profile)
            update_session(
                sess["id"],
                mode="full_system",
                profile=profile,
                status="running",
            )
            sess["mode"] = "full_system"
            sess["profile"] = profile
            lines.extend(
                [
                    f"### Bootstrap `{agent}` / `{profile}`",
                    f"- preflight ok: **{pf.get('ok')}**",
                    f"- hard_stops: {len(pf.get('hard_stops') or [])}",
                    f"- crew size: {len((card.get('members') or card.get('characters') or []))}",
                    "",
                    "Session **full_system** ON. Auto-reply sáº½ náº¡p COMPLIANCE + character + crew + libraries + flows.",
                    "",
                    "```json",
                    json.dumps({"preflight": pf.get("ok"), "profile": profile}, ensure_ascii=False),
                    "```",
                ]
            )
            actions.append("bootstrap")
            emit(
                EmitEvent(
                    agent=agent,
                    kind="status",
                    title=f"Chat full-system activate ({profile})",
                    body=f"session={sess.get('id')} preflight={pf.get('ok')}",
                    character_id=sess.get("character_id"),
                    status="running" if pf.get("ok") else "warn",
                    session_id=sess.get("id"),
                    project=sess.get("project"),
                )
            )
        elif cmd == "/plan":
            from agentwork_runtime.orchestrator import build_workflow_plan

            goal = arg or "Improve multi-agent hub operations"
            plan = build_workflow_plan(
                goal,
                agent=sess.get("agent") or "grok",
                profile=sess.get("profile") or "claude_supergrok_heavy",
            )
            lines.extend(
                [
                    f"### Workflow plan",
                    f"- path: `{plan.get('path')}`",
                    f"- phases: {', '.join(p.get('phase') for p in (plan.get('phases') or []))}",
                    f"- hitl_before_blue: {plan.get('hitl_required_before_blue')}",
                    f"- members: {len(plan.get('all_members') or [])}",
                ]
            )
            actions.append(f"plan:{plan.get('path')}")
            emit(
                EmitEvent(
                    agent=sess.get("agent") or "grok",
                    kind="plan",
                    title=f"Plan: {goal[:80]}",
                    body=str(plan.get("path")),
                    status="done",
                    session_id=sess.get("id"),
                )
            )
        elif cmd == "/crew":
            from agentwork_runtime.characters import list_characters, profile_members

            profile = arg or sess.get("profile") or "claude_supergrok_heavy"
            ids = set(profile_members(profile))
            for c in sorted(list_characters(), key=lambda x: x.get("slot") or 0):
                if c.get("id") in ids:
                    lines.append(f"- `{c.get('id')}` Â· {c.get('authority')} Â· {c.get('team')}")
            actions.append("crew")
        elif cmd == "/room":
            pid = sess.get("project_id")
            folder = sess.get("folder")
            if not pid and folder:
                try:
                    from agentwork_runtime.project_rooms import get_or_create_project

                    room = get_or_create_project(folder)
                    pid = room["meta"]["id"]
                except Exception as e:
                    lines.append(f"Room error: {e}")
                    pid = None
            if pid:
                base = HUB / "agents" / "projects" / pid
                kn = base / "shared" / "KNOWLEDGE.md"
                lines.extend(
                    [
                        f"- project_id: `{pid}`",
                        f"- path: `{base}`",
                        f"- KNOWLEDGE: {'yes' if kn.exists() else 'no'}",
                        f"- folder: `{folder}`",
                    ]
                )
                if kn.exists():
                    lines.extend(["", "```", kn.read_text(encoding="utf-8-sig", errors="replace")[:1500], "```"])
            else:
                lines.append("ChÆ°a bind folder/room. Táº¡o session vá»›i folder hoáº·c `/bootstrap` sau khi set folder.")
            actions.append("room")
        elif cmd == "/lib":
            from agentwork_runtime.library_manager import list_systems

            for s in list_systems():
                c = s.get("counts") or {}
                lines.append(
                    f"- **{s.get('id')}** Â· docs={c.get('documents')} prompts={c.get('prompts')} skills={c.get('skills')}"
                )
            actions.append("lib")
        elif cmd == "/flow":
            sub = arg.split(maxsplit=1)
            subcmd = (sub[0] if sub else "list").lower()
            rest = sub[1] if len(sub) > 1 else ""
            if subcmd == "list" or not subcmd:
                for p in sorted(FLOWS.glob("*.json")) if FLOWS.exists() else []:
                    data = _read_json(p) or {}
                    lines.append(f"- `{p.stem}` Â· {data.get('name') or p.stem} Â· nodes={len(data.get('nodes') or [])}")
            elif subcmd == "run":
                bits = rest.split(maxsplit=1)
                fid = bits[0] if bits else ""
                prompt = bits[1] if len(bits) > 1 else ""
                if not fid:
                    lines.append("Usage: `/flow run <id> [prompt]`")
                else:
                    # reuse playground endpoint logic
                    p = FLOWS / f"{fid}.json"
                    if not p.exists():
                        lines.append(f"Flow not found: {fid}")
                    else:
                        result = flows_playground(
                            fid,
                            FlowPlaygroundReq(
                                prompt=prompt or (sess.get("title") or "chat-driven run"),
                                agent=sess.get("agent") or "grok",
                                dry_run=True,
                            ),
                        )
                        lines.append(f"Playground **{result.get('name')}** Â· steps={len(result.get('steps') or [])}")
                        for st in (result.get("steps") or [])[:12]:
                            lines.append(f"  {st.get('step')}. [{st.get('status')}] {st.get('label')}")
                        actions.append(f"flow_run:{fid}")
            else:
                lines.append("Usage: `/flow list` | `/flow run <id> [prompt]`")
        elif cmd == "/sync-cli":
            from agentwork_runtime.desktop_sessions import sync_desktop_to_console

            r = sync_desktop_to_console(limit=30)
            lines.append(
                f"desktop={r.get('desktop_count')} created={len(r.get('created') or [])} "
                f"updated={len(r.get('updated') or [])} linked={len(r.get('linked') or [])}"
            )
            actions.append("sync-cli")
        elif cmd == "/canvas":
            lines.extend(
                [
                    "### Multi-Agent Canvas (CopilotKit-inspired, local)",
                    "",
                    "- **Upstream:** https://github.com/CopilotKit/open-multi-agent-canvas",
                    "- **Clone:** `E:\\open-multi-agent-canvas`",
                    "- **Full Next.js stack** cáº§n **Copilot Cloud API key** (cloud) â€” khÃ´ng báº¯t buá»™c cho hub local.",
                    "- **Trong Console:** dáº£i agent phÃ­a trÃªn Chat (Canvas) â€” chá»n vai â†’ tin nháº¯n + Auto-reply.",
                    "- DESIGN: `E:\\agents\\ui-design\\design-systems\\copilotkit-canvas-DESIGN.md`",
                    "- Library: `open-multi-agent-canvas`",
                    "",
                    "Cháº¡y full upstream (tuá»³ chá»n, cáº§n key):",
                    "```",
                    "cd E:\\open-multi-agent-canvas\\frontend",
                    "copy example.env .env   # NEXT_PUBLIC_COPILOT_CLOUD_API_KEY=...",
                    "pnpm i && pnpm run build && pnpm run start",
                    "```",
                ]
            )
            actions.append("canvas")
        else:
            lines.append(f"Unknown command `{cmd}`. Try `/help`.")
    except Exception as e:
        lines.append(f"**Error:** {e}")
        actions.append(f"error:{e}")

    return {"reply": "\n".join(lines), "actions": actions, "command": cmd}


def _run_grok_headless(
    *,
    prompt: str,
    cwd: str | None,
    timeout_sec: int = 180,
    max_turns: int = 8,
) -> dict[str, Any]:
    """Call local grok CLI single-turn (-p). Returns {ok, text, error, exe}."""
    exe = _find_grok_exe()
    if not exe:
        return {"ok": False, "text": "", "error": "grok.exe not found (~/.grok/bin/grok.exe)", "exe": None}

    work = cwd if cwd and Path(cwd).is_dir() else str(HUB)
    # Build argv carefully (Windows)
    args = [
        str(exe),
        "-p",
        prompt,
        "--cwd",
        work,
        "--output-format",
        "plain",
        "--no-subagents",
        "--max-turns",
        str(max(1, min(int(max_turns or 8), 24))),
    ]
    try:
        proc = subprocess.run(
            args,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_sec,
            cwd=work,
            env={**os.environ, "AGENTWORK_HUB": str(HUB)},
        )
        out = (proc.stdout or "").strip()
        err = (proc.stderr or "").strip()
        if proc.returncode != 0 and not out:
            return {
                "ok": False,
                "text": "",
                "error": err or f"grok exit {proc.returncode}",
                "exe": str(exe),
                "returncode": proc.returncode,
            }
        if not out:
            out = err or "(empty reply from grok)"
        return {
            "ok": True,
            "text": out,
            "error": err if proc.returncode != 0 else None,
            "exe": str(exe),
            "returncode": proc.returncode,
        }
    except subprocess.TimeoutExpired:
        return {"ok": False, "text": "", "error": f"grok timeout after {timeout_sec}s", "exe": str(exe)}
    except Exception as e:
        return {"ok": False, "text": "", "error": str(e), "exe": str(exe)}


def _local_fallback_reply(sess: dict[str, Any], user_text: str, err: str | None = None) -> str:
    folder = sess.get("folder") or "(no folder)"
    pid = sess.get("project_id") or "(no room)"
    char = sess.get("character_id") or "lead-orchestrator"
    lines = [
        f"**[{char}]** (local fallback â€” grok CLI chÆ°a tráº£ lá»i Ä‘Æ°á»£c)",
        "",
        f"- Folder: `{folder}`",
        f"- Room: `{pid}`",
        f"- Báº¡n há»i: {user_text[:400]}",
        "",
        "### Tráº¡ng thÃ¡i hub",
        "- Console chat trÆ°á»›c Ä‘Ã¢y chá»‰ **ghi log** tin nháº¯n; giá» Ä‘Ã£ báº­t **auto-reply** qua `grok -p`.",
        "- Náº¿u tháº¥y fallback: kiá»ƒm tra `C:\\Users\\â€¦\\.grok\\bin\\grok.exe` Ä‘Ã£ login chÆ°a.",
        "",
        "### Gá»£i Ã½ bÆ°á»›c tiáº¿p (HVAC / general)",
        "1. XÃ¡c nháº­n room + mirror (`E:\\sync\\mirrors\\â€¦` náº¿u cÃ³).",
        "2. Äá»c handoff / KNOWLEDGE trong project room.",
        "3. Liá»‡t kÃª P0/P1 hoÃ n thiá»‡n sáº£n pháº©m trÃªn folder shared.",
    ]
    if err:
        lines.extend(["", f"_Lá»—i grok:_ `{err}`"])
    return "\n".join(lines)


@app.post("/api/chat/sessions/{sid}/activate")
def chat_activate_full(sid: str, profile: str = Query("claude_supergrok_heavy")) -> dict[str, Any]:
    """Turn this chat into full-hub operator: preflight + full_system mode + system briefing."""
    from agentwork_runtime.chat_sessions import add_message, get_session, update_session
    from agentwork_runtime.compliance import preflight
    from agentwork_runtime.characters import session_card

    sess = get_session(sid)
    if not sess:
        raise HTTPException(404, "session not found")
    agent = sess.get("agent") or "grok"
    pf = preflight(agent, profile)
    card = session_card(agent, profile)
    update_session(sid, mode="full_system", profile=profile, status="running")
    brief = (
        "# FULL HUB MODE ON\n\n"
        f"- agent: `{agent}` Â· profile: `{profile}` Â· preflight: **{pf.get('ok')}**\n"
        f"- folder: `{sess.get('folder')}` Â· room: `{sess.get('project_id')}`\n"
        f"- character: `{sess.get('character_id')}`\n\n"
        "## How to operate the whole system from this chat\n"
        "1. Keep **user** + **Auto-reply** for natural language (Grok gets crew/compliance/room/libs).\n"
        "2. Use **slash commands** for deterministic hub actions: `/help` `/status` `/plan` `/flow` `/crew` `/room` `/lib`.\n"
        "3. Multi-agent work: `/plan <goal>` then open **Flow** tab template `tpl-book-ch10-multiagent` or audit x16.\n"
        "4. Shared multi-session: same **folder** for Claude/Codex/Grok CLI + this Chat room.\n"
        "5. Authority: Red finds only Â· Blue after HITL Â· Purple never patches.\n\n"
        f"Members: {', '.join((m.get('id') if isinstance(m, dict) else str(m)) for m in (card.get('members') or [])[:16])}\n"
    )
    sys_msg = add_message(
        sid,
        role="system",
        content=brief,
        agent="system",
        character_id="lead-orchestrator",
        meta={"type": "full_system_activate", "preflight_ok": pf.get("ok")},
    )
    emit(
        EmitEvent(
            agent=agent,
            kind="status",
            title="Full hub mode ON",
            body=f"{sid} profile={profile} preflight={pf.get('ok')}",
            character_id=sess.get("character_id"),
            status="running" if pf.get("ok") else "warn",
            session_id=sid,
        )
    )
    return {
        "ok": True,
        "session": get_session(sid),
        "preflight": pf,
        "system_message": sys_msg,
    }


@app.post("/api/chat/sessions/{sid}/messages")
def chat_post(sid: str, body: ChatMessageIn) -> dict[str, Any]:
    from agentwork_runtime.chat_sessions import add_message, get_session

    sess = get_session(sid)
    if not sess:
        raise HTTPException(404, "session not found")

    try:
        msg = add_message(
            sid,
            role=body.role,
            content=body.content,
            agent=body.agent,
            character_id=body.character_id,
            meta=body.meta,
        )
    except KeyError:
        raise HTTPException(404, "session not found") from None

    obs = None
    if body.log_obs and body.role == "assistant":
        try:
            from agentwork_runtime.observability import record_generation

            obs = record_generation(
                agent=body.agent or msg.get("agent") or "assistant",
                model=body.model,
                name="chat_turn",
                input_text="",
                output_text=body.content,
                tokens_in=body.tokens_in,
                tokens_out=body.tokens_out,
                session_id=sid,
                character_id=body.character_id or msg.get("character_id"),
            )
        except Exception as e:
            obs = {"error": str(e)}

    emit(
        EmitEvent(
            agent=msg.get("agent") or "chat",
            kind="chat",
            title=f"[{body.role}] {(body.content or '')[:60]}",
            body=body.content[:500],
            character_id=msg.get("character_id"),
            status="ok",
            session_id=sid,
        )
    )

    reply_msg = None
    reply_meta: dict[str, Any] = {}
    role_l = (body.role or "user").lower()
    if body.auto_reply and role_l == "user":
        # 1) Slash commands â†’ hub ops (no LLM needed)
        slash = _run_chat_slash(sess, body.content)
        if slash:
            text = slash["reply"]
            reply_meta = {
                "auto_reply": True,
                "slash": True,
                "command": slash.get("command"),
                "actions": slash.get("actions"),
            }
            try:
                # refresh sess after slash may update mode
                sess = get_session(sid) or sess
                reply_msg = add_message(
                    sid,
                    role="assistant",
                    content=text,
                    agent="hub",
                    character_id=sess.get("character_id") or "lead-orchestrator",
                    meta=reply_meta,
                )
                emit(
                    EmitEvent(
                        agent="hub",
                        kind="chat",
                        title=f"[slash] {slash.get('command')}",
                        body=(text or "")[:800],
                        character_id=sess.get("character_id"),
                        status="ok",
                        session_id=sid,
                        meta=reply_meta,
                    )
                )
            except Exception as e:
                reply_meta["reply_store_error"] = str(e)
        else:
            # 2) Natural language â†’ Grok with full hub context when mode=full_system
            prompt = _build_agent_prompt(sess, body.content)
            cwd = sess.get("folder") or str(HUB)
            result = _run_grok_headless(
                prompt=prompt,
                cwd=cwd,
                timeout_sec=body.reply_timeout_sec,
                max_turns=12 if sess.get("mode") == "full_system" else 8,
            )
            reply_meta = {
                "auto_reply": True,
                "full_system": sess.get("mode") == "full_system",
                "grok_ok": result.get("ok"),
                "grok_exe": result.get("exe"),
                "grok_error": result.get("error"),
            }
            text = result.get("text") if result.get("ok") else _local_fallback_reply(
                sess, body.content, result.get("error")
            )
            try:
                reply_msg = add_message(
                    sid,
                    role="assistant",
                    content=text,
                    agent=sess.get("agent") or "grok",
                    character_id=sess.get("character_id") or body.character_id,
                    meta=reply_meta,
                )
                emit(
                    EmitEvent(
                        agent=sess.get("agent") or "grok",
                        kind="chat",
                        title=f"[assistant] {(text or '')[:60]}",
                        body=(text or "")[:800],
                        character_id=sess.get("character_id"),
                        status="ok" if result.get("ok") else "warn",
                        session_id=sid,
                        meta=reply_meta,
                    )
                )
                try:
                    from agentwork_runtime.observability import record_generation

                    obs = record_generation(
                        agent=sess.get("agent") or "grok",
                        model=body.model or "grok-cli",
                        name="chat_auto_reply",
                        input_text=body.content[:2000],
                        output_text=(text or "")[:4000],
                        session_id=sid,
                        character_id=sess.get("character_id"),
                    )
                except Exception:
                    pass
            except Exception as e:
                reply_meta["reply_store_error"] = str(e)

    return {
        "ok": True,
        "message": msg,
        "reply": reply_msg,
        "reply_meta": reply_meta,
        "observability": obs,
    }


@app.delete("/api/chat/sessions/{sid}")
def chat_delete(sid: str) -> dict[str, Any]:
    from agentwork_runtime.chat_sessions import delete_session

    ok = delete_session(sid)
    return {"ok": ok}


# ---- Shared project rooms (multi-session collab on one folder) ----


class ProjectCreate(BaseModel):
    folder: str
    title: str | None = None
    description: str = ""


class ProjectBind(BaseModel):
    session_id: str
    agent: str
    character_id: str | None = "lead-orchestrator"
    title: str = ""
    harness: str = "console"


class ProjectRole(BaseModel):
    session_id: str
    agent: str
    character_id: str
    note: str = ""


class ProjectErrorIn(BaseModel):
    message: str
    agent: str = "unknown"
    session_id: str | None = None
    character_id: str | None = None
    severity: str = "error"
    stack: str = ""
    context: dict[str, Any] = Field(default_factory=dict)


class ProjectJournalIn(BaseModel):
    question: str
    answer: str
    lesson: str
    agent: str = "unknown"
    session_id: str | None = None
    character_id: str | None = None


class ProjectKnowledgeIn(BaseModel):
    section: str = "Facts"
    text: str
    agent: str = "unknown"
    session_id: str | None = None


class ProjectTaskIn(BaseModel):
    title: str
    assignee_character: str | None = None
    assignee_session: str | None = None
    status: str = "todo"
    note: str = ""


class ProjectHandoffIn(BaseModel):
    from_session: str
    to_character: str
    from_agent: str = ""
    summary: str
    next_steps: str = ""
    risks: str = ""


@app.get("/api/projects")
def projects_list() -> dict[str, Any]:
    from agentwork_runtime.project_rooms import list_projects

    return {"projects": list_projects()}


@app.post("/api/projects")
def projects_create(body: ProjectCreate) -> dict[str, Any]:
    from agentwork_runtime.project_rooms import get_or_create_project, sync_bundle

    room = get_or_create_project(body.folder, title=body.title, description=body.description)
    bundle = sync_bundle(room["meta"]["id"])
    emit(
        EmitEvent(
            agent="system",
            kind="project",
            title=f"Project room: {room['meta'].get('title')}",
            body=room["meta"].get("folder") or "",
            status="ok",
            meta={"project_id": room["meta"]["id"]},
        )
    )
    return {"ok": True, "project": room, "sync_bundle": bundle}


@app.get("/api/projects/by-folder")
def projects_by_folder(folder: str = Query(...)) -> dict[str, Any]:
    from agentwork_runtime.project_rooms import get_or_create_project, sync_bundle

    room = get_or_create_project(folder)
    return {"ok": True, "project": room, "sync_bundle": sync_bundle(room["meta"]["id"])}


@app.get("/api/projects/{project_id}")
def projects_get(project_id: str) -> dict[str, Any]:
    from agentwork_runtime.project_rooms import load_project, sync_bundle

    room = load_project(project_id)
    if not room:
        raise HTTPException(404, "project not found")
    return {"project": room, "sync_bundle": sync_bundle(project_id)}


@app.post("/api/projects/{project_id}/bind")
def projects_bind(project_id: str, body: ProjectBind) -> dict[str, Any]:
    from agentwork_runtime.chat_sessions import update_session
    from agentwork_runtime.project_rooms import bind_session, load_project, sync_bundle

    if not load_project(project_id):
        raise HTTPException(404, "project not found")
    row = bind_session(
        project_id,
        session_id=body.session_id,
        agent=body.agent,
        character_id=body.character_id,
        title=body.title,
        harness=body.harness,
    )
    try:
        update_session(
            body.session_id,
            project_id=project_id,
            character_id=body.character_id,
            agent=body.agent,
        )
    except Exception:
        pass
    return {"ok": True, "binding": row, "sync_bundle": sync_bundle(project_id)}


@app.post("/api/projects/{project_id}/roles")
def projects_role(project_id: str, body: ProjectRole) -> dict[str, Any]:
    from agentwork_runtime.project_rooms import assign_role

    try:
        data = assign_role(
            project_id,
            session_id=body.session_id,
            agent=body.agent,
            character_id=body.character_id,
            note=body.note,
        )
    except KeyError:
        raise HTTPException(404, "project not found") from None
    return {"ok": True, "roles": data}


@app.post("/api/projects/{project_id}/errors")
def projects_error(project_id: str, body: ProjectErrorIn) -> dict[str, Any]:
    from agentwork_runtime.project_rooms import append_error

    try:
        row = append_error(
            project_id,
            message=body.message,
            agent=body.agent,
            session_id=body.session_id,
            character_id=body.character_id,
            severity=body.severity,
            stack=body.stack,
            context=body.context,
        )
    except KeyError:
        raise HTTPException(404, "project not found") from None
    emit(
        EmitEvent(
            agent=body.agent,
            kind="error",
            title=f"[{body.severity}] {body.message[:80]}",
            body=body.stack[:500] if body.stack else body.message,
            character_id=body.character_id,
            status="error",
            session_id=body.session_id,
            meta={"project_id": project_id, "error_id": row["id"]},
        )
    )
    return {"ok": True, "error": row}


@app.post("/api/projects/{project_id}/journal")
def projects_journal(project_id: str, body: ProjectJournalIn) -> dict[str, Any]:
    from agentwork_runtime.project_rooms import append_journal

    try:
        row = append_journal(
            project_id,
            question=body.question,
            answer=body.answer,
            lesson=body.lesson,
            agent=body.agent,
            session_id=body.session_id,
            character_id=body.character_id,
        )
    except KeyError:
        raise HTTPException(404, "project not found") from None
    return {"ok": True, "entry": row}


@app.post("/api/projects/{project_id}/knowledge")
def projects_knowledge(project_id: str, body: ProjectKnowledgeIn) -> dict[str, Any]:
    from agentwork_runtime.project_rooms import append_knowledge

    try:
        row = append_knowledge(
            project_id,
            section=body.section,
            text=body.text,
            agent=body.agent,
            session_id=body.session_id,
        )
    except KeyError:
        raise HTTPException(404, "project not found") from None
    return row


@app.post("/api/projects/{project_id}/tasks")
def projects_task(project_id: str, body: ProjectTaskIn) -> dict[str, Any]:
    from agentwork_runtime.project_rooms import add_task

    try:
        task = add_task(
            project_id,
            title=body.title,
            assignee_character=body.assignee_character,
            assignee_session=body.assignee_session,
            status=body.status,
            note=body.note,
        )
    except KeyError:
        raise HTTPException(404, "project not found") from None
    return {"ok": True, "task": task}


@app.post("/api/projects/{project_id}/handoff")
def projects_handoff(project_id: str, body: ProjectHandoffIn) -> dict[str, Any]:
    from agentwork_runtime.project_rooms import handoff

    try:
        row = handoff(
            project_id,
            from_session=body.from_session,
            to_character=body.to_character,
            from_agent=body.from_agent,
            summary=body.summary,
            next_steps=body.next_steps,
            risks=body.risks,
        )
    except KeyError:
        raise HTTPException(404, "project not found") from None
    emit(
        EmitEvent(
            agent=body.from_agent or "agent",
            kind="handoff",
            title=f"Handoff -> {body.to_character}",
            body=body.summary[:500],
            character_id=body.to_character,
            status="ok",
            session_id=body.from_session,
            meta={"project_id": project_id},
        )
    )
    return {"ok": True, "handoff": row}


@app.get("/api/projects/{project_id}/sync")
def projects_sync(project_id: str) -> dict[str, Any]:
    from agentwork_runtime.project_rooms import sync_bundle

    try:
        return {"ok": True, "sync_bundle": sync_bundle(project_id)}
    except KeyError:
        raise HTTPException(404, "project not found") from None


# ---- Per-system libraries (docs / images / prompts / skills + thumbs) ----


@app.get("/api/libraries")
def libraries_list() -> dict[str, Any]:
    from agentwork_runtime.library_manager import list_systems

    return {"systems": list_systems()}


@app.post("/api/libraries/ensure")
def libraries_ensure(
    system_id: str = Query(...),
    title: str = Query(""),
    source_path: str = Query(""),
    kind: str = Query("custom"),
) -> dict[str, Any]:
    from agentwork_runtime.library_manager import ensure_system

    meta = ensure_system(system_id, title=title or None, source_path=source_path or None, kind=kind)
    return {"ok": True, "system": meta}


@app.get("/api/libraries/{system_id}/assets")
def libraries_assets(
    system_id: str,
    bucket: str = Query("images"),
    limit: int = Query(120, ge=1, le=500),
) -> dict[str, Any]:
    from agentwork_runtime.library_manager import list_assets

    try:
        items = list_assets(system_id, bucket, limit=limit)
    except KeyError:
        raise HTTPException(404, "unknown system") from None
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return {"system_id": system_id, "bucket": bucket, "count": len(items), "assets": items}


@app.get("/api/libraries/{system_id}/file")
def libraries_file(
    system_id: str,
    bucket: str = Query(...),
    rel: str = Query(...),
):
    from agentwork_runtime.library_manager import resolve_file

    try:
        path = resolve_file(system_id, bucket, rel)
    except KeyError:
        raise HTTPException(404, "unknown system") from None
    except FileNotFoundError:
        raise HTTPException(404, "file not found") from None
    except PermissionError:
        raise HTTPException(403, "forbidden") from None
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return FileResponse(path)


@app.get("/api/libraries/{system_id}/thumb")
def libraries_thumb(system_id: str, rel: str = Query(...)):
    from agentwork_runtime.library_manager import resolve_thumb

    try:
        path = resolve_thumb(system_id, rel)
    except KeyError:
        raise HTTPException(404, "unknown system") from None
    except FileNotFoundError:
        raise HTTPException(404, "not found") from None
    except PermissionError:
        raise HTTPException(403, "forbidden") from None
    return FileResponse(path)


from fastapi import File, Form, UploadFile  # noqa: E402


@app.post("/api/libraries/{system_id}/upload-file")
async def libraries_upload_file(
    system_id: str,
    bucket: str = Query("images"),
    title: str = Query(""),
    note: str = Query(""),
    tags: str = Query(""),
    subdir: str = Query(""),
    file: UploadFile = File(...),
) -> dict[str, Any]:
    from agentwork_runtime.library_manager import save_upload

    data = await file.read()
    tag_list = [t.strip() for t in tags.split(",") if t.strip()]
    try:
        item = save_upload(
            system_id,
            bucket,
            filename=file.filename or "upload.bin",
            data=data,
            title=title,
            tags=tag_list,
            note=note,
            subdir=subdir,
        )
    except KeyError:
        raise HTTPException(404, "unknown system") from None
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    emit(
        EmitEvent(
            agent="human",
            kind="library",
            title=f"Upload [{bucket}] {item.get('name')}",
            body=f"system={system_id}",
            status="ok",
            meta={"system_id": system_id, "bucket": bucket, "rel": item.get("rel")},
        )
    )
    return {"ok": True, "asset": item}


@app.post("/api/libraries/{system_id}/upload-batch")
async def libraries_upload_batch(
    system_id: str,
    bucket: str = Form("documents"),
    title: str = Form(""),
    note: str = Form(""),
    tags: str = Form(""),
    files: list[UploadFile] = File(...),
) -> dict[str, Any]:
    """Upload many files or a whole folder (webkitdirectory). Paths preserved via filename."""
    from agentwork_runtime.library_manager import save_upload_batch

    tag_list = [t.strip() for t in (tags or "").split(",") if t.strip()]
    items: list[dict[str, Any]] = []
    for f in files:
        try:
            data = await f.read()
        except Exception as e:
            items.append({"filename": f.filename or "?", "data": b"", "_err": str(e)})
            continue
        # Prefer Content-Disposition filename (may include relative path)
        name = f.filename or "upload.bin"
        items.append({"filename": name, "data": data})
    # filter empty error stubs
    clean = [x for x in items if x.get("data") is not None and "_err" not in x]
    err_early = [{"filename": x["filename"], "error": x["_err"]} for x in items if "_err" in x]
    try:
        result = save_upload_batch(
            system_id,
            bucket,
            clean,
            title=title,
            tags=tag_list,
            note=note,
        )
    except KeyError:
        raise HTTPException(404, "unknown system") from None
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    result["errors"] = (result.get("errors") or []) + err_early
    emit(
        EmitEvent(
            agent="human",
            kind="library",
            title=f"Batch upload [{bucket}] Ã—{result.get('count', 0)}",
            body=f"system={system_id} errors={len(result.get('errors') or [])}",
            status="ok" if not result.get("errors") else "warn",
            meta={"system_id": system_id, "bucket": bucket, "count": result.get("count")},
        )
    )
    return result


def _hub_safe_dest(dest_dir: str, rel_name: str) -> Path:
    """Resolve write path under E:\\ hub only; preserve relative folder tree."""
    from agentwork_runtime.library_manager import _safe_rel_path

    hub = HUB.resolve()
    base = Path(dest_dir).resolve()
    if not str(base).lower().startswith(str(hub).lower()):
        raise PermissionError("Only paths under E:\\ hub allowed")
    rel = _safe_rel_path(rel_name)
    if not rel.name:
        raise ValueError("empty filename")
    target = (base / rel).resolve()
    if not str(target).lower().startswith(str(hub).lower()):
        raise PermissionError("path escape blocked")
    target.parent.mkdir(parents=True, exist_ok=True)
    return target


@app.post("/api/workspace/upload")
async def workspace_upload(
    dest_dir: str = Query("E:\\"),
    files: list[UploadFile] = File(...),
) -> dict[str, Any]:
    """Upload files or full folder tree into a directory under E:\\ hub."""
    saved: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    for f in files:
        name = f.filename or "upload.bin"
        try:
            data = await f.read()
            target = _hub_safe_dest(dest_dir, name)
            if target.exists():
                stem, suf = target.stem, target.suffix
                target = target.parent / f"{stem}-{uuid.uuid4().hex[:6]}{suf}"
            target.write_bytes(data)
            saved.append(
                {
                    "name": target.name,
                    "path": str(target),
                    "rel": name.replace("\\", "/"),
                    "size": len(data),
                }
            )
        except Exception as e:
            errors.append({"filename": name, "error": str(e)})
    emit(
        EmitEvent(
            agent="human",
            kind="workspace",
            title=f"Workspace upload Ã—{len(saved)} â†’ {dest_dir}",
            body=f"errors={len(errors)}",
            status="ok" if not errors else "warn",
            meta={"dest_dir": dest_dir, "count": len(saved)},
        )
    )
    return {
        "ok": True,
        "dest_dir": dest_dir,
        "count": len(saved),
        "files": saved,
        "errors": errors,
    }


@app.post("/api/libraries/{system_id}/index-skills")
def libraries_index_skills(system_id: str) -> dict[str, Any]:
    from agentwork_runtime.library_manager import index_source_skills, load_registry

    reg = load_registry()
    src = None
    for s in reg.get("systems") or []:
        if s.get("id") == system_id:
            src = s.get("source_path")
            break
    try:
        return index_source_skills(system_id, src)
    except FileNotFoundError as e:
        raise HTTPException(404, str(e)) from e
    except KeyError:
        raise HTTPException(404, "unknown system") from None


@app.post("/api/libraries/{system_id}/index-prompts")
def libraries_index_prompts(system_id: str) -> dict[str, Any]:
    from agentwork_runtime.library_manager import index_source_prompts, load_registry

    reg = load_registry()
    src = None
    for s in reg.get("systems") or []:
        if s.get("id") == system_id:
            src = s.get("source_path")
            break
    try:
        return index_source_prompts(system_id, src)
    except FileNotFoundError as e:
        raise HTTPException(404, str(e)) from e
    except KeyError:
        raise HTTPException(404, "unknown system") from None



@app.get("/api/ui-design/crew")
def ui_design_crew() -> dict[str, Any]:
    """Open Design UI agent crew for desktop-only design work."""
    import yaml  # type: ignore
    from pathlib import Path as P
    reg_path = HUB / "agents" / "ui-design" / "registry.yaml"
    chars_dir = HUB / "agents" / "ui-design" / "characters"
    data: dict[str, Any] = {"characters": [], "profiles": {}}
    if reg_path.exists():
        try:
            data = yaml.safe_load(reg_path.read_text(encoding="utf-8")) or data
        except Exception as e:
            data["error"] = str(e)
    # attach file paths
    for c in data.get("characters") or []:
        cid = c.get("id")
        if not cid:
            continue
        # find 0N-id.md
        matches = list(chars_dir.glob(f"*-{cid}.md"))
        c["file"] = str(matches[0]) if matches else None
        if matches and matches[0].exists():
            try:
                c["body_preview"] = matches[0].read_text(encoding="utf-8-sig")[:800]
            except Exception:
                pass
    data["open_design_source"] = r"D:\open-design-main\open-design-main"
    data["design_system"] = str(HUB / "agents" / "ui-design" / "design-systems" / "agentwork-workspace" / "DESIGN.md")
    data["lobehub_design"] = str(HUB / "agents" / "ui-design" / "design-systems" / "lobehub-DESIGN.md")
    data["howto_vi"] = (
        "Chá»n role Open Design â†’ táº¡o Multi-session vá»›i character_id Ä‘Ã³ + folder project. "
        "Agent desktop (Claude/Codex/Grok) má»Ÿ cÃ¹ng folder vÃ  lÃ m theo card."
    )
    return data


@app.get("/api/ui-design/character/{char_id}")
def ui_design_character(char_id: str) -> dict[str, Any]:
    from pathlib import Path as P
    chars_dir = HUB / "agents" / "ui-design" / "characters"
    matches = list(chars_dir.glob(f"*-{char_id}.md"))
    if not matches:
        raise HTTPException(404, "UI character not found")
    body = matches[0].read_text(encoding="utf-8-sig")
    return {"id": char_id, "path": str(matches[0]), "body": body}

@app.get("/api/workspace/files")
def workspace_files(path: str = Query("E:\\")) -> dict[str, Any]:
    p = Path(path)
    try:
        resolved = p.resolve()
    except Exception as e:
        raise HTTPException(400, str(e)) from e
    hub = HUB.resolve()
    # allow E: hub tree only
    if not str(resolved).lower().startswith(str(hub).lower()):
        # also allow listing hub root only
        if str(resolved).lower().rstrip("\\/") not in {str(hub).lower().rstrip("\\/")}:
            raise HTTPException(403, "Only paths under E:\\ hub allowed")
    if not resolved.exists():
        raise HTTPException(404, "Not found")
    if resolved.is_file():
        return {"type": "file", "path": str(resolved), "name": resolved.name, "size": resolved.stat().st_size}
    entries: list[dict[str, Any]] = []
    try:
        children = list(resolved.iterdir())
    except PermissionError as e:
        raise HTTPException(403, str(e)) from e
    except OSError as e:
        raise HTTPException(500, f"Cannot list directory: {e}") from e

    import stat as _stat

    for child in children:
        try:
            # follow_symlinks=False avoids broken Windows reparse points (WinError 4392)
            st = child.stat(follow_symlinks=False)
            is_dir = _stat.S_ISDIR(st.st_mode)
            is_file = _stat.S_ISREG(st.st_mode)
            entries.append(
                {
                    "name": child.name,
                    "path": str(child),
                    "is_dir": is_dir,
                    "is_link": bool(child.is_symlink()) if hasattr(child, "is_symlink") else False,
                    "broken": False,
                    "size": st.st_size if is_file else None,
                    "mtime": datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat(),
                }
            )
        except OSError as e:
            # Broken junction (e.g. E:\acorn) â€” still show name, mark broken
            entries.append(
                {
                    "name": child.name,
                    "path": str(child),
                    "is_dir": True,
                    "broken": True,
                    "size": None,
                    "mtime": None,
                    "error": str(e),
                }
            )

    entries.sort(key=lambda x: (not x.get("is_dir"), (x.get("name") or "").lower()))
    return {"type": "dir", "path": str(resolved), "entries": entries[:500]}


@app.get("/api/file")
def read_file(path: str = Query(...)) -> dict[str, Any]:
    p = Path(path)
    try:
        resolved = p.resolve()
    except Exception as e:
        raise HTTPException(400, str(e)) from e
    if not str(resolved).lower().startswith(str(HUB.resolve()).lower()):
        raise HTTPException(403, "Only paths under E:\\ allowed")
    if not resolved.exists() or not resolved.is_file():
        raise HTTPException(404, "Not found")
    suffix = resolved.suffix.lower()
    media = suffix in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".mp4", ".webm", ".svg"}
    if media:
        return {
            "path": str(resolved),
            "media": True,
            "media_url": f"/api/media?path={resolved.as_posix()}",
            "suffix": suffix,
            "size": resolved.stat().st_size,
        }
    if suffix not in {".md", ".json", ".yaml", ".yml", ".txt", ".log", ".jsonl", ".py", ".ps1", ".toml", ".csv"}:
        raise HTTPException(400, f"Preview not allowed for {suffix}")
    text = resolved.read_text(encoding="utf-8-sig", errors="replace")
    if len(text) > 200_000:
        text = text[:200_000] + "\n...(truncated)"
    return {"path": str(resolved), "content": text, "size": resolved.stat().st_size, "media": False}


@app.get("/api/media")
def media(path: str = Query(...)):
    p = Path(path).resolve()
    if not str(p).lower().startswith(str(HUB.resolve()).lower()):
        raise HTTPException(403, "Only E:\\ media")
    if not p.exists() or not p.is_file():
        raise HTTPException(404)
    return FileResponse(p)


@app.get("/api/terminal/log")
def terminal_log(limit: int = 80) -> dict[str, Any]:
    if not TERM_LOG.exists():
        return {"lines": []}
    lines = TERM_LOG.read_text(encoding="utf-8-sig", errors="replace").splitlines()[-limit:]
    parsed = []
    for line in lines:
        try:
            parsed.append(json.loads(line))
        except Exception:
            parsed.append({"raw": line})
    return {"lines": parsed}


@app.post("/api/terminal/run")
def terminal_run(cmd: TermCommand) -> dict[str, Any]:
    """
    Restricted command runner for observability (not a full shell).
    Allowlist: dir/ls listing helpers, status scripts under E:\\scripts.
    """
    cwd = Path(cmd.cwd)
    if not str(cwd.resolve()).lower().startswith(str(HUB.resolve()).lower()):
        raise HTTPException(403, "cwd must be under E:\\")

    allowed_prefixes = (
        "powershell -File E:\\scripts\\",
        "powershell -File E:/scripts/",
        "E:\\scripts\\",
        "dir ",
        "Get-ChildItem ",
        "Get-Process ",
        "type ",
        "Get-Content ",
    )
    c = cmd.command.strip()
    if not any(c.startswith(p) or c.lower().startswith(p.lower()) for p in allowed_prefixes):
        # also allow simple relative status
        if c not in {"status", "crew", "health"}:
            raise HTTPException(
                400,
                "Command not allowlisted. Use E:\\scripts\\*.ps1, dir, Get-ChildItem, Get-Process, or keywords: status|crew|health",
            )

    if c == "status":
        c = 'powershell -NoProfile -File "E:\\scripts\\status.ps1"'
    elif c == "crew":
        c = (
            'powershell -NoProfile -Command "'
            "$env:PYTHONPATH='E:\\agents\\runtime'; "
            "E:\\standards\\maf\\.venv\\Scripts\\python.exe -m agentwork_runtime list-crew\""
        )
    elif c == "health":
        c = 'powershell -NoProfile -Command "Invoke-RestMethod http://127.0.0.1:8080/api/health | ConvertTo-Json"'

    try:
        completed = subprocess.run(
            c,
            shell=True,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=60,
        )
        entry = {
            "ts": utcnow(),
            "command": c,
            "cwd": str(cwd),
            "exit_code": completed.returncode,
            "stdout": (completed.stdout or "")[-8000:],
            "stderr": (completed.stderr or "")[-4000:],
        }
    except subprocess.TimeoutExpired:
        entry = {
            "ts": utcnow(),
            "command": c,
            "cwd": str(cwd),
            "exit_code": -1,
            "stdout": "",
            "stderr": "timeout after 60s",
        }

    with TERM_LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return {"ok": True, "result": entry}


@app.get("/api/browser/bookmarks")
def browser_bookmarks() -> dict[str, Any]:
    return {
        "bookmarks": [
            {"title": "Agentwork Console", "url": "http://127.0.0.1:8080/"},
            {"title": "Console API docs", "url": "http://127.0.0.1:8080/docs"},
            {"title": "MAF DevUI (if started)", "url": "http://127.0.0.1:8081/"},
            {"title": "Microsoft Agent Framework", "url": "https://github.com/microsoft/agent-framework"},
            {"title": "LangGraph", "url": "https://github.com/langchain-ai/langgraph"},
            {"title": "CrewAI", "url": "https://github.com/crewAIInc/crewAI"},
            {"title": "Open Multi-Agent Canvas", "url": "https://github.com/CopilotKit/open-multi-agent-canvas"},
            {"title": "Mission Control", "url": "https://github.com/builderz-labs/mission-control"},
            {"title": "AgentForge", "url": "https://github.com/Poolchaos/AgentForge"},
            {"title": "Langfuse", "url": "https://github.com/langfuse/langfuse"},
        ],
        "note": "Embedded iframe only works for same-origin or sites allowing embed. External GitHub opens in new tab.",
    }


# ---------------------------------------------------------------------------
# Flows (Langflow-inspired visual builder) â€” local JSON under workflows/flows
# ---------------------------------------------------------------------------


class FlowSave(BaseModel):
    id: str | None = None
    name: str = "Untitled flow"
    description: str = ""
    nodes: list[dict[str, Any]] = Field(default_factory=list)
    edges: list[dict[str, Any]] = Field(default_factory=list)
    playground: dict[str, Any] | None = None
    template: bool = False


class FlowPlaygroundReq(BaseModel):
    prompt: str = ""
    agent: str = "grok"
    dry_run: bool = True


def _safe_flow_id(raw: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9._-]+", "-", (raw or "").strip())[:80]
    return cleaned or f"flow-{uuid.uuid4().hex[:10]}"


def _flow_path(flow_id: str) -> Path:
    return FLOWS / f"{_safe_flow_id(flow_id)}.json"


def _list_flows() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    if not FLOWS.exists():
        return items
    for p in sorted(FLOWS.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
        data = _read_json(p) or {}
        items.append(
            {
                "id": data.get("id") or p.stem,
                "name": data.get("name") or p.stem,
                "description": data.get("description") or "",
                "template": bool(data.get("template")),
                "node_count": len(data.get("nodes") or []),
                "edge_count": len(data.get("edges") or []),
                "path": str(p),
                "updated": datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).isoformat(),
            }
        )
    return items


def _flow_components_catalog() -> dict[str, Any]:
    """Component palette inspired by Langflow Core/Bundles."""
    reg = _load_registry()
    x16 = []
    for c in reg.get("characters") or []:
        cid = c.get("id") or ""
        team = (c.get("team") or c.get("group") or "harness").lower()
        if "red" in team or "red" in cid:
            cat = "red"
        elif "blue" in team or "blue" in cid:
            cat = "blue"
        elif "purple" in team or "purple" in cid or "devil" in cid:
            cat = "purple"
        elif any(x in cid for x in ("carto", "inspect", "code-reader")):
            cat = "recon"
        elif any(x in cid for x in ("risk", "gate", "memory")):
            cat = "governance"
        else:
            cat = "harness"
        x16.append(
            {
                "type": "agent",
                "id": cid,
                "label": c.get("name_vi") or c.get("name") or cid,
                "character_id": cid,
                "category": cat,
                "authority": c.get("authority") or "",
                "bundle": "TrustLayer x16",
            }
        )

    od_chars: list[dict[str, Any]] = []
    od_reg = HUB / "agents" / "ui-design" / "registry.yaml"
    if od_reg.exists():
        try:
            import yaml  # type: ignore

            od = yaml.safe_load(od_reg.read_text(encoding="utf-8")) or {}
            for c in od.get("characters") or []:
                cid = c.get("id") or ""
                od_chars.append(
                    {
                        "type": "agent",
                        "id": cid,
                        "label": c.get("name_vi") or c.get("name") or cid,
                        "character_id": cid,
                        "category": "od",
                        "authority": c.get("authority") or "",
                        "bundle": "Open Design",
                    }
                )
        except Exception:
            pass

    core = [
        {"type": "input", "id": "chat-input", "label": "Chat / Scope Input", "category": "io", "bundle": "Core"},
        {"type": "output", "id": "chat-output", "label": "Chat / Report Output", "category": "io", "bundle": "Core"},
        {
            "type": "hitl",
            "id": "hitl-approve",
            "label": "HITL Gate",
            "category": "control",
            "authority": "HUMAN_APPROVAL_REQUIRED",
            "bundle": "Core",
        },
        {"type": "tool", "id": "tool-workspace", "label": "Workspace / Files", "category": "tool", "bundle": "Core"},
        {"type": "tool", "id": "tool-journal", "label": "Journal / Memory", "category": "tool", "bundle": "Core"},
        {"type": "tool", "id": "tool-obs", "label": "Obs / Tokens", "category": "tool", "bundle": "Core"},
        {"type": "phase", "id": "phase-block", "label": "Phase (sequential/concurrent)", "category": "control", "bundle": "Core"},
    ]
    return {
        "inspired_by": "https://github.com/langflow-ai Â· docs.langflow.org visual editor",
        "design_doc": str(HUB / "agents" / "ui-design" / "design-systems" / "langflow-DESIGN.md"),
        "bundles": {
            "Core": core,
            "TrustLayer x16": x16,
            "Open Design": od_chars,
        },
        "categories": ["io", "harness", "recon", "red", "blue", "purple", "governance", "od", "tool", "control"],
    }


@app.get("/api/flows")
def flows_list() -> dict[str, Any]:
    return {
        "count": len(_list_flows()),
        "flows": _list_flows(),
        "flows_dir": str(FLOWS),
        "inspired_by": "langflow-ai",
    }


@app.get("/api/flows/components")
def flows_components() -> dict[str, Any]:
    return _flow_components_catalog()


@app.get("/api/flows/{flow_id}")
def flows_get(flow_id: str) -> dict[str, Any]:
    p = _flow_path(flow_id)
    if not p.exists():
        # allow stem without prefix
        alt = FLOWS / f"{flow_id}.json"
        p = alt if alt.exists() else p
    data = _read_json(p)
    if not data:
        raise HTTPException(404, f"Flow not found: {flow_id}")
    data["_path"] = str(p)
    return data


@app.post("/api/flows")
def flows_save(body: FlowSave) -> dict[str, Any]:
    fid = _safe_flow_id(body.id or f"flow-{uuid.uuid4().hex[:10]}")
    payload = {
        "id": fid,
        "name": body.name,
        "description": body.description,
        "template": body.template,
        "nodes": body.nodes,
        "edges": body.edges,
        "playground": body.playground or {"phases": [], "default_prompt": ""},
        "updated": utcnow(),
        "source_inspired": "langflow-ai (local AGENTWORK adaptation)",
    }
    p = _flow_path(fid)
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    emit(
        EmitEvent(
            agent="system",
            kind="flow",
            title=f"Flow saved: {payload['name']}",
            body=f"{fid} Â· {len(body.nodes)} nodes Â· {len(body.edges)} edges",
            status="ok",
            meta={"flow_id": fid, "path": str(p)},
        )
    )
    return {"ok": True, "flow": payload, "path": str(p)}


@app.post("/api/flows/{flow_id}/playground")
def flows_playground(flow_id: str, body: FlowPlaygroundReq) -> dict[str, Any]:
    """Langflow-style Playground: walk nodes in topological-ish order, emit step events (dry-run)."""
    p = _flow_path(flow_id)
    if not p.exists():
        p = FLOWS / f"{flow_id}.json"
    data = _read_json(p)
    if not data:
        raise HTTPException(404, f"Flow not found: {flow_id}")

    nodes = {n["id"]: n for n in (data.get("nodes") or []) if n.get("id")}
    edges = data.get("edges") or []
    incoming: dict[str, int] = {nid: 0 for nid in nodes}
    outs: dict[str, list[str]] = {nid: [] for nid in nodes}
    for e in edges:
        a, b = e.get("from"), e.get("to")
        if a in nodes and b in nodes:
            outs[a].append(b)
            incoming[b] = incoming.get(b, 0) + 1

    # Kahn-ish order; fall back to list order
    queue = [nid for nid, deg in incoming.items() if deg == 0]
    order: list[str] = []
    seen: set[str] = set()
    while queue:
        nid = queue.pop(0)
        if nid in seen:
            continue
        seen.add(nid)
        order.append(nid)
        for nxt in outs.get(nid, []):
            incoming[nxt] -= 1
            if incoming[nxt] <= 0:
                queue.append(nxt)
    for nid in nodes:
        if nid not in seen:
            order.append(nid)

    steps: list[dict[str, Any]] = []
    prompt = (body.prompt or (data.get("playground") or {}).get("default_prompt") or "").strip()
    steps.append(
        {
            "step": 0,
            "node_id": "_prompt",
            "type": "input",
            "label": "Playground prompt",
            "status": "ok",
            "message": prompt or "(empty prompt)",
        }
    )

    for i, nid in enumerate(order, start=1):
        n = nodes[nid]
        ntype = n.get("type") or "agent"
        label = n.get("label") or nid
        char = n.get("character_id") or ""
        status = "ok"
        message = f"Run {ntype}: {label}"
        if ntype == "hitl":
            status = "blocked"
            message = f"HITL required ({n.get('authority') or 'HUMAN_APPROVAL_REQUIRED'}) â€” pause before downstream"
        elif ntype == "input":
            message = f"Accept input Â· {prompt[:200]}"
        elif ntype == "output":
            message = f"Produce output / handoff from upstream of {label}"
        elif ntype == "tool":
            message = f"Tool call stub: {label} (local desktop only)"
        elif ntype == "agent":
            message = f"Agent step Â· character={char or label} Â· host={body.agent}"

        step = {
            "step": i,
            "node_id": nid,
            "type": ntype,
            "label": label,
            "character_id": char,
            "category": n.get("category"),
            "status": status,
            "message": message,
        }
        steps.append(step)

        if not body.dry_run:
            emit(
                EmitEvent(
                    agent=body.agent,
                    kind="playground" if ntype != "hitl" else "hitl",
                    title=f"[Flow {flow_id}] {label}",
                    body=message,
                    character_id=char or None,
                    authority=n.get("authority") if ntype == "hitl" else None,
                    status=status,
                    meta={"flow_id": flow_id, "node_id": nid, "type": ntype},
                )
            )

    # summary event always
    emit(
        EmitEvent(
            agent=body.agent,
            kind="playground",
            title=f"Playground Â· {data.get('name') or flow_id}",
            body=f"{len(steps)} steps Â· dry_run={body.dry_run} Â· prompt={prompt[:300]}",
            status="done" if body.dry_run else "running",
            meta={"flow_id": flow_id, "steps": len(steps)},
        )
    )

    return {
        "ok": True,
        "flow_id": flow_id,
        "name": data.get("name"),
        "dry_run": body.dry_run,
        "prompt": prompt,
        "order": order,
        "steps": steps,
        "inspired_by": "Langflow Playground (local simulation)",
        "hint_vi": "Dry-run mÃ´ phá»ng thá»© tá»± node. Bá» dry_run Ä‘á»ƒ ghi events vÃ o Timeline. Agent desktop tháº­t: má»Ÿ Claude/Codex/Grok theo character_id.",
    }


class UserSettingsBody(BaseModel):
    """Opaque client settings blob (theme, poll, paths, weights, â€¦)."""

    model_config = {"extra": "allow"}


@app.get("/api/settings")
def settings_get() -> dict[str, Any]:
    data = _read_json(USER_SETTINGS)
    return {
        "ok": True,
        "path": str(USER_SETTINGS),
        "exists": USER_SETTINGS.exists(),
        "settings": data,
        "updated": (
            datetime.fromtimestamp(USER_SETTINGS.stat().st_mtime, timezone.utc).isoformat()
            if USER_SETTINGS.exists()
            else None
        ),
    }


@app.post("/api/settings")
def settings_save(body: dict[str, Any]) -> dict[str, Any]:
    """Persist browser settings to hub so all desktops can pull the same prefs."""
    payload = dict(body or {})
    payload["_saved_at"] = utcnow()
    payload["_source"] = "agentwork-console"
    USER_SETTINGS.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    emit(
        EmitEvent(
            agent="system",
            kind="settings",
            title="User settings saved to hub",
            body=f"keys={len(payload)} Â· {USER_SETTINGS}",
            status="ok",
            meta={"path": str(USER_SETTINGS)},
        )
    )
    return {"ok": True, "path": str(USER_SETTINGS), "keys": list(payload.keys())}


@app.delete("/api/settings")
def settings_delete() -> dict[str, Any]:
    if USER_SETTINGS.exists():
        USER_SETTINGS.unlink()
    return {"ok": True, "deleted": True, "path": str(USER_SETTINGS)}


@app.get("/api/stack")
def stack_map() -> dict[str, Any]:
    """Curated repo map for completing the AI OS dashboard."""
    return {
        "current": {
            "console": "E:\\agents\\console (this UI)",
            "maf": "E:\\standards\\maf\\.venv agent-framework 1.11",
            "crew": "E:\\agents\\characters x16 TrustLayer",
            "flows": str(FLOWS),
            "settings": str(USER_SETTINGS),
            "langflow_design": str(HUB / "agents" / "ui-design" / "design-systems" / "langflow-DESIGN.md"),
        },
        "layers": [
            {
                "layer": "orchestration",
                "repos": [
                    {"name": "Langflow", "url": "https://github.com/langflow-ai/langflow", "use": "Visual flow UX model â€” Console Flow tab (palette + playground)"},
                    {"name": "LangGraph", "url": "https://github.com/langchain-ai/langgraph", "use": "Stateful multi-agent graphs, HITL, checkpoints"},
                    {"name": "CrewAI", "url": "https://github.com/crewAIInc/crewAI", "use": "Role crews map to TrustLayer x16"},
                    {"name": "Microsoft Agent Framework", "url": "https://github.com/microsoft/agent-framework", "use": "Installed â€” production agents/workflows/DevUI"},
                ],
            },
            {
                "layer": "visual_graph",
                "repos": [
                    {"name": "AgentForge", "url": "https://github.com/Poolchaos/AgentForge", "use": "React Flow canvas + LangGraph"},
                    {"name": "AgentMesh", "url": "https://github.com/Nuraj250/AgentMesh", "use": "Cytoscape graph + Socket.IO"},
                    {"name": "Lattice", "url": "https://github.com/DahunHan/lattice", "use": "Auto project graph"},
                    {"name": "MultiAgentResearchGraph", "url": "https://github.com/erickyegon/MultiAgentResearchGraph", "use": "Plotly knowledge graph"},
                ],
            },
            {
                "layer": "chat_session_ops",
                "repos": [
                    {"name": "Open Multi-Agent Canvas", "url": "https://github.com/CopilotKit/open-multi-agent-canvas", "use": "ChatGPT-like multi-agent chat"},
                    {"name": "Mission Control", "url": "https://github.com/builderz-labs/mission-control", "use": "Kanban + fleet + cost"},
                    {"name": "Flock", "url": "https://github.com/Onelevenvy/flock", "use": "Desktop ReactFlow harness"},
                ],
            },
            {
                "layer": "observability",
                "repos": [
                    {"name": "Langfuse", "url": "https://github.com/langfuse/langfuse", "use": "Token/trace/eval deep observability"},
                ],
            },
        ],
        "integration_order": [
            "1. This Console (ops hub) â€” NOW",
            "2. Flow tab (Langflow-inspired palette + playground) â€” NOW",
            "3. Langfuse for token/trace fidelity",
            "4. LangGraph or keep MAF for workflow engine",
            "5. Open Multi-Agent Canvas or Mission Control for chat/kanban UX",
            "6. AgentForge/AgentMesh if full React Flow drag-edge required",
        ],
    }


@app.post("/api/seed-from-hub")
def seed_from_hub() -> dict[str, Any]:
    created = 0
    for item in _list_json_files(TRACES, limit=15):
        data = item.get("data") or {}
        kind = "preflight" if "preflight" in item["name"] else "status"
        emit(
            EmitEvent(
                agent=str(data.get("agent") or "system"),
                kind=kind,
                title=f"Trace: {item['name']}",
                body=json.dumps(data, ensure_ascii=False)[:1500] if data else item["path"],
                status="ok" if data.get("ok", True) else "error",
                meta={"source": item["path"]},
            )
        )
        created += 1
    for item in _list_json_files(WORKFLOWS, limit=8):
        data = item.get("data") or {}
        emit(
            EmitEvent(
                agent=str(data.get("host_agent") or "system"),
                kind="plan",
                title=f"Plan: {item['name']}",
                body=str(data.get("goal") or "")[:1200],
                status="done",
                meta={"source": item["path"]},
            )
        )
        created += 1
    for item in _list_md_tree(JOURNAL, limit=10):
        if item["name"] in {"INDEX.md", "_DAY.md"}:
            continue
        emit(
            EmitEvent(
                agent="human",
                kind="journal",
                title=f"Journal: {item['rel']}",
                body=item["path"],
                status="done",
            )
        )
        created += 1
    return {"ok": True, "created": created}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


if STATIC.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")


def main() -> None:
    import uvicorn

    host = os.environ.get("AGENTWORK_CONSOLE_HOST", "127.0.0.1")
    port = int(os.environ.get("AGENTWORK_CONSOLE_PORT", "8080"))
    uvicorn.run("app:app", host=host, port=port, reload=False, app_dir=str(CONSOLE_DIR))


if __name__ == "__main__":
    main()
