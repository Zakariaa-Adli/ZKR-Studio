"""Responsible, consent-gated local voice profile management (ADR-010).

No cloning synthesis is bundled. Profiles store consent, provenance and metadata only;
generated speech must always be labelled AI-generated.
"""
from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from ..project import read_json, workspace_root, write_json

RESTRICTED = re.compile(r"impersonat|public figure|celebrity|politician|without (?:their |his |her )?consent", re.I)


def profiles_dir(workspace: str | Path | None = None) -> Path:
    d = workspace_root(workspace) / "voice-profiles"
    d.mkdir(parents=True, exist_ok=True)
    return d


def create_profile(name: str, consent_confirmed: bool, consent_statement: str,
                   purpose: str, provider: str = "local-owner-supplied",
                   model: str = "not-bundled", licence: str = "owner-responsibility",
                   workspace: str | Path | None = None) -> dict:
    if not name.strip() or len(name.strip()) > 100:
        raise ValueError("Profile name must be 1..100 characters")
    if consent_confirmed is not True:
        raise ValueError("Explicit consent_confirmed=true is required")
    if not consent_statement.strip() or len(consent_statement.strip()) < 12:
        raise ValueError("A consent statement of at least 12 characters is required")
    if RESTRICTED.search(purpose + " " + consent_statement):
        raise ValueError("Impersonation of public figures or third parties without authorisation is not permitted")
    pid = "vp-" + uuid.uuid4().hex[:10]
    doc = {"schemaVersion": 1, "id": pid, "name": name.strip(),
           "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "consent_confirmed": True, "consent_statement": consent_statement.strip(),
           "purpose": purpose.strip(), "provider": provider, "model": model,
           "licence": licence, "provenance": "owner-declared; local only",
           "cloning_synthesis_bundled": False, "ai_generated_labelling_required": True,
           "storage_bytes": 0}
    write_json(profiles_dir(workspace) / f"{pid}.json", doc)
    return doc


def list_profiles(workspace: str | Path | None = None) -> list[dict]:
    out = []
    for f in sorted(profiles_dir(workspace).glob("*.json")):
        try:
            out.append(read_json(f))
        except Exception:  # noqa: BLE001
            continue
    return out


def get_profile(profile_id: str, workspace: str | Path | None = None) -> dict:
    if not re.match(r"^vp-[a-f0-9]{10}$", profile_id):
        raise ValueError("Invalid profile id")
    f = profiles_dir(workspace) / f"{profile_id}.json"
    if not f.is_file():
        raise FileNotFoundError("Voice profile not found")
    return read_json(f)


def rename_profile(profile_id: str, name: str, workspace: str | Path | None = None) -> dict:
    if not name.strip() or len(name.strip()) > 100:
        raise ValueError("Profile name must be 1..100 characters")
    doc = get_profile(profile_id, workspace)
    doc["name"] = name.strip()
    write_json(profiles_dir(workspace) / f"{profile_id}.json", doc)
    return doc


def delete_profile(profile_id: str, workspace: str | Path | None = None) -> bool:
    doc = get_profile(profile_id, workspace)
    f = profiles_dir(workspace) / f"{profile_id}.json"
    samples = profiles_dir(workspace) / (profile_id + "-samples")
    if samples.exists():
        import shutil
        shutil.rmtree(samples)
    f.unlink()
    return doc["id"] == profile_id
