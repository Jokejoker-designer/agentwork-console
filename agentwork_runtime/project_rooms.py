"""
Shared project rooms — multiple agent sessions on the same folder share:
knowledge, work log, errors, journal, roles, handoffs.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HUB = Path(os.environ.get("AGENTWORK_HUB", "E:/"))
PROJECTS = HUB / "agents" / "projects"
REGISTRY = PROJECTS / "registry.json"
MEMORY_HANDOFFS = HUB / "memory" / "handoffs"
MEMORY_JOURNAL = HUB / "memory" / "journal"

PROJECTS.mkdir(parents=True, exist_ok=True)


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def slug_for_path(folder: str) -> str:
    """Stable short slug from absolute folder path."""
    norm = str(Path(folder)).replace("/", "\\").rstrip("\\").lower()
    # readable prefix from last folder name
    name = Path(norm).name
    name = re.sub(r"[^a-z0-9._-]+", "-", name).strip("-")[:40] or "project"
    h = hashlib.sha1(norm.encode("utf-8")).hexdigest()[:8]
    return f"{name}-{h}"


def _load_registry() -> dict[str, Any]:
    if REGISTRY.exists():
        try:
            return json.loads(REGISTRY.read_text(encoding="utf-8-sig"))
        except Exception:
            pass
    return {"projects": {}, "path_index": {}}


def _save_registry(reg: dict[str, Any]) -> None:
    REGISTRY.write_text(json.dumps(reg, indent=2, ensure_ascii=False), encoding="utf-8")


def _room_dir(project_id: str) -> Path:
    return PROJECTS / project_id


def _ensure_room_layout(root: Path) -> None:
    for sub in (
        "shared",
        "shared/handoffs",
        "shared/artifacts",
        "roles",
        "sessions",
    ):
        (root / sub).mkdir(parents=True, exist_ok=True)
    # seed files
    knowledge = root / "shared" / "KNOWLEDGE.md"
    if not knowledge.exists():
        knowledge.write_text(
            "# Shared project knowledge\n\n"
            "All sessions bound to this folder read/write here.\n\n"
            "## Facts\n\n## Decisions\n\n## Open questions\n",
            encoding="utf-8",
        )
    worklog = root / "shared" / "WORKLOG.md"
    if not worklog.exists():
        worklog.write_text("# Work log (all roles)\n\n", encoding="utf-8")
    errors = root / "shared" / "errors.jsonl"
    if not errors.exists():
        errors.write_text("", encoding="utf-8")
    journal = root / "shared" / "journal.jsonl"
    if not journal.exists():
        journal.write_text("", encoding="utf-8")
    tasks = root / "shared" / "tasks.json"
    if not tasks.exists():
        tasks.write_text(
            json.dumps({"tasks": [], "updated": utcnow()}, indent=2),
            encoding="utf-8",
        )
    roles = root / "roles" / "assignments.json"
    if not roles.exists():
        roles.write_text(
            json.dumps(
                {
                    "updated": utcnow(),
                    "assignments": [],
                    "note": "Map session_id / agent -> TrustLayer x16 character role",
                },
                indent=2,
            ),
            encoding="utf-8",
        )


def normalize_folder(folder: str) -> str:
    p = Path(folder)
    try:
        return str(p.resolve())
    except Exception:
        return str(p).replace("/", "\\").rstrip("\\")


def get_or_create_project(
    folder: str,
    *,
    title: str | None = None,
    description: str = "",
) -> dict[str, Any]:
    folder_n = normalize_folder(folder)
    reg = _load_registry()
    path_index: dict[str, str] = reg.setdefault("path_index", {})
    projects: dict[str, Any] = reg.setdefault("projects", {})

    key = folder_n.lower()
    if key in path_index:
        pid = path_index[key]
        meta = projects.get(pid) or {}
        root = _room_dir(pid)
        _ensure_room_layout(root)
        meta["last_seen"] = utcnow()
        projects[pid] = meta
        _save_registry(reg)
        return load_project(pid)  # type: ignore[return-value]

    pid = slug_for_path(folder_n)
    # collision rare
    if pid in projects:
        pid = f"{pid}-{uuid.uuid4().hex[:4]}"

    root = _room_dir(pid)
    _ensure_room_layout(root)
    meta = {
        "id": pid,
        "folder": folder_n,
        "title": title or Path(folder_n).name,
        "description": description,
        "created": utcnow(),
        "updated": utcnow(),
        "last_seen": utcnow(),
        "status": "active",
    }
    (root / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    (root / "README.md").write_text(
        f"# {meta['title']}\n\n"
        f"- **Folder:** `{folder_n}`\n"
        f"- **Project id:** `{pid}`\n"
        f"- **Shared knowledge:** `shared/KNOWLEDGE.md`\n"
        f"- **Work log:** `shared/WORKLOG.md`\n"
        f"- **Errors:** `shared/errors.jsonl`\n"
        f"- **Journal:** `shared/journal.jsonl`\n"
        f"- **Tasks:** `shared/tasks.json`\n"
        f"- **Roles:** `roles/assignments.json`\n\n"
        "All chat sessions bound to this project sync knowledge here.\n",
        encoding="utf-8",
    )
    projects[pid] = meta
    path_index[key] = pid
    _save_registry(reg)
    return load_project(pid)  # type: ignore[return-value]


def list_projects() -> list[dict[str, Any]]:
    reg = _load_registry()
    out = []
    for pid, meta in (reg.get("projects") or {}).items():
        p = load_project(pid)
        if p:
            out.append(p["meta"])
    out.sort(key=lambda x: x.get("updated") or x.get("last_seen") or "", reverse=True)
    return out


def load_project(project_id: str) -> dict[str, Any] | None:
    root = _room_dir(project_id)
    meta_path = root / "meta.json"
    if not meta_path.exists():
        # try registry
        reg = _load_registry()
        meta = (reg.get("projects") or {}).get(project_id)
        if not meta:
            return None
        _ensure_room_layout(root)
        meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    meta = json.loads(meta_path.read_text(encoding="utf-8-sig"))
    _ensure_room_layout(root)

    # sessions bound
    sessions = []
    sess_dir = root / "sessions"
    for f in sorted(sess_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            sessions.append(json.loads(f.read_text(encoding="utf-8-sig")))
        except Exception:
            continue

    roles = _read_json(root / "roles" / "assignments.json") or {"assignments": []}
    tasks = _read_json(root / "shared" / "tasks.json") or {"tasks": []}
    knowledge = (root / "shared" / "KNOWLEDGE.md").read_text(encoding="utf-8-sig", errors="replace")
    worklog = (root / "shared" / "WORKLOG.md").read_text(encoding="utf-8-sig", errors="replace")
    errors = _read_jsonl(root / "shared" / "errors.jsonl", limit=100)
    journal = _read_jsonl(root / "shared" / "journal.jsonl", limit=100)

    return {
        "meta": meta,
        "path": str(root),
        "shared_path": str(root / "shared"),
        "sessions": sessions,
        "roles": roles,
        "tasks": tasks,
        "knowledge_md": knowledge,
        "worklog_md": worklog,
        "errors": errors,
        "journal": journal,
        "counts": {
            "sessions": len(sessions),
            "errors": len(errors),
            "journal": len(journal),
            "tasks": len(tasks.get("tasks") or []),
            "roles": len(roles.get("assignments") or []),
        },
    }


def _read_json(path: Path) -> Any | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return None


def _read_jsonl(path: Path, limit: int = 100) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except Exception:
            continue
    return list(reversed(rows[-limit:]))


def bind_session(
    project_id: str,
    *,
    session_id: str,
    agent: str,
    character_id: str | None = None,
    title: str = "",
    harness: str = "console",
) -> dict[str, Any]:
    proj = load_project(project_id)
    if not proj:
        raise KeyError(project_id)
    root = _room_dir(project_id)
    row = {
        "session_id": session_id,
        "agent": agent,
        "character_id": character_id,
        "title": title,
        "harness": harness,
        "bound_at": utcnow(),
        "status": "active",
    }
    (root / "sessions" / f"{session_id}.json").write_text(
        json.dumps(row, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    # also assign role if character set
    if character_id:
        assign_role(project_id, session_id=session_id, agent=agent, character_id=character_id)
    _touch_project(project_id)
    return row


def assign_role(
    project_id: str,
    *,
    session_id: str,
    agent: str,
    character_id: str,
    note: str = "",
) -> dict[str, Any]:
    root = _room_dir(project_id)
    path = root / "roles" / "assignments.json"
    data = _read_json(path) or {"assignments": []}
    assignments: list[dict[str, Any]] = data.setdefault("assignments", [])
    # upsert by session_id
    found = False
    for a in assignments:
        if a.get("session_id") == session_id:
            a.update(
                {
                    "agent": agent,
                    "character_id": character_id,
                    "note": note,
                    "updated": utcnow(),
                }
            )
            found = True
            break
    if not found:
        assignments.append(
            {
                "id": f"role-{uuid.uuid4().hex[:8]}",
                "session_id": session_id,
                "agent": agent,
                "character_id": character_id,
                "note": note,
                "created": utcnow(),
                "updated": utcnow(),
            }
        )
    data["updated"] = utcnow()
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    _touch_project(project_id)
    return data


def append_error(
    project_id: str,
    *,
    message: str,
    agent: str = "unknown",
    session_id: str | None = None,
    character_id: str | None = None,
    severity: str = "error",
    stack: str = "",
    context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    root = _room_dir(project_id)
    if not (root / "meta.json").exists():
        raise KeyError(project_id)
    row = {
        "id": f"err-{uuid.uuid4().hex[:10]}",
        "ts": utcnow(),
        "severity": severity,
        "message": message,
        "stack": stack[:8000],
        "agent": agent,
        "session_id": session_id,
        "character_id": character_id,
        "context": context or {},
        "status": "open",
    }
    with (root / "shared" / "errors.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    # worklog line
    _append_worklog(
        project_id,
        f"[ERROR][{severity}] {agent}/{character_id or '-'}: {message}",
    )
    _touch_project(project_id)
    return row


def append_journal(
    project_id: str,
    *,
    question: str,
    answer: str,
    lesson: str,
    agent: str = "unknown",
    session_id: str | None = None,
    character_id: str | None = None,
) -> dict[str, Any]:
    root = _room_dir(project_id)
    if not (root / "meta.json").exists():
        raise KeyError(project_id)
    row = {
        "id": f"jrn-{uuid.uuid4().hex[:10]}",
        "ts": utcnow(),
        "agent": agent,
        "session_id": session_id,
        "character_id": character_id,
        "question": question,
        "answer": answer,
        "lesson": lesson,
    }
    with (root / "shared" / "journal.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    _append_worklog(
        project_id,
        f"[JOURNAL][{agent}] lesson: {lesson}",
    )
    # also mirror into global journal day file for inject pipeline
    try:
        day = datetime.now().strftime("%Y-%m-%d")
        jdir = MEMORY_JOURNAL / day
        jdir.mkdir(parents=True, exist_ok=True)
        mirror = jdir / f"project-{project_id}-{row['id']}.md"
        mirror.write_text(
            f"# Project journal — {project_id}\n\n"
            f"- Agent: {agent}\n- Character: {character_id}\n- Session: {session_id}\n\n"
            f"## Q\n{question}\n\n## A\n{answer}\n\n## Lesson\n{lesson}\n",
            encoding="utf-8",
        )
    except Exception:
        pass
    _touch_project(project_id)
    return row


def append_knowledge(
    project_id: str,
    *,
    section: str,
    text: str,
    agent: str = "unknown",
    session_id: str | None = None,
) -> dict[str, Any]:
    root = _room_dir(project_id)
    path = root / "shared" / "KNOWLEDGE.md"
    block = (
        f"\n### {section} — {utcnow()} ({agent}"
        f"{' / ' + session_id if session_id else ''})\n\n{text.strip()}\n"
    )
    with path.open("a", encoding="utf-8") as f:
        f.write(block)
    _append_worklog(project_id, f"[KNOWLEDGE][{agent}] +{section}")
    _touch_project(project_id)
    return {"ok": True, "section": section}


def _append_worklog(project_id: str, line: str) -> None:
    path = _room_dir(project_id) / "shared" / "WORKLOG.md"
    with path.open("a", encoding="utf-8") as f:
        f.write(f"- {utcnow()} {line}\n")


def add_task(
    project_id: str,
    *,
    title: str,
    assignee_character: str | None = None,
    assignee_session: str | None = None,
    status: str = "todo",
    note: str = "",
) -> dict[str, Any]:
    root = _room_dir(project_id)
    path = root / "shared" / "tasks.json"
    data = _read_json(path) or {"tasks": []}
    task = {
        "id": f"task-{uuid.uuid4().hex[:8]}",
        "title": title,
        "status": status,
        "assignee_character": assignee_character,
        "assignee_session": assignee_session,
        "note": note,
        "created": utcnow(),
        "updated": utcnow(),
    }
    data.setdefault("tasks", []).append(task)
    data["updated"] = utcnow()
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    _append_worklog(project_id, f"[TASK][{status}] {title}")
    _touch_project(project_id)
    return task


def handoff(
    project_id: str,
    *,
    from_session: str,
    to_character: str,
    from_agent: str = "",
    summary: str,
    next_steps: str = "",
    risks: str = "",
) -> dict[str, Any]:
    root = _room_dir(project_id)
    day = datetime.now().strftime("%Y-%m-%d")
    fname = f"{day}-{from_agent or 'agent'}-to-{to_character}.md"
    body = (
        f"# Handoff\n\n"
        f"- Project: {project_id}\n"
        f"- From session: {from_session}\n"
        f"- From agent: {from_agent}\n"
        f"- To character: {to_character}\n"
        f"- Time: {utcnow()}\n\n"
        f"## Summary\n\n{summary}\n\n"
        f"## Next steps\n\n{next_steps}\n\n"
        f"## Risks\n\n{risks}\n"
    )
    path = root / "shared" / "handoffs" / fname
    path.write_text(body, encoding="utf-8")
    # global handoffs mirror
    try:
        gdir = MEMORY_HANDOFFS / project_id
        gdir.mkdir(parents=True, exist_ok=True)
        (gdir / fname).write_text(body, encoding="utf-8")
    except Exception:
        pass
    _append_worklog(project_id, f"[HANDOFF] {from_agent} -> {to_character}")
    _touch_project(project_id)
    return {"path": str(path), "filename": fname}


def sync_bundle(project_id: str) -> dict[str, Any]:
    """
    Compact shared context package for any session joining the room.
    Agents should load this at session start.
    """
    proj = load_project(project_id)
    if not proj:
        raise KeyError(project_id)
    meta = proj["meta"]
    # last errors/journal
    errors = proj["errors"][:15]
    journal = proj["journal"][:15]
    roles = proj["roles"].get("assignments") or []
    sessions = proj["sessions"][:20]
    tasks = (proj["tasks"].get("tasks") or [])[:30]
    knowledge = proj["knowledge_md"]
    if len(knowledge) > 12000:
        knowledge = knowledge[-12000:]
    worklog = proj["worklog_md"]
    if len(worklog) > 8000:
        worklog = worklog[-8000:]

    bundle = {
        "project_id": project_id,
        "folder": meta.get("folder"),
        "title": meta.get("title"),
        "generated": utcnow(),
        "instruction": (
            "You are one of several sessions collaborating on this folder. "
            "Read shared knowledge, open errors, and active roles before acting. "
            "Post errors/journal/knowledge back to the project room so peers stay synced. "
            "Respect TrustLayer authority for your character role."
        ),
        "active_sessions": sessions,
        "roles": roles,
        "open_errors": [e for e in errors if e.get("status") != "resolved"][:15],
        "recent_journal": journal,
        "tasks": tasks,
        "knowledge_excerpt": knowledge,
        "worklog_excerpt": worklog,
        "paths": {
            "room": proj["path"],
            "shared": proj["shared_path"],
            "knowledge": str(_room_dir(project_id) / "shared" / "KNOWLEDGE.md"),
            "errors": str(_room_dir(project_id) / "shared" / "errors.jsonl"),
            "folder": meta.get("folder"),
        },
    }
    out = _room_dir(project_id) / "shared" / "SYNC_BUNDLE.json"
    out.write_text(json.dumps(bundle, indent=2, ensure_ascii=False), encoding="utf-8")
    return bundle


def _touch_project(project_id: str) -> None:
    reg = _load_registry()
    if project_id in (reg.get("projects") or {}):
        reg["projects"][project_id]["updated"] = utcnow()
        reg["projects"][project_id]["last_seen"] = utcnow()
        _save_registry(reg)
    meta_path = _room_dir(project_id) / "meta.json"
    if meta_path.exists():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8-sig"))
            meta["updated"] = utcnow()
            meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
