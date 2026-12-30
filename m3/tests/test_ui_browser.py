"""Real Chrome UI interaction test: RTL, live caption sync, undo/redo, exact frame, LTR toggle."""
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

TOKEN = "ui-test-token"
SHOTS = ROOT / "m3" / "results" / "screenshots"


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


def test_desktop_ui_interactions(tmp_path):
    app = create_app(TOKEN, tmp_path)
    headers = {"Authorization": "Bearer " + TOKEN}
    with TestClient(app) as c:
        pid = c.post("/api/projects", json={"name": "واجهة الاختبار", "language": "ar"}, headers=headers).json()["project"]["id"]
        src = ROOT / "m1" / "fixtures" / "video" / "synthetic_9x16_30s.mp4"
        with src.open("rb") as f:
            assert c.post(f"/api/projects/{pid}/import", files={"file": ("src.mp4", f, "video/mp4")},
                          headers=headers).status_code == 200
        for op in ("probe", "plan-cut", "extract-audio", "audio-master", "proxy"):
            jid = c.post(f"/api/projects/{pid}/jobs/{op}", json={}, headers=headers).json()["id"]
            _wait(c, headers, jid)
        assert c.post(f"/api/projects/{pid}/captions",
                      json={"s": 0.0, "e": 4.0, "text": "مرحباً بكم في استوديو ZKR"},
                      headers=headers).status_code == 201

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
                                                                   headers=headers), timeout=0.5):
                    break
            except Exception:  # noqa: BLE001
                time.sleep(0.1)
        r = subprocess.run(["node", str(ROOT / "m3" / "tests" / "ui_browser.js"),
                            "--url", url, "--out", str(SHOTS)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
        if r.returncode != 0:
            from zkr.project import lock_status
            for d in tmp_path.iterdir():
                if d.is_dir() and (d / '.zkr.lock').exists():
                    print('LOCK_DEBUG:', d.name, lock_status(d))
        assert r.returncode == 0, r.stdout + "\n" + r.stderr
        data = json.loads(r.stdout.strip())
        assert data["errors"] == [], data["errors"]
        assert data["dir0"] == "rtl"
        assert data["dir1"] == "ltr"
        assert data["capText0"] == "مرحباً بكم في استوديو ZKR"
        assert data["live"] == "تجربة تحرير مباشر"
        assert data["afterUndo"] == "مرحباً بكم في استوديو ZKR"
        assert data["audit"]["unnamed"] == 0
        assert data["audit"]["overflow"] is False
        assert data["audit"]["capDir"] == "rtl"
        assert (SHOTS / "02-captions-rtl.png").is_file()
        assert (SHOTS / "03-exact-frame-rtl.png").is_file()
    finally:
        server.should_exit = True
        thread.join(timeout=5)
