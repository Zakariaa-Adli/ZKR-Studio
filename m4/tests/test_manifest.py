"""Capability manifest validity and CLI/API/MCP contract consistency."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from zkr.api import create_app  # noqa: E402
from zkr.capabilities import CAPABILITY_MANIFEST, CAPABILITIES, validate_manifest  # noqa: E402
from zkr import services  # noqa: E402


def test_manifest_valid_and_handlers_complete():
    m = validate_manifest()
    assert m["manifest_version"] == "1.0.0"
    assert m["protocol_version"] == "2025-06-18"
    assert m["read_only_by_default"] is True and m["destructive_tools_exposed"] is False
    assert set(services.HANDLERS) == set(CAPABILITIES)
    for cid, cap in CAPABILITIES.items():
        assert cap["id"] == cid
        assert cap["input_schema"]["type"] == "object"
        assert cap["output_schema"]["type"] == "object"


def test_cli_and_api_manifest_consistency(tmp_path):
    app = create_app("tok", tmp_path)
    with TestClient(app) as c:
        api_manifest = c.get("/api/manifest", headers={"Authorization": "Bearer tok"}).json()
        assert api_manifest == CAPABILITY_MANIFEST
    r = subprocess.run([sys.executable, "-m", "zkr", "--json", "capabilities"],
                       cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True)
    assert json.loads(r.stdout) == CAPABILITY_MANIFEST
    r = subprocess.run([sys.executable, "-m", "zkr", "--json", "call", "health"],
                       cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True)
    assert json.loads(r.stdout)["ok"] is True


def test_permission_and_schema_enforcement(tmp_path):
    import pytest
    with pytest.raises(services.CapabilityError) as e:
        services.invoke("project_create", {"name": "X"}, workspace=tmp_path, permission="read")
    assert e.value.code == "E_PERMISSION"
    with pytest.raises(services.CapabilityError) as e:
        services.invoke("project_create", {"name": 123}, workspace=tmp_path)
    assert e.value.code == "E_SCHEMA"
    with pytest.raises(services.CapabilityError) as e:
        services.invoke("project_get", {"project_id": "../../etc"}, workspace=tmp_path)
    assert e.value.code == "E_SCHEMA" or e.value.code == "E_PATH"
