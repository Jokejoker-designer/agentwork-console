from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Allow running as python -m agentwork_runtime from E:\agents\runtime
_RUNTIME_ROOT = Path(__file__).resolve().parents[1]
if str(_RUNTIME_ROOT) not in sys.path:
    sys.path.insert(0, str(_RUNTIME_ROOT))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="agentwork_runtime", description="AGENTWORK MAF + x16 crew runtime")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_list = sub.add_parser("list-crew", help="List x16 characters")
    p_list.add_argument("--profile", default=None)

    p_card = sub.add_parser("session-card", help="Emit session card JSON")
    p_card.add_argument("--agent", required=True, choices=["grok", "claude", "codex", "human"])
    p_card.add_argument("--profile", default="claude_supergrok_heavy")
    p_card.add_argument("--out", default="")

    p_pre = sub.add_parser("preflight", help="Compliance preflight")
    p_pre.add_argument("--agent", required=True)
    p_pre.add_argument("--profile", default="claude_supergrok_heavy")

    p_val = sub.add_parser("validate-step", help="Validate step contract JSON")
    p_val.add_argument("path")

    p_plan = sub.add_parser("plan", help="Build MAF workflow plan for a goal")
    p_plan.add_argument("--goal", required=True)
    p_plan.add_argument("--agent", default="grok")
    p_plan.add_argument("--profile", default="claude_supergrok_heavy")

    p_pack = sub.add_parser("prompt-pack", help="Write character prompt pack for host injection")
    p_pack.add_argument("--profile", default="claude_supergrok_heavy")
    p_pack.add_argument("--out", default=r"E:\agents\workflows\prompt-pack-latest.md")

    p_maf = sub.add_parser("check-maf", help="Check agent-framework import")

    args = parser.parse_args(argv)

    if args.cmd == "list-crew":
        from agentwork_runtime.characters import list_characters, profile_members

        chars = list_characters()
        if args.profile:
            ids = set(profile_members(args.profile))
            chars = [c for c in chars if c["id"] in ids]
        for c in sorted(chars, key=lambda x: x.get("slot", 0)):
            print(f"{c.get('slot'):2}  {c.get('id'):40}  {c.get('authority'):28}  {c.get('team')}")
        return 0

    if args.cmd == "session-card":
        from agentwork_runtime.characters import session_card, write_session_card
        from agentwork_runtime.paths import TRACES
        from datetime import datetime

        if args.out:
            path = write_session_card(args.agent, args.profile, Path(args.out))
        else:
            TRACES.mkdir(parents=True, exist_ok=True)
            path = write_session_card(
                args.agent,
                args.profile,
                TRACES / f"session-card-{args.agent}-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json",
            )
        print(path.read_text(encoding="utf-8"))
        print(f"\n# wrote {path}", file=sys.stderr)
        return 0

    if args.cmd == "preflight":
        from agentwork_runtime.compliance import preflight

        r = preflight(args.agent, args.profile)
        print(json.dumps(r, indent=2))
        return 0 if r["ok"] else 2

    if args.cmd == "validate-step":
        from agentwork_runtime.step_contract import validate_step_file

        r = validate_step_file(Path(args.path))
        print(json.dumps(r, indent=2))
        return 0 if r["ok"] else 2

    if args.cmd == "plan":
        from agentwork_runtime.orchestrator import build_workflow_plan

        plan = build_workflow_plan(args.goal, args.agent, args.profile)
        print(json.dumps(plan, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "prompt-pack":
        from agentwork_runtime.characters import profile_members
        from agentwork_runtime.orchestrator import character_prompt_pack

        text = character_prompt_pack(profile_members(args.profile))
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(str(out))
        print(f"chars={len(profile_members(args.profile))} bytes={len(text)}", file=sys.stderr)
        return 0

    if args.cmd == "check-maf":
        try:
            import agent_framework

            ver = getattr(agent_framework, "__version__", "unknown")
            print(json.dumps({"ok": True, "package": "agent_framework", "version": ver}))
            return 0
        except Exception as e:
            print(json.dumps({"ok": False, "error": str(e)}))
            return 1

    return 1
