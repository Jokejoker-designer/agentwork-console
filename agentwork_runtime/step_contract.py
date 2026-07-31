from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .paths import STEP_SCHEMA

REQUIRED = [
    "agent_step_id",
    "agent_type",
    "authority_token",
    "result",
    "smoke_test",
    "self_audit",
    "next_route",
]

ALLOWED_TOKENS = {
    "READ_ONLY_AUDIT",
    "PATCH_DRAFT",
    "VERIFY_ONLY",
    "PR_PROXY",
    "REPORT_ONLY",
    "HUMAN_APPROVAL_REQUIRED",
}


def validate_step(data: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    for k in REQUIRED:
        if k not in data:
            errors.append(f"missing required field: {k}")
    token = data.get("authority_token")
    if token is not None and token not in ALLOWED_TOKENS:
        errors.append(f"invalid authority_token: {token}")
    for obj_field in ("result", "smoke_test", "self_audit"):
        if obj_field in data and not isinstance(data[obj_field], dict):
            errors.append(f"{obj_field} must be object")
    return errors


def validate_step_file(path: Path) -> dict[str, Any]:
    raw = json.loads(path.read_text(encoding="utf-8-sig"))
    errors = validate_step(raw)
    return {
        "path": str(path),
        "ok": len(errors) == 0,
        "errors": errors,
        "schema": str(STEP_SCHEMA) if STEP_SCHEMA.exists() else None,
        "agent_type": raw.get("agent_type"),
        "authority_token": raw.get("authority_token"),
    }


def template_step(agent_type: str, authority: str) -> dict[str, Any]:
    return {
        "agent_step_id": "STEP-0001",
        "agent_type": agent_type,
        "skill_id": "",
        "skill_version": "1.0.0",
        "authority_token": authority,
        "input_context_hash": "",
        "output_schema_version": "1.0.0",
        "result": {"summary": ""},
        "smoke_test": {"ran": False, "notes": ""},
        "self_audit": {"authority_ok": True, "evidence_invented": False},
        "evidence_refs": [],
        "next_route": "lead-orchestrator",
    }
