"""Unit tests for versioned contracts and project workspace management."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from zkr.contracts import (  # noqa: E402
    ContractError, SCHEMA_VERSION, srt_timestamp, validate_captions,
    validate_cut_plan, validate_project, validate_probe, validate_source, validate_transcript,
)
from zkr.project import (  # noqa: E402
    append_provenance, create_project, list_projects, open_project,
    project_lock, push_undo, undo, workspace_root,
)


def test_workspace_protection(tmp_path):
    with pytest.raises(ValueError):
        workspace_root(Path.home() / "Documents" / "My Videos" / "sub")
    with pytest.raises(ValueError):
        workspace_root(Path.home() / "Documents" / "ZKR-Studio-research")
    assert workspace_root(tmp_path) == tmp_path.resolve()


def test_project_create_open_list_and_source(tmp_path):
    source = tmp_path / "clip.mp4"
    source.write_bytes(b"fake")
    pdir = create_project("My Clip", workspace=tmp_path, source=source, language="ar")
    assert open_project(pdir) == pdir
    doc = json.loads((pdir / "project.json").read_text(encoding="utf-8"))
    assert doc["schemaVersion"] == SCHEMA_VERSION
    assert doc["language"] == "ar"
    assert doc["status"] == "imported"
    src = json.loads((pdir / "source.json").read_text(encoding="utf-8"))
    assert len(src["sha256"]) == 64
    assert list_projects(tmp_path)[0]["id"] == doc["id"]
    lines = (pdir / "provenance.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2 and json.loads(lines[0])["offline"] is True


def test_lock_and_undo(tmp_path):
    pdir = create_project("Lock Test", workspace=tmp_path)
    with project_lock(pdir):
        assert (pdir / ".zkr.lock").exists()
    assert not (pdir / ".zkr.lock").exists()

    payload = {"schemaVersion": SCHEMA_VERSION, "version": 1, "edited": False,
               "style": "zkr-bold-ar", "safe_zone": "reels",
               "cards": [{"id": "c1", "s": 0.0, "e": 2.0, "text": "original"}]}
    push_undo(pdir, "edit/captions.json", payload)
    payload["cards"][0]["text"] = "changed"
    (pdir / "edit" / "captions.json").write_text(json.dumps(payload), encoding="utf-8")
    assert undo(pdir, "edit/captions.json") is True
    restored = json.loads((pdir / "edit" / "captions.json").read_text(encoding="utf-8"))
    assert restored["cards"][0]["text"] == "original"
    assert undo(pdir, "edit/captions.json") is False
    append_provenance(pdir, {"stage": "test", "result": "ok"})


def test_contract_validation_rejects_bad_documents():
    with pytest.raises(ContractError):
        validate_project({"schemaVersion": 99, "id": "x"})
    with pytest.raises(ContractError):
        validate_source({"schemaVersion": 1, "path": "x", "name": "x", "sha256": "short"})
    with pytest.raises(ContractError):
        validate_probe({"schemaVersion": 1, "duration_s": 0, "streams": []})
    with pytest.raises(ContractError):
        validate_cut_plan({"schemaVersion": 1, "duration_s": 10, "threshold_db": -32,
                           "min_silence_s": 0.4, "kept_total_s": 10, "kept": [[5.0, 2.0]]})
    with pytest.raises(ContractError):
        validate_transcript({"schemaVersion": 1, "engine": "x", "model": "y",
                             "language": "zz", "word_timestamps": False, "duration_s": 10, "segments": []})
    with pytest.raises(ContractError):
        validate_captions({"schemaVersion": 1, "version": 0, "edited": False, "style": "s",
                           "safe_zone": "reels", "cards": [{"id": "a", "s": 2, "e": 1, "text": "x"}]})
    assert srt_timestamp(3661.5) == "01:01:01,500"
