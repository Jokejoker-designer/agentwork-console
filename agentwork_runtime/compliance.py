from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .characters import load_registry, session_card
from .paths import COMPLIANCE, PLAN, TRACES, JOURNAL


AUTHORITY_WRITE_CODE = {"PATCH_DRAFT", "PR_PROXY"}
AUTHORITY_READ_ONLY = {
    "READ_ONLY_AUDIT",
    "VERIFY_ONLY",
    "REPORT_ONLY",
    "HUMAN_APPROVAL_REQUIRED",
}


def check_authority_action(authority: str, action: str) -> tuple[bool, str]:
    """Return (ok, reason). action: read|patch|verify|report|merge|destructive"""
    a = (authority or "").upper()
    action = action.lower()
    if action == "merge":
        return False, "no_auto_merge hard stop"
    if action == "destructive":
        return False, "no_production_destructive_test hard stop"
    if action == "patch":
        if a in AUTHORITY_WRITE_CODE:
            return True, "patch allowed under token"
        return False, f"authority {a} cannot patch code"
    if action in ("read", "verify", "report"):
        return True, "ok"
    return False, f"unknown action {action}"


def preflight(agent: str, profile: str = "claude_supergrok_heavy") -> dict[str, Any]:
    reg = load_registry()
    missing = []
    for p in (COMPLIANCE,):
        if not p.exists():
            missing.append(str(p))
    card = session_card(agent, profile)
    result = {
        "ok": len(missing) == 0,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "agent": agent,
        "profile": profile,
        "missing_paths": missing,
        "hard_stops": reg.get("hard_stops"),
        "crew_members": len(card["members"]),
        "plan_present": PLAN.exists(),
        "compliance_path": str(COMPLIANCE),
        "message": (
            "COMPLIANT — load character cards before acting"
            if not missing
            else "NON-COMPLIANT — fix missing standard files"
        ),
    }
    TRACES.mkdir(parents=True, exist_ok=True)
    out = TRACES / f"preflight-{agent}-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    result["trace"] = str(out)
    return result


def enforce_or_raise(agent: str, profile: str = "claude_supergrok_heavy") -> dict[str, Any]:
    r = preflight(agent, profile)
    if not r["ok"]:
        raise RuntimeError(r["message"] + ": " + ", ".join(r["missing_paths"]))
    return r
