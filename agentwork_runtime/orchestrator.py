from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from .characters import get_character, load_character_body, profile_members
from .compliance import enforce_or_raise
from .paths import TRACES, WORKFLOWS
from .step_contract import template_step


def build_workflow_plan(
    goal: str,
    agent: str = "grok",
    profile: str = "claude_supergrok_heavy",
) -> dict[str, Any]:
    """MAF-style workflow plan: sequential recon -> red -> purple -> blue -> gate."""
    enforce_or_raise(agent, profile)
    members = profile_members(profile)

    phases = [
        {
            "phase": "recon",
            "pattern": "sequential",
            "agents": [m for m in members if m in ("cartographer", "code-reader", "inspector")],
        },
        {
            "phase": "red",
            "pattern": "concurrent",
            "agents": [m for m in members if m.startswith("red-team-")],
        },
        {
            "phase": "challenge",
            "pattern": "sequential",
            "agents": [m for m in members if m in ("devil-advocate", "purple-team-finding-triage")],
        },
        {
            "phase": "blue",
            "pattern": "sequential",
            "agents": [m for m in members if m.startswith("blue-team-")],
            "requires_hitl": True,
        },
        {
            "phase": "gate",
            "pattern": "sequential",
            "agents": [m for m in members if m in ("purple-team-release-gate", "risk-officer", "memory-curator")],
        },
    ]

    plan = {
        "standard": "microsoft-agent-framework",
        "goal": goal,
        "host_agent": agent,
        "profile": profile,
        "workflow_pattern": "graph",
        "phases": phases,
        "all_members": members,
        "created": datetime.now().isoformat(timespec="seconds"),
        "hitl_required_before_blue": True,
        "step_templates": {
            m: template_step(m, get_character(m)["authority"]) for m in members if m != "lead-orchestrator"
        },
    }

    WORKFLOWS.mkdir(parents=True, exist_ok=True)
    TRACES.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = WORKFLOWS / f"plan-{stamp}.json"
    path.write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")
    plan["path"] = str(path)
    return plan


def character_prompt_pack(char_ids: list[str] | None = None) -> str:
    """Concatenate character bodies for injection into a host agent system prompt."""
    if char_ids is None:
        char_ids = profile_members("claude_supergrok_heavy")
    parts = [
        "# TRUSTLAYER x16 CREW PROMPT PACK",
        "Standard: Microsoft Agent Framework + AGENTWORK COMPLIANCE",
        "You must respect each character authority token. Red does not patch. Purple does not patch.",
        "",
    ]
    for cid in char_ids:
        try:
            body = load_character_body(cid)
            parts.append(f"\n\n======== CHARACTER: {cid} ========\n")
            parts.append(body)
        except Exception as e:
            parts.append(f"\n\n======== CHARACTER: {cid} ERROR: {e} ========\n")
    return "\n".join(parts)
