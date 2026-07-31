from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .paths import CHARACTERS, REGISTRY


def _load_yaml(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    try:
        import yaml  # type: ignore

        return yaml.safe_load(text) or {}
    except Exception:
        # Minimal fallback: not full YAML — prefer PyYAML via agent-framework deps
        raise RuntimeError(
            "PyYAML required to load registry.yaml. "
            "Install: pip install pyyaml  (or agent-framework which pulls deps)"
        ) from None


def load_registry() -> dict[str, Any]:
    if not REGISTRY.exists():
        raise FileNotFoundError(f"Missing registry: {REGISTRY}")
    return _load_yaml(REGISTRY)


def list_characters() -> list[dict[str, Any]]:
    reg = load_registry()
    return list(reg.get("characters") or [])


def get_character(char_id: str) -> dict[str, Any]:
    for c in list_characters():
        if c.get("id") == char_id:
            return c
    raise KeyError(f"Unknown character: {char_id}")


def load_character_body(char_id: str) -> str:
    c = get_character(char_id)
    path = CHARACTERS / c["file"]
    if not path.exists():
        raise FileNotFoundError(path)
    return path.read_text(encoding="utf-8")


def profile_members(profile: str) -> list[str]:
    reg = load_registry()
    profiles = reg.get("spawn_profiles") or {}
    if profile not in profiles:
        raise KeyError(f"Unknown profile: {profile}. Known: {list(profiles)}")
    p = profiles[profile]
    ids: list[str] = []
    for key in ("always_include", "red", "blue", "purple", "governance"):
        ids.extend(p.get(key) or [])
    # unique preserve order
    seen = set()
    out = []
    for i in ids:
        if i not in seen:
            seen.add(i)
            out.append(i)
    return out


def session_card(agent: str, profile: str = "claude_supergrok_heavy") -> dict[str, Any]:
    reg = load_registry()
    members = profile_members(profile)
    chars = [get_character(i) for i in members]
    return {
        "standard": "microsoft-agent-framework + trustlayer-x16",
        "compliance": str(REGISTRY.parent.parent.parent / "standards" / "maf" / "COMPLIANCE.md"),
        "harness_agent": agent,
        "profile": profile,
        "crew_id": reg.get("crew_id"),
        "crew_size": reg.get("crew_size"),
        "hard_stops": reg.get("hard_stops"),
        "maf_patterns": reg.get("maf_patterns"),
        "members": [
            {
                "slot": c.get("slot"),
                "id": c.get("id"),
                "name": c.get("name"),
                "team": c.get("team"),
                "authority": c.get("authority"),
                "file": str(CHARACTERS / c["file"]),
            }
            for c in chars
        ],
    }


def write_session_card(agent: str, profile: str, dest: Path) -> Path:
    card = session_card(agent, profile)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(card, indent=2, ensure_ascii=False), encoding="utf-8")
    return dest
