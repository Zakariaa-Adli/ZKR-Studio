"""Generate minimal, credential-free MCP configurations for four agent hosts (ADR-008).

Config shapes verified against official docs archived in m4/results/research/.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

AGENTS = ("opencode", "claude", "codex", "gemini")


def _json_dump(obj: dict) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False) + "\n"


def generate(agent: str, python_exe: str | None = None, permissions: str = "read",
             workspace: str | None = None) -> str:
    if agent not in AGENTS:
        raise ValueError(f"Unknown agent: {agent} (choose from {', '.join(AGENTS)})")
    if permissions not in ("read", "write"):
        raise ValueError("permissions must be read or write")
    py = python_exe or str(Path(sys.executable).resolve())
    env = {"ZKR_MCP_PERMISSIONS": permissions}
    if workspace:
        env["ZKR_STUDIO_HOME"] = str(Path(workspace).resolve())

    if agent == "opencode":
        return _json_dump({
            "$schema": "https://opencode.ai/config.json",
            "mcp": {"servers": {"zkr": {
                "type": "local", "command": [py, "-m", "zkr.mcp"], "environment": env,
            }}},
        })
    if agent == "claude":
        return _json_dump({
            "mcpServers": {"zkr": {
                "type": "stdio", "command": py, "args": ["-m", "zkr.mcp"], "env": env,
            }},
        })
    if agent == "codex":
        lines = ["[mcp_servers.zkr]",
                 f'command = "{py.replace(chr(92), "/")}"',
                 'args = ["-m", "zkr.mcp"]',
                 "", "[mcp_servers.zkr.env]"]
        for k, v in env.items():
            lines.append(f'{k} = "{v.replace(chr(92), "/")}"')
        return "\n".join(lines) + "\n"
    # gemini
    return _json_dump({
        "mcpServers": {"zkr": {
            "command": py, "args": ["-m", "zkr.mcp"], "env": env, "trust": False,
        }},
    })


DEFAULT_PATHS = {
    "opencode": "opencode.jsonc",
    "claude": ".mcp.json",
    "codex": "~/.codex/config.toml",
    "gemini": ".gemini/settings.json",
}
