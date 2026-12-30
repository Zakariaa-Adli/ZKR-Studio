"""FastAPI local service integration and security tests."""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from zkr.api import create_app  # noqa: E402

TOKEN = "test-session-token"


@pytest.fixture
def client(tmp_path):
    app = create_app(TOKEN, tmp_path)
    with TestClient(app) as c:
        yield c, tmp_path


def auth(client):
    return {"Authorization": "Bearer " + TOKEN}


def _wait_job(client, headers, jid, timeout=120):
    t0 = time.time()
    while time.time() - t0 < timeout:
        r = client.get(f"/api/jobs/{jid}", headers=headers)
        assert r.status_code == 200
        j = r.json()
        if j["status"] in ("done", "failed"):
            return j
        time.sleep(0.2)
    raise TimeoutError(jid)


def test_auth_origin_and_security(client):
    c, _ = client
    assert c.get("/api/health").status_code == 401
    assert c.get("/api/health", headers={"Authorization": "Bearer wrong"}).status_code == 401
    r = c.get("/api/health", headers=auth(c))
    assert r.status_code == 200 and r.json()["offline"] is True
    assert r.headers["cache-control"] == "no-store"
    bad = c.get("/api/health", headers={**auth(c), "Origin": "https://evil.example"})
    assert bad.status_code == 403
    assert c.get("/api/projects/..%2F..", headers=auth(c)).status_code in (400, 404)


def test_project_crud_upload_and_caption_editing(client, tmp_path):
    c, root = client
    r = c.post("/api/projects", json={"name": "API Project", "language": "ar"}, headers=auth(c))
    assert r.status_code == 201
    pid = r.json()["project"]["id"]

    r = c.patch(f"/api/projects/{pid}", json={"name": "Renamed", "safe_zone": "shorts"}, headers=auth(c))
    assert r.status_code == 200 and r.json()["project"]["name"] == "Renamed"
    assert any(p["id"] == pid for p in c.get("/api/projects", headers=auth(c)).json()["projects"])

    bad = tmp_path / "notes.txt"
    bad.write_text("nope", encoding="utf-8")
    assert c.post(f"/api/projects/{pid}/import", files={"file": ("notes.txt", b"nope", "text/plain")},
                  headers=auth(c)).status_code == 400

    src = tmp_path / "clip.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=16000:duration=2",
        "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono:d=0.5",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=16000:duration=2",
        "-filter_complex", "[0:a][1:a][2:a]concat=n=3:v=0:a=1[a]",
        "-f", "lavfi", "-i", "testsrc2=size=360x640:rate=30:duration=4.5",
        "-map", "3:v:0", "-map", "[a]", "-c:v", "libx264", "-preset", "ultrafast",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-shortest", str(src),
    ], check=True)
    with src.open("rb") as f:
        r = c.post(f"/api/projects/{pid}/import", files={"file": ("clip.mp4", f, "video/mp4")},
                   headers=auth(c))
    assert r.status_code == 200 and len(r.json()["source"]["sha256"]) == 64
    state = c.get(f"/api/projects/{pid}/state", headers=auth(c)).json()
    assert state["source"]["name"] == "clip.mp4"

    # Captions API (manual creation -> edit -> split -> undo -> redo -> style)
    r = c.post(f"/api/projects/{pid}/captions", json={"s": 0.0, "e": 3.0, "text": "مرحباً بكم في ZKR"},
               headers=auth(c))
    assert r.status_code == 201
    cid = r.json()["cards"][0]["id"]
    assert c.patch(f"/api/projects/{pid}/captions/{cid}", json={"text": "نص معدّل"},
                   headers=auth(c)).json()["cards"][0]["text"] == "نص معدّل"
    assert c.post(f"/api/projects/{pid}/captions/{cid}/split", headers=auth(c)).status_code == 200
    assert c.post(f"/api/projects/{pid}/captions/undo", headers=auth(c)).json()["undone"] is True
    assert c.post(f"/api/projects/{pid}/captions/redo", headers=auth(c)).json()["redone"] is True
    assert c.patch(f"/api/projects/{pid}/style",
                   json={"style": "zkr-bilingual", "safe_zone": "reels",
                         "position": {"margin_x": 0.12, "bottom": 0.24}}, headers=auth(c)).status_code == 200
    assert c.get(f"/api/projects/{pid}/captions", headers=auth(c)).json()["style"] == "zkr-bilingual"


def test_jobs_preview_frame_and_exports(client, tmp_path):
    c, _ = client
    src = ROOT / "m1" / "fixtures" / "video" / "synthetic_9x16_30s.mp4"
    pid = c.post("/api/projects", json={"name": "Jobs", "language": "ar"}, headers=auth(c)).json()["project"]["id"]
    with src.open("rb") as f:
        assert c.post(f"/api/projects/{pid}/import", files={"file": ("src.mp4", f, "video/mp4")},
                      headers=auth(c)).status_code == 200
    for op in ("probe", "plan-cut", "extract-audio", "proxy", "audio-master", "preview"):
        j = _wait_job(c, auth(c), c.post(f"/api/projects/{pid}/jobs/{op}", json={}, headers=auth(c)).json()["id"])
        assert j["status"] == "done", f"{op}: {j}"
    assert c.get(f"/api/projects/{pid}/media/proxy.mp4", headers=auth(c)).status_code == 200
    assert c.get(f"/api/projects/{pid}/preview/contact.jpg", headers=auth(c)).status_code == 200
    pf = c.post(f"/api/projects/{pid}/preview-frame", params={"t": 1.0, "width": 360, "height": 640},
                headers=auth(c))
    assert pf.status_code == 200 and pf.headers["content-type"] == "image/jpeg" and len(pf.content) > 1000

    # Full final render + export + QA via pipe job (offline, 30 s fixture -> ~14 s cut)
    j = _wait_job(c, auth(c), c.post(f"/api/projects/{pid}/jobs/pipe",
                                    json={"params": {"language": "ar", "width": 360, "height": 640,
                                                     "fps": 30, "preset": "ultrafast", "crf": 26}},
                                    headers=auth(c)).json()["id"], timeout=600)
    assert j["status"] == "done", j
    state = c.get(f"/api/projects/{pid}/state", headers=auth(c)).json()
    assert state["qa"]["ok"] is True
    assert all(state["exports"].values())
    for name in ("final.mp4", "subtitles.srt", "transcript.txt", "qa.json"):
        assert c.get(f"/api/projects/{pid}/exports/{name}", headers=auth(c)).status_code == 200
    assert c.get(f"/api/projects/{pid}/exports/secret.env", headers=auth(c)).status_code == 400
