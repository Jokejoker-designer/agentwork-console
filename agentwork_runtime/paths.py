from pathlib import Path

HUB = Path("E:/")
CHARACTERS = HUB / "agents" / "characters"
REGISTRY = CHARACTERS / "registry.yaml"
COMPLIANCE = HUB / "standards" / "maf" / "COMPLIANCE.md"
SCHEMAS = HUB / "standards" / "maf" / "schemas"
STEP_SCHEMA = SCHEMAS / "agent_step_contract.schema.json"
TRACES = HUB / "agents" / "traces"
WORKFLOWS = HUB / "agents" / "workflows"
MEMORY = HUB / "memory"
JOURNAL = MEMORY / "journal"
HANDOFFS = MEMORY / "handoffs"
PLAN = MEMORY / "plan" / "MASTER_PLAN.md"
