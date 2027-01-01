"""Consent-gated voice profile lifecycle tests."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from zkr.m6 import voice_profiles as vp  # noqa: E402


CONSENT = "I confirm this is my own voice and authorize local profile metadata storage."


def test_consent_required_and_impersonation_blocked(tmp_path):
    with pytest.raises(ValueError):
        vp.create_profile("No consent", False, CONSENT, "Narration", workspace=tmp_path)
    with pytest.raises(ValueError):
        vp.create_profile("Short", True, "yes", "Narration", workspace=tmp_path)
    with pytest.raises(ValueError):
        vp.create_profile("Bad", True, CONSENT, "Impersonate a public figure", workspace=tmp_path)


def test_profile_lifecycle_local_only(tmp_path):
    p = vp.create_profile("My Voice", True, CONSENT, "Personal narration", workspace=tmp_path)
    assert p["consent_confirmed"] is True and p["cloning_synthesis_bundled"] is False
    assert vp.profiles_dir(tmp_path).parent == tmp_path.resolve()
    assert len(vp.list_profiles(tmp_path)) == 1
    renamed = vp.rename_profile(p["id"], "ZKR Narration", tmp_path)
    assert renamed["name"] == "ZKR Narration"
    assert vp.get_profile(p["id"], tmp_path)["name"] == "ZKR Narration"
    assert vp.delete_profile(p["id"], tmp_path) is True
    assert vp.list_profiles(tmp_path) == []
