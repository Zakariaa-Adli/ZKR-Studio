"""M5 capability parity across CLI, FastAPI and MCP stdio + preview/export consistency."""
from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from mcp import ClientSession  # noqa: E402
from mcp.client.stdio import StdioServerParameters, stdio_client  # noqa: E402
from zkr.api import create_app  # noqa: E402
from zkr.capabilities import CAPABILITIES, CAPABILITY_MANIFEST, validate_manifest  # noqa: E402
from zkr.style import scene_html  # noqa: E402
from zkr.m5 import motion, styles  # noqa: E402


def test_cli_api_manifest_parity():
    validate_manifest()
    assert len(CAPABILITIES) >= 46
    app = create_app("tok", Path(__file__).resolve().parent)
    with TestClient(app) as c:
        assert c.get("/api/manifest", headers={"Authorization": "Bearer tok"}).json() == CAPABILITY_MANIFEST
    r = subprocess.run([sys.executable, "-m", "zkr", "--json", "capabilities"],
                       cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True)
    assert json.loads(r.stdout) == CAPABILITY_MANIFEST


def test_m5_api_workflow(tmp_path):
    h = {"Authorization": "Bearer tok"}
    with TestClient(create_app("tok", tmp_path)) as c:
        info = c.get("/api/styles", headers=h).json()
        assert len(info["styles"]) == 5 and "ArefRuqaa-Regular.ttf" in info["fonts"]
        pid = c.post("/api/projects", json={"name": "M5", "language": "ar"}, headers=h).json()["project"]["id"]
        r = c.patch(f"/api/projects/{pid}/style",
                    json={"style": "cinematic-minimal", "safe_zone": "reels"}, headers=h)
        assert r.status_code == 200 and r.json()["project"]["style"] == "cinematic-minimal"
        pr = c.post(f"/api/projects/{pid}/presets",
                    json={"name": "My Film", "base_style": "cinematic-minimal",
                          "overrides": {"font_scale": 0.052, "accent": "#2DD4BF"}}, headers=h)
        assert pr.status_code == 201
        preset_id = pr.json()["preset"]["id"]
        assert c.patch(f"/api/projects/{pid}/style", json={"style": preset_id}, headers=h).status_code == 200
        assert c.patch(f"/api/projects/{pid}/presets/{preset_id}",
                       json={"overrides": {"bg": "#101622"}}, headers=h).status_code == 200
        assert c.post(f"/api/projects/{pid}/presets/{preset_id}/duplicate",
                      json={"name": "Copy"}, headers=h).status_code == 200
        assert c.post(f"/api/projects/{pid}/presets/reset", json={}, headers=h).status_code == 200
        assert c.patch(f"/api/projects/{pid}/motion",
                       json={"preset": "kinetic-accent", "reduced_motion": True}, headers=h).json()["motion"]["reduced_motion"] is True
        assert c.get(f"/api/projects/{pid}/reframe", headers=h).json()["reframe"] == {}
        assert c.get(f"/api/projects/{pid}/motion", headers=h).status_code == 200


def test_mcp_v1_exposes_m5_capabilities(tmp_path):
    async def run():
        env = dict(os.environ, ZKR_MCP_PERMISSIONS="write", ZKR_STUDIO_HOME=str(tmp_path),
                   PYTHONIOENCODING="utf-8")
        p = StdioServerParameters(command=sys.executable, args=["-m", "zkr.mcp"], cwd=ROOT, env=env)
        async with stdio_client(p) as (r, w):
            async with ClientSession(r, w) as s:
                await s.initialize()
                tools = {t.name for t in (await s.list_tools()).tools}
                assert tools == set(CAPABILITIES)
                for cid in ("styles_list", "presets_list", "reframe_get", "motion_get",
                            "style_apply", "preset_create", "reframe_plan", "motion_set"):
                    assert cid in tools
                created = json.loads((await s.call_tool("project_create", {"name": "MCP5"})).content[0].text)
                pid = created["result"]["project"]["id"]
                st = json.loads((await s.call_tool("style_apply",
                                                   {"project_id": pid, "style": "bold-social"})).content[0].text)
                assert st["ok"] is True
                mo = json.loads((await s.call_tool("motion_set",
                                                   {"project_id": pid, "preset": "editorial-rise",
                                                    "reduced_motion": True})).content[0].text)
                assert mo["ok"] and mo["result"]["motion"]["reduced_motion"] is True
    asyncio.run(run())


def test_preview_export_style_motion_consistency():
    cfg = styles.resolve_style("cinematic-minimal")
    m = {"reduced_motion": False, "entrance_ms": 180, "exit_ms": 120, "rise_px": 6,
         "accent_wipe": True, "lower_third": False}
    html = scene_html([{"s": 0.0, "e": 2.0, "text": "مرحباً بكم", "rtl": True}],
                      "cinematic-minimal", "reels", style_config=cfg, motion_config=m)
    assert "Amiri-Regular.ttf" in html and "InstrumentSerif-Regular.ttf" in html
    assert "#2DD4BF" in html and "easeOut" in html and "drawZkrFrame" in html
    no_motion = scene_html([{"s": 0.0, "e": 2.0, "text": "test", "rtl": False}],
                           "documentary", "reels", style_config=styles.resolve_style("documentary"),
                           motion_config={"reduced_motion": True})
    assert '"reduced": true' in no_motion
