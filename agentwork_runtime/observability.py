"""Local observability store + optional Langfuse cloud/self-host bridge."""
from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HUB = Path(os.environ.get("AGENTWORK_HUB", "E:/"))
CONFIG_PATH = HUB / "observability" / "config.json"
LOCAL = HUB / "agents" / "observability"
TRACES = LOCAL / "traces"
GENS = LOCAL / "generations"
STREAM = LOCAL / "stream.jsonl"

for d in (TRACES, GENS):
    d.mkdir(parents=True, exist_ok=True)


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_config() -> dict[str, Any]:
    if CONFIG_PATH.exists():
        try:
            return json.loads(CONFIG_PATH.read_text(encoding="utf-8-sig"))
        except Exception:
            pass
    return {
        "mode": "local",
        "langfuse_host": "http://127.0.0.1:3000",
        "public_key": "",
        "secret_key": "",
        "local_store": str(LOCAL),
    }


def save_config(cfg: dict[str, Any]) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2), encoding="utf-8")


def _append_stream(row: dict[str, Any]) -> None:
    with STREAM.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def list_local_traces(limit: int = 100) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if STREAM.exists():
        for line in STREAM.read_text(encoding="utf-8-sig", errors="replace").splitlines()[-limit * 2 :]:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception:
                continue
    rows.sort(key=lambda x: x.get("ts") or "", reverse=True)
    return rows[:limit]


def record_generation(
    *,
    agent: str,
    model: str = "",
    name: str = "generation",
    input_text: str = "",
    output_text: str = "",
    tokens_in: int = 0,
    tokens_out: int = 0,
    cost_usd: float = 0.0,
    session_id: str | None = None,
    character_id: str | None = None,
    metadata: dict[str, Any] | None = None,
    level: str = "DEFAULT",
) -> dict[str, Any]:
    """Record a generation/trace step locally and optionally push to Langfuse."""
    cfg = load_config()
    trace_id = f"tr-{uuid.uuid4().hex[:16]}"
    gen_id = f"gen-{uuid.uuid4().hex[:12]}"
    row = {
        "id": gen_id,
        "trace_id": trace_id,
        "type": "generation",
        "ts": utcnow(),
        "agent": agent,
        "model": model,
        "name": name,
        "input": input_text[:8000],
        "output": output_text[:8000],
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "cost_usd": cost_usd,
        "session_id": session_id,
        "character_id": character_id,
        "metadata": metadata or {},
        "level": level,
        "sink": "local",
    }

    # local durable files
    (GENS / f"{gen_id}.json").write_text(json.dumps(row, indent=2, ensure_ascii=False), encoding="utf-8")
    _append_stream(row)

    # optional Langfuse remote
    if cfg.get("mode") == "langfuse" and cfg.get("public_key") and cfg.get("secret_key"):
        try:
            remote = _push_langfuse(cfg, row)
            row["sink"] = "langfuse"
            row["langfuse"] = remote
            _append_stream({"type": "langfuse_ack", "ts": utcnow(), "gen_id": gen_id, "remote": remote})
        except Exception as e:
            row["langfuse_error"] = str(e)
            _append_stream({"type": "langfuse_error", "ts": utcnow(), "error": str(e), "gen_id": gen_id})

    return row


def _push_langfuse(cfg: dict[str, Any], row: dict[str, Any]) -> dict[str, Any]:
    """Push via official Langfuse Python SDK if available."""
    from langfuse import Langfuse

    host = cfg.get("langfuse_host") or "http://127.0.0.1:3000"
    client = Langfuse(
        public_key=cfg["public_key"],
        secret_key=cfg["secret_key"],
        host=host,
    )
    # SDK v3/v4 style: start_span / generation helpers vary — use update_current if needed
    # Prefer create_event style robust path via trace + generation
    try:
        # langfuse 3.x/4.x Python
        with client.start_as_current_span(name=row.get("name") or "agentwork") as span:
            span.update_trace(
                session_id=row.get("session_id"),
                user_id=row.get("agent"),
                metadata={
                    "character_id": row.get("character_id"),
                    **(row.get("metadata") or {}),
                },
            )
            gen = client.start_generation(
                name=row.get("name") or "generation",
                model=row.get("model") or None,
                input=row.get("input"),
                metadata={"agent": row.get("agent"), "character_id": row.get("character_id")},
            )
            gen.update(
                output=row.get("output"),
                usage_details={
                    "input": int(row.get("tokens_in") or 0),
                    "output": int(row.get("tokens_out") or 0),
                },
            )
            if row.get("cost_usd"):
                try:
                    gen.update(cost_details={"total": float(row["cost_usd"])})
                except Exception:
                    pass
            gen.end()
        client.flush()
        return {"ok": True, "host": host}
    except Exception:
        # fallback older API
        try:
            trace = client.trace(
                name=row.get("name") or "agentwork",
                session_id=row.get("session_id"),
                user_id=row.get("agent"),
                metadata={"character_id": row.get("character_id"), **(row.get("metadata") or {})},
            )
            trace.generation(
                name=row.get("name") or "generation",
                model=row.get("model") or None,
                input=row.get("input"),
                output=row.get("output"),
                usage={
                    "input": int(row.get("tokens_in") or 0),
                    "output": int(row.get("tokens_out") or 0),
                },
                metadata={"agent": row.get("agent")},
            )
            client.flush()
            return {"ok": True, "host": host, "api": "legacy"}
        except Exception as e2:
            raise e2


def status() -> dict[str, Any]:
    cfg = load_config()
    mode = cfg.get("mode") or "local"
    remote_ok = None
    remote_error = None
    if mode == "langfuse":
        try:
            import urllib.request

            host = (cfg.get("langfuse_host") or "http://127.0.0.1:3000").rstrip("/")
            req = urllib.request.Request(host + "/api/public/health", method="GET")
            with urllib.request.urlopen(req, timeout=3) as resp:
                remote_ok = resp.status == 200
        except Exception as e:
            remote_ok = False
            remote_error = str(e)
    local_count = len(list_local_traces(500))
    return {
        "mode": mode,
        "langfuse_host": cfg.get("langfuse_host"),
        "public_key_set": bool(cfg.get("public_key")),
        "secret_key_set": bool(cfg.get("secret_key")),
        "local_store": str(LOCAL),
        "local_events": local_count,
        "remote_reachable": remote_ok,
        "remote_error": remote_error,
        "docker_compose": str(HUB / "observability" / "langfuse" / "docker-compose.yml"),
        "config_path": str(CONFIG_PATH),
    }
