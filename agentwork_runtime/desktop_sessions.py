"""Discover desktop agent CLI sessions (Grok Build TUI) and sync into Console chat."""
from __future__ import annotations

import json
import os
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HUB = Path(os.environ.get("AGENTWORK_HUB", "E:/"))


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def grok_home() -> Path:
    return Path(os.environ.get("GROK_HOME") or (Path.home() / ".grok"))


def _decode_cwd_key(name: str) -> str:
    """URL-encoded path folder name -> real path (e.g. D%3A%5CHVAC%20studio)."""
    try:
        return urllib.parse.unquote(name)
    except Exception:
        return name


def _read_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8-sig", errors="replace"))
    except Exception:
        return None


def list_active_grok() -> list[dict[str, Any]]:
    """From ~/.grok/active_sessions.json (currently open TUI sessions)."""
    p = grok_home() / "active_sessions.json"
    data = _read_json(p)
    if not data:
        return []
    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict):
        rows = data.get("sessions") or data.get("active") or []
    else:
        rows = []
    out = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        out.append(
            {
                "source": "grok_active",
                "agent": "grok",
                "desktop_session_id": r.get("session_id") or r.get("id"),
                "pid": r.get("pid"),
                "folder": r.get("cwd") or r.get("folder"),
                "opened_at": r.get("opened_at") or r.get("created_at"),
                "status": "running",
                "title": f"Grok CLI active · {Path(r.get('cwd') or '?').name}",
            }
        )
    return out


def list_disk_grok_sessions(limit: int = 40) -> list[dict[str, Any]]:
    """Scan ~/.grok/sessions/<encoded-cwd>/<session-id>/summary.json."""
    root = grok_home() / "sessions"
    if not root.is_dir():
        return []
    found: list[dict[str, Any]] = []
    for cwd_dir in root.iterdir():
        if not cwd_dir.is_dir():
            continue
        # skip non-path keys like pure uuid at top (some layouts nest only under cwd)
        folder = _decode_cwd_key(cwd_dir.name)
        # sessions are subdirs with summary.json
        for sess_dir in cwd_dir.iterdir():
            if not sess_dir.is_dir():
                continue
            summary = _read_json(sess_dir / "summary.json") or {}
            info = summary.get("info") if isinstance(summary.get("info"), dict) else {}
            sid = summary.get("id") or info.get("id") or sess_dir.name
            cwd = info.get("cwd") or summary.get("cwd") or folder
            title = (
                summary.get("generated_title")
                or summary.get("session_summary")
                or f"Grok · {Path(str(cwd)).name}"
            )
            found.append(
                {
                    "source": "grok_disk",
                    "agent": "grok",
                    "desktop_session_id": sid,
                    "folder": cwd,
                    "title": title,
                    "status": "active",
                    "model": summary.get("current_model_id"),
                    "num_messages": summary.get("num_chat_messages") or summary.get("num_messages"),
                    "created": summary.get("created_at"),
                    "updated": summary.get("updated_at") or summary.get("last_active_at"),
                    "last_active_at": summary.get("last_active_at"),
                    "agent_name": summary.get("agent_name"),
                    "path": str(sess_dir),
                    "summary_excerpt": (summary.get("session_summary") or "")[:240],
                }
            )
    # also: layout where sessions live directly under sessions/<uuid>
    for sess_dir in root.iterdir():
        if not sess_dir.is_dir():
            continue
        if (sess_dir / "summary.json").exists() and not any(sess_dir.iterdir()):
            continue
        if (sess_dir / "summary.json").exists():
            # already handled if parent was encoded cwd — skip if we already have this id
            summary = _read_json(sess_dir / "summary.json") or {}
            info = summary.get("info") if isinstance(summary.get("info"), dict) else {}
            sid = summary.get("id") or info.get("id") or sess_dir.name
            if any(x.get("desktop_session_id") == sid for x in found):
                continue
            # only if looks like uuid session at top level
            if len(sess_dir.name) > 20 and "-" in sess_dir.name:
                cwd = info.get("cwd") or ""
                found.append(
                    {
                        "source": "grok_disk",
                        "agent": "grok",
                        "desktop_session_id": sid,
                        "folder": cwd,
                        "title": summary.get("generated_title")
                        or summary.get("session_summary")
                        or f"Grok · {sid[:8]}",
                        "status": "active",
                        "model": summary.get("current_model_id"),
                        "num_messages": summary.get("num_chat_messages") or summary.get("num_messages"),
                        "created": summary.get("created_at"),
                        "updated": summary.get("updated_at") or summary.get("last_active_at"),
                        "last_active_at": summary.get("last_active_at"),
                        "agent_name": summary.get("agent_name"),
                        "path": str(sess_dir),
                        "summary_excerpt": (summary.get("session_summary") or "")[:240],
                    }
                )

    found.sort(key=lambda x: x.get("updated") or x.get("created") or "", reverse=True)
    return found[:limit]


