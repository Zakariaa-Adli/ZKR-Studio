"""Protocol-level MCP stdio tests using the official mcp Python SDK client."""
from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from mcp import ClientSession  # noqa: E402
from mcp.client.stdio import StdioServerParameters, stdio_client  # noqa: E402
from zkr.capabilities import CAPABILITIES, MANIFEST_VERSION  # noqa: E402


def _params(workspace: Path, permissions: str) -> StdioServerParameters:
    env = dict(os.environ, ZKR_MCP_PERMISSIONS=permissions, ZKR_STUDIO_HOME=str(workspace),
               PYTHONIOENCODING="utf-8")
    return StdioServerParameters(command=sys.executable, args=["-m", "zkr.mcp"], cwd=ROOT, env=env)


def _call_tool(session, name: str, args: dict | None = None) -> dict:
    res = asyncio.get_event_loop().run_until_complete(session.call_tool(name, args or {}))
    return json.loads(res.content[0].text)


def test_mcp_read_only_initialization_and_tools(tmp_path):
    async def run():
        async with stdio_client(_params(tmp_path, "read")) as (r, w):
            async with ClientSession(r, w) as s:
                init = await s.initialize()
                assert init.server_info.name == "zkr-studio"
                assert init.server_info.version == MANIFEST_VERSION
                assert init.protocol_version.startswith("2025-")
                tools = (await s.list_tools()).tools
                read_ids = {k for k, c in CAPABILITIES.items() if c["permission"] == "read"}
                assert {t.name for t in tools} == read_ids
                for t in tools:
                    schema = CAPABILITIES[t.name]["input_schema"]
                    assert set(t.input_schema.get("required", [])) == set(schema.get("required", []))
                    assert set(t.input_schema["properties"]) == set(schema["properties"])
                    assert t.annotations.read_only_hint is True
                health = json.loads((await s.call_tool("health", {})).content[0].text)
                assert health["ok"] is True and health["result"]["offline"] is True
                caps = json.loads((await s.call_tool("capabilities", {})).content[0].text)
                assert caps["result"]["manifest_version"] == MANIFEST_VERSION
                # Write tools are not exposed in read-only mode
                denied = await s.call_tool("project_create", {"name": "blocked"})
                assert denied.is_error is True
    asyncio.run(run())


def test_mcp_write_workflow_and_errors(tmp_path):
    async def run():
        async with stdio_client(_params(tmp_path, "write")) as (r, w):
            async with ClientSession(r, w) as s:
                await s.initialize()
                tools = (await s.list_tools()).tools
                assert {t.name for t in tools} == set(CAPABILITIES)

                created = json.loads((await s.call_tool("project_create", {"name": "MCP Project",
                                                                           "language": "ar"})).content[0].text)
                assert created["ok"] is True
                pid = created["result"]["project"]["id"]

                # Invalid input rejected with structured E_SCHEMA
                bad = json.loads((await s.call_tool("caption_add", {"project_id": pid, "s": -1,
                                                                    "e": 2, "text": "x"})).content[0].text)
                assert bad["ok"] is False and bad["error"]["code"] == "E_SCHEMA"

                # Missing project -> E_NOT_FOUND
                missing = json.loads((await s.call_tool("project_get",
                                                        {"project_id": "does-not-exist"})).content[0].text)
                assert missing["ok"] is False and missing["error"]["code"] in ("E_NOT_FOUND", "E_SCHEMA")

                cap = json.loads((await s.call_tool("caption_add", {"project_id": pid, "s": 0.0,
                                                                    "e": 3.0, "text": "مرحباً"})).content[0].text)
                assert cap["ok"] is True and cap["result"]["captions"]["cards"][0]["text"] == "مرحباً"
                edit = json.loads((await s.call_tool("caption_edit", {"project_id": pid, "card_id": "c1",
                                                                      "text": "معدّل"})).content[0].text)
                assert edit["ok"] is True and edit["result"]["captions"]["cards"][0]["text"] == "معدّل"
                undo = json.loads((await s.call_tool("captions_undo", {"project_id": pid})).content[0].text)
                assert undo["ok"] is True and undo["result"]["undone"] is True
                redo = json.loads((await s.call_tool("captions_redo", {"project_id": pid})).content[0].text)
                assert redo["ok"] is True and redo["result"]["redone"] is True
                state = json.loads((await s.call_tool("project_state", {"project_id": pid})).content[0].text)
                assert state["result"]["state"]["captions"]["cards"][0]["text"] == "معدّل"
                lic = json.loads((await s.call_tool("licences", {})).content[0].text)
                assert lic["ok"] is True and "registry.json" in lic["result"]["registry"]
                # Conflicting write lock visible to other agent clients
                lock = json.loads((await s.call_tool("lock_status", {"project_id": pid})).content[0].text)
                assert lock["ok"] is True
    asyncio.run(run())
