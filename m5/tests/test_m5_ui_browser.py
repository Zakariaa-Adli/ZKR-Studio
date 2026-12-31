"""Real Chrome UI interaction test for M5 Style, Reframe and Motion workspaces."""
from __future__ import annotations

import json
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import uvicorn
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from zkr.api import create_app  # noqa: E402

TOKEN = "m5-ui-token"
SHOTS = ROOT / "m5" / "results" / "screenshots"


def _free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait(client, headers, jid, timeout=180):
    t0 = time.time()
    while time.time() - t0 < timeout:
        j = client.get(f"/api/jobs/{jid}", headers=headers).json()
        if j["status"] in ("done", "failed"):
            assert j["status"] == "done", j
            return
        time.sleep(0.2)
    raise TimeoutError(jid)


def test_m5_creative_ui(tmp_path):
    app = create_app(TOKEN, tmp_path)
    h = {"Authorization": "Bearer " + TOKEN}
    with TestClient(app) as c:
        pid = c.post("/api/projects", json={"name": "M5 UI", "language": "ar"}, headers=h).json()["project"]["id"]
        src = ROOT / "m5" / "fixtures" / "portrait_clip.mp4"
        with src.open("rb") as f:
            assert c.post(f"/api/projects/{pid}/import", files={"file": ("portrait.mp4", f, "video/mp4")},
                          headers=h).status_code == 200
        for op in ("probe", "plan-cut", "extract-audio", "audio-master", "proxy"):
            _wait(c, h, c.post(f"/api/projects/{pid}/jobs/{op}", json={}, headers=h).json()["id"])
        assert c.post(f"/api/projects/{pid}/captions",
                      json={"s": 0.0, "e": 2.5, "text": "مرحباً بكم في استوديو ZKR"}, headers=h).status_code == 201
        _wait(c, h, c.post(f"/api/projects/{pid}/jobs/reframe-plan",
                           json={"params": {"enabled": True}}, headers=h).json()["id"])

    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", access_log=False))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        url = f"http://127.0.0.1:{port}/?session={TOKEN}"
        for _ in range(50):
            try:
                import urllib.request
                with urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/api/health",
                                                                   headers=h), timeout=0.5):
                    break
            except Exception:  # noqa: BLE001
                time.sleep(0.1)
        r = subprocess.run(["node", str(ROOT / "m5" / "tests" / "ui_browser.js"),
                            "--url", url, "--out", str(SHOTS)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
        assert r.returncode == 0, r.stdout + "\n" + r.stderr
        data = json.loads(r.stdout.strip())
        assert data["errors"] == [], data["errors"]
        assert data["styleCount"] == 5 and data["dir"] == "rtl"
        assert "45, 212, 191" in data["liveAccent"]  # #2DD4BF as computed rgb
        assert "yunet-face-aware" in data["reframeText"] and data["segs"] >= 5
        assert data["audit"]["overflow"] is False and data["audit"]["unnamed"] == 0
        assert (SHOTS / "05-style-rtl.png").is_file()
        assert (SHOTS / "06-reframe-rtl.png").is_file()
        assert (SHOTS / "07-motion-rtl.png").is_file()
    finally:
        server.should_exit = True
        thread.join(timeout=5)
