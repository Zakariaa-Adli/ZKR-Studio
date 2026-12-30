"""Cross-process project locking, ownership, stale recovery and job isolation (ADR-008)."""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from zkr import jobs, services  # noqa: E402
from zkr.project import (ProjectLockedError, create_project, lock_status,  # noqa: E402
                         project_lock, release_lock, write_json)


def _child_hold_lock(pdir: Path, owner: str, seconds: float):
    code = "\n".join([
        "import sys, time",
        f"sys.path.insert(0, r'{ROOT}')",
        "from zkr.project import project_lock",
        f"with project_lock(r'{pdir}', owner='{owner}', mode='write'):",
        "    print('LOCKED', flush=True)",
        f"    time.sleep({seconds})",
    ])
    return subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True)


def test_cross_process_conflict_and_release(tmp_path):
    pdir = create_project("LockTest", workspace=tmp_path)
    child = _child_hold_lock(pdir, "agent-A", 2.0)
    try:
        line = child.stdout.readline().strip()
        if line != "LOCKED":
            child.wait(timeout=10)
            raise AssertionError(f"child stderr: {child.stderr.read()[-600:]}")
        assert line == "LOCKED"
        with pytest.raises(services.CapabilityError) as e:
            services.run_capability("caption_add", {"project_id": pdir.name, "s": 0.0, "e": 1.0, "text": "x"},
                                    workspace=tmp_path, owner="agent-B")
        assert e.value.code == "E_LOCKED" and "agent-A" in e.value.message
        with pytest.raises(ProjectLockedError):
            release_lock(pdir, force=False)
    finally:
        child.wait(timeout=10)
    assert lock_status(pdir) is None
    assert services.run_capability("caption_add", {"project_id": pdir.name, "s": 0.0, "e": 1.0, "text": "x"},
                                   workspace=tmp_path, owner="agent-B")["captions"]["cards"]


def test_stale_lock_recovery(tmp_path):
    pdir = create_project("StaleTest", workspace=tmp_path)
    expired = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat(timespec="seconds")
    write_json(pdir / ".zkr.lock", {"pid": 999999, "owner": "crashed-agent", "mode": "write",
                                    "token": "old", "started_at": expired, "expires_at": expired})
    assert lock_status(pdir)["stale"] is True
    with project_lock(pdir, owner="recovery", mode="write") as info:
        assert info["owner"] == "recovery"
        assert lock_status(pdir)["owner"] == "recovery"
    assert lock_status(pdir) is None


def test_concurrent_agents_no_corruption(tmp_path):
    pdir = create_project("Concurrent", workspace=tmp_path)
    code = "\n".join([
        "import sys, json",
        f"sys.path.insert(0, r'{ROOT}')",
        "from zkr import services",
        "try:",
        f"    r = services.invoke('caption_add', {{'project_id': '{pdir.name}', 's': 0.0, "
        "'e': 2.0, 'text': 'from-agent'}, workspace=r'" + str(tmp_path) + "', "
        "owner='agent-concurrent')\n"
        "    print('OK' if r['ok'] else 'FAIL')\n"
        "except services.CapabilityError as e:\n"
        "    print(e.code)\n",
    ])
    procs = [subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True) for _ in range(2)]
    outs = [p.communicate(timeout=60)[0].strip() for p in procs]
    assert all(o in ("OK", "E_LOCKED") for o in outs), outs
    state = services.run_capability("captions_get", {"project_id": pdir.name}, workspace=tmp_path)
    assert isinstance(state["captions"]["cards"], list)
    assert len(state["captions"]["cards"]) <= 2


def test_job_ownership_isolation(tmp_path):
    pdir = create_project("JobTest", workspace=tmp_path)
    j1 = jobs.start_owned_job(pdir, "job0000001", "agent-A", "probe")
    assert j1["status"] == "running" and j1["owner"] == "agent-A"
    with pytest.raises(ProjectLockedError) as e:
        jobs.start_owned_job(pdir, "job0000002", "agent-B", "probe")
    assert e.value.info.get("kind") == "active_job"
    jobs.finish_job(pdir, "job0000001", "done")
    j2 = jobs.start_owned_job(pdir, "job0000002", "agent-B", "probe")
    assert j2["owner"] == "agent-B"
    jobs.finish_job(pdir, "job0000002", "failed", "simulated error")
    assert len(jobs.list_jobs(pdir)) == 2
