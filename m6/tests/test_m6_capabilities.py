"""M6 CLI/API/MCP capability parity and permission enforcement."""
from __future__ import annotations

import asyncio, json, os, subprocess, sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from mcp import ClientSession  # noqa: E402
from mcp.client.stdio import StdioServerParameters, stdio_client  # noqa: E402
from zkr.api import create_app  # noqa: E402
from zkr.capabilities import CAPABILITIES, CAPABILITY_MANIFEST, validate_manifest  # noqa: E402
from zkr import services  # noqa: E402


def test_manifest_cli_api_parity():
    validate_manifest()
    assert len(CAPABILITIES) == 57
    assert set(services.HANDLERS) == set(CAPABILITIES)
    with TestClient(create_app("tok", Path(__file__).resolve().parent)) as c:
        assert c.get("/api/manifest", headers={"Authorization": "Bearer tok"}).json() == CAPABILITY_MANIFEST
    r = subprocess.run([sys.executable, "-m", "zkr", "--json", "capabilities"],
                       cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True)
    assert json.loads(r.stdout) == CAPABILITY_MANIFEST


def test_m6_security_permissions():
    with pytest.raises(services.CapabilityError) as e:
        services.invoke("voice_profile_create", {"name": "X", "consent_confirmed": False,
                                                 "consent_statement": "Own voice confirmed here",
                                                 "purpose": "Narration"}, permission="read")
    assert e.value.code == "E_PERMISSION"


def test_mcp_read_only_hides_voice_profile_mutations(tmp_path):
    async def run():
        env = dict(os.environ, ZKR_MCP_PERMISSIONS="read", ZKR_STUDIO_HOME=str(tmp_path),
                   PYTHONIOENCODING="utf-8")
        p = StdioServerParameters(command=sys.executable, args=["-m", "zkr.mcp"], cwd=ROOT, env=env)
        async with stdio_client(p) as (r, w):
            async with ClientSession(r, w) as s:
                await s.initialize()
                tools = {t.name for t in (await s.list_tools()).tools}
                assert tools == {k for k, c in CAPABILITIES.items() if c["permission"] == "read"}
                assert "voice_profiles_list" in tools and "voice_profile_delete" not in tools
                out = json.loads((await s.call_tool("denoise_presets", {})).content[0].text)
                assert out["ok"] and set(out["result"]["presets"]) == {"light", "balanced", "strong"}
                ttsv = json.loads((await s.call_tool("tts_voices", {})).content[0].text)
                assert ttsv["ok"] and "Darija" in ttsv["result"]["darija_note"]
    asyncio.run(run())