def list_desktop_sessions(limit: int = 50) -> list[dict[str, Any]]:
    active = list_active_grok()
    disk = list_disk_grok_sessions(limit=limit)
    # merge: active overlays disk
    by_id: dict[str, dict[str, Any]] = {}
    for d in disk:
        sid = d.get("desktop_session_id")
        if sid:
            by_id[sid] = d
    for a in active:
        sid = a.get("desktop_session_id")
        if not sid:
            continue
        if sid in by_id:
            by_id[sid] = {**by_id[sid], **a, "status": "running", "source": "grok_active+disk"}
        else:
            by_id[sid] = a
    rows = list(by_id.values())
    rows.sort(key=lambda x: x.get("updated") or x.get("opened_at") or x.get("created") or "", reverse=True)
    return rows[:limit]


def sync_desktop_to_console(*, limit: int = 30) -> dict[str, Any]:
    """Ensure each desktop Grok session has a Console chat session row."""
    from agentwork_runtime.chat_sessions import create_session, list_sessions, update_session

    desktop = list_desktop_sessions(limit=limit)
    existing = list_sessions(limit=200)
    # map by desktop_session_id or folder+agent
    by_desk: dict[str, dict] = {}
    by_folder_agent: dict[str, dict] = {}
    for s in existing:
        dsid = s.get("desktop_session_id") or (s.get("meta") or {}).get("desktop_session_id")
        if dsid:
            by_desk[dsid] = s
        folder = (s.get("folder") or "").rstrip("\\/").lower()
        agent = (s.get("agent") or "").lower()
        if folder and agent:
            by_folder_agent[f"{agent}|{folder}"] = s

    created = []
    updated = []
    linked = []

    for d in desktop:
        dsid = d.get("desktop_session_id")
        folder = d.get("folder") or ""
        agent = d.get("agent") or "grok"
        if not dsid:
            continue
        title = d.get("title") or f"Grok CLI · {Path(folder).name if folder else dsid[:8]}"
        if dsid in by_desk:
            row = by_desk[dsid]
            try:
                update_session(
                    row["id"],
                    title=title if not row.get("title") or row["title"].startswith("New chat") else row.get("title"),
                    status="running" if d.get("status") == "running" else row.get("status") or "active",
                    folder=folder or row.get("folder"),
                    desktop_session_id=dsid,
                    source="desktop_cli",
                    model=d.get("model"),
                    desktop_path=d.get("path"),
                    last_desktop_sync=utcnow(),
                )
                updated.append(row["id"])
            except Exception:
                linked.append(row["id"])
            continue

        folder_norm = folder.rstrip("\\/").lower()
        key = f"{agent}|{folder_norm}"
        if folder and key in by_folder_agent:
            row = by_folder_agent[key]
            existing_ds = row.get("desktop_session_id")
            # Reuse console chat only when unbound or already this desktop id
            if not existing_ds or existing_ds == dsid:
                try:
                    update_session(
                        row["id"],
                        desktop_session_id=dsid,
                        source="desktop_cli",
                        model=d.get("model"),
                        desktop_path=d.get("path"),
                        last_desktop_sync=utcnow(),
                        status="running" if d.get("status") == "running" else row.get("status"),
                        title=title if existing_ds == dsid or (row.get("title") or "").startswith("New chat") else row.get("title"),
                    )
                    row["desktop_session_id"] = dsid
                    by_desk[dsid] = row
                    linked.append(row["id"])
                    continue
                except Exception:
                    pass
            # else: another CLI session already owns this console chat → create new

        # create new console chat for this CLI session (1 desktop session = 1 dashboard row)
        try:
            sess = create_session(
                title=title,
                agent=agent,
                character_id="lead-orchestrator",
                project="desktop-cli",
                folder=folder or None,
            )
            update_session(
                sess["id"],
                desktop_session_id=dsid,
                source="desktop_cli",
                model=d.get("model"),
                desktop_path=d.get("path"),
                last_desktop_sync=utcnow(),
                status="running" if d.get("status") == "running" else "active",
                summary_excerpt=d.get("summary_excerpt"),
            )
            created.append(sess["id"])
            by_desk[dsid] = {**sess, "desktop_session_id": dsid}
            # do not put into by_folder_agent if folder already has a primary — keep 1:1 by desktop id
        except Exception as e:
            linked.append(f"error:{dsid}:{e}")

    return {
        "ok": True,
        "desktop_count": len(desktop),
        "created": created,
        "updated": updated,
        "linked": linked,
        "desktop": desktop[:20],
    }
