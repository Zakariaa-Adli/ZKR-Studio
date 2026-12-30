"""Cross-platform adapter configuration generation tests."""
from __future__ import annotations

import json
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from zkr import adapters  # noqa: E402


def test_generate_all_four_agents():
    py = r"C:\Users\admin\Documents\ZKR-Studio\.venv\Scripts\python.exe"
    for perm in ("read", "write"):
        oc = json.loads(adapters.generate("opencode", py, perm))
        assert oc["$schema"] == "https://opencode.ai/config.json"
        assert oc["mcp"]["servers"]["zkr"]["type"] == "local"
        assert oc["mcp"]["servers"]["zkr"]["command"] == [py, "-m", "zkr.mcp"]
        assert oc["mcp"]["servers"]["zkr"]["environment"]["ZKR_MCP_PERMISSIONS"] == perm

        cc = json.loads(adapters.generate("claude", py, perm))
        assert cc["mcpServers"]["zkr"]["type"] == "stdio"
        assert cc["mcpServers"]["zkr"]["args"] == ["-m", "zkr.mcp"]

        cx = tomllib.loads(adapters.generate("codex", py, perm))
        assert cx["mcp_servers"]["zkr"]["command"] == py.replace("\\", "/")
        assert cx["mcp_servers"]["zkr"]["args"] == ["-m", "zkr.mcp"]
        assert cx["mcp_servers"]["zkr"]["env"]["ZKR_MCP_PERMISSIONS"] == perm

        gm = json.loads(adapters.generate("gemini", py, perm))
        assert gm["mcpServers"]["zkr"]["trust"] is False
        assert gm["mcpServers"]["zkr"]["command"] == py

        for text in (json.dumps(oc), json.dumps(cc), adapters.generate("codex", py, perm), json.dumps(gm)):
            assert "token" not in text.lower() or "permissions" in text.lower()
            assert "sk-" not in text and "ghp_" not in text and "password" not in text.lower()


def test_cli_adapter_generation(tmp_path):
    import subprocess
    for agent, name in (("opencode", "opencode.jsonc"), ("claude", ".mcp.json"),
                        ("codex", "config.toml"), ("gemini", "settings.json")):
        out = tmp_path / name
        r = subprocess.run([sys.executable, "-m", "zkr", "adapters", "generate", agent,
                            "--python", "C:/zkr/.venv/python.exe", "--permissions", "read",
                            "--output", str(out)], cwd=ROOT, capture_output=True,
                           text=True, encoding="utf-8", check=True)
        assert out.is_file() and out.stat().st_size > 50
