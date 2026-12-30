"""Cross-process job ownership records for ZKR Studio M4 (ADR-008).

Long-running video jobs are stored under <project>/jobs/<job_id>.json so separate
agent/MCP/API processes can observe ownership and avoid destructive overlap.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .project import ProjectLockedError, project_lock, read_json, utc_now, write_json

JOB_TTL_S = 3600


def _jobs_dir(pdir: Path) -> Path:
    d = Path(pdir).resolve() / "jobs"
    d.mkdir(parents=True, exist_ok=True)
    return d


def write_job(pdir: Path, job_id: str, owner: str, operation: str,
              status: str = "queued", stage: str = "queued", percent: int = 0,
              error: str | None = None) -> dict:
    if not job_id.isalnum():
        raise ValueError("Invalid job id")
    now = datetime.now(timezone.utc)
    doc = {"id": job_id, "owner": owner, "operation": operation, "status": status,
           "stage": stage, "percent": percent, "error": error,
           "started_at": now.isoformat(timespec="seconds"),
           "expires_at": (now + timedelta(seconds=JOB_TTL_S)).isoformat(timespec="seconds")}
    write_json(_jobs_dir(pdir) / f"{job_id}.json", doc)
    return doc


def read_job(pdir: Path, job_id: str) -> dict | None:
    f = _jobs_dir(pdir) / f"{job_id}.json"
    return read_json(f) if f.is_file() else None


def active_job(pdir: Path) -> dict | None:
    for f in sorted(_jobs_dir(pdir).glob("*.json"), reverse=True):
        try:
            doc = read_json(f)
        except Exception:  # noqa: BLE001
            continue
        if doc.get("status") in ("queued", "running"):
            try:
                if datetime.now(timezone.utc) > datetime.fromisoformat(doc["expires_at"]):
                    doc["status"] = "expired"
                    write_json(f, doc)
                    continue
            except Exception:  # noqa: BLE001
                pass
            return doc
    return None


def start_owned_job(pdir: Path, job_id: str, owner: str, operation: str) -> dict:
    """Claim the project's job slot atomically under the project lock."""
    with project_lock(pdir, owner=owner, mode="write", operation="job.start"):
        cur = active_job(pdir)
        if cur:
            raise ProjectLockedError({"owner": cur["owner"], "id": cur["id"],
                                      "operation": cur["operation"], "status": cur["status"],
                                      "kind": "active_job"})
        return write_job(pdir, job_id, owner, operation, "running", "starting", 2)


def finish_job(pdir: Path, job_id: str, status: str, error: str | None = None) -> dict | None:
    doc = read_job(pdir, job_id)
    if not doc:
        return None
    doc.update({"status": status, "stage": "done" if status == "done" else "failed",
                "percent": 100 if status == "done" else doc.get("percent", 0),
                "error": error, "finished_at": utc_now()})
    write_json(_jobs_dir(pdir) / f"{job_id}.json", doc)
    return doc


def list_jobs(pdir: Path) -> list[dict]:
    out = []
    for f in sorted(_jobs_dir(pdir).glob("*.json"), reverse=True):
        try:
            out.append(read_json(f))
        except Exception:  # noqa: BLE001
            continue
    return out
