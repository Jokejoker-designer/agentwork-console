"""Multi-session chat store for Agentwork Console."""
from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HUB = Path(os.environ.get("AGENTWORK_HUB", "E:/"))
CHAT = HUB / "agents" / "chat"
SESS = CHAT / "sessions"
MSGS = CHAT / "messages"

for d in (SESS, MSGS):
    d.mkdir(parents=True, exist_ok=True)


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sess_path(sid: str) -> Path:
    return SESS / f"{sid}.json"


def _msg_path(sid: str) -> Path:
    return MSGS / f"{sid}.jsonl"


def list_sessions(limit: int = 100) -> list[dict[str, Any]]:
    files = sorted(SESS.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:limit]
    out = []
    for f in files:
        try:
            data = json.loads(f.read_text(encoding="utf-8-sig"))
            out.append(data)
        except Exception:
            continue
    return out


def get_session(sid: str) -> dict[str, Any] | None:
    p = _sess_path(sid)
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8-sig"))


def create_session(
    *,
    title: str = "New chat",
    agent: str = "grok",
    character_id: str | None = "lead-orchestrator",
    project: str | None = "agentwork",
    profile: str | None = None,
    folder: str | None = None,
    project_id: str | None = None,
) -> dict[str, Any]:
    sid = f"chat-{uuid.uuid4().hex[:12]}"
    # Optional: bind to shared project room by folder path
    bound_project_id = project_id
    sync_bundle = None
    if folder and not bound_project_id:
        try:
            from agentwork_runtime.project_rooms import bind_session, get_or_create_project, sync_bundle as mk_bundle

            room = get_or_create_project(folder)
            bound_project_id = room["meta"]["id"]
            bind_session(
                bound_project_id,
                session_id=sid,
                agent=agent,
                character_id=character_id,
                title=title,
                harness="console",
            )
            sync_bundle = mk_bundle(bound_project_id)
        except Exception:
            bound_project_id = bound_project_id
    elif bound_project_id:
        try:
            from agentwork_runtime.project_rooms import bind_session, sync_bundle as mk_bundle

            bind_session(
                bound_project_id,
                session_id=sid,
                agent=agent,
                character_id=character_id,
                title=title,
                harness="console",
            )
            sync_bundle = mk_bundle(bound_project_id)
        except Exception:
            pass

    row = {
        "id": sid,
        "title": title,
        "agent": agent,
        "character_id": character_id,
        "project": project,
        "project_id": bound_project_id,
        "folder": folder,
        "profile": profile,
        "status": "active",
        "created": utcnow(),
        "updated": utcnow(),
        "message_count": 0,
    }
    _sess_path(sid).write_text(json.dumps(row, indent=2, ensure_ascii=False), encoding="utf-8")
    _msg_path(sid).write_text("", encoding="utf-8")
    # inject system message with shared context for collab
    if sync_bundle:
        try:
            import json as _json

            add_message(
                sid,
                role="system",
                content=(
                    "SHARED PROJECT ROOM bound.\n"
                    f"folder={sync_bundle.get('folder')}\n"
                    f"project_id={sync_bundle.get('project_id')}\n"
                    "Read peers' knowledge/errors/roles before acting. "
                    "Post errors and lessons back to the room.\n\n"
                    + _json.dumps(
                        {
                            "roles": sync_bundle.get("roles"),
                            "open_errors": sync_bundle.get("open_errors"),
                            "tasks": sync_bundle.get("tasks"),
                            "paths": sync_bundle.get("paths"),
                            "knowledge_excerpt": (sync_bundle.get("knowledge_excerpt") or "")[:4000],
                        },
                        ensure_ascii=False,
                        indent=2,
                    )
                ),
                agent="system",
                character_id="lead-orchestrator",
                meta={"type": "project_sync_bundle"},
            )
        except Exception:
            pass
    return row


def update_session(sid: str, **fields: Any) -> dict[str, Any]:
    row = get_session(sid)
    if not row:
        raise KeyError(sid)
    row.update({k: v for k, v in fields.items() if v is not None})
    row["updated"] = utcnow()
    _sess_path(sid).write_text(json.dumps(row, indent=2, ensure_ascii=False), encoding="utf-8")
    return row


def list_messages(sid: str, limit: int = 200) -> list[dict[str, Any]]:
    p = _msg_path(sid)
    if not p.exists():
        return []
    rows = []
    for line in p.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except Exception:
            continue
    return rows[-limit:]


def add_message(
    sid: str,
    *,
    role: str,
    content: str,
    agent: str | None = None,
    character_id: str | None = None,
    meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    sess = get_session(sid)
    if not sess:
        raise KeyError(f"session not found: {sid}")
    msg = {
        "id": f"msg-{uuid.uuid4().hex[:12]}",
        "session_id": sid,
        "ts": utcnow(),
        "role": role,  # user | assistant | system | tool
        "content": content,
        "agent": agent or sess.get("agent"),
        "character_id": character_id or sess.get("character_id"),
        "meta": meta or {},
    }
    with _msg_path(sid).open("a", encoding="utf-8") as f:
        f.write(json.dumps(msg, ensure_ascii=False) + "\n")
    # bump session
    count = int(sess.get("message_count") or 0) + 1
    title = sess.get("title") or "New chat"
    if title in ("New chat", "New session") and role == "user" and content.strip():
        title = content.strip().replace("\n", " ")[:48]
    update_session(sid, message_count=count, title=title, status="active")
    return msg


def delete_session(sid: str) -> bool:
    sp, mp = _sess_path(sid), _msg_path(sid)
    ok = False
    if sp.exists():
        sp.unlink()
        ok = True
    if mp.exists():
        mp.unlink()
        ok = True
    return ok
