"""Real Chrome UI test for M7: grouped rail, palette, empty states, responsive (1440/1024/390)."""
from __future__ import annotations

import json, socket, subprocess, sys, threading, time, urllib.request
from pathlib import Path

import uvicorn

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from zkr.api import create_app  # noqa: E402

TOKEN = "m7-ui-token"
SHOTS = ROOT / "docs" / "assets"


def _free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_m7_platform_ui(tmp_path):
    app = create_app(TOKEN, tmp_path)
    h = {"Authorization": "Bearer " + TOKEN}
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", access_log=False))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        url = f"http://127.0.0.1:{port}/?session={TOKEN}"
        for _ in range(50):
            try:
                with urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/api/health", headers=h), timeout=0.5):
                    break
            except Exception:  # noqa: BLE001
                time.sleep(0.1)
        r = subprocess.run(["node", str(ROOT / "m7" / "tests" / "ui_browser.js"),
                            "--url", url, "--out", str(SHOTS)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
        assert r.returncode == 0, r.stdout + "\n" + r.stderr
        data = json.loads(r.stdout.strip())
        assert data["errors"] == [], data["errors"]
        assert data["focusedId"] == "newName"
        assert len(data["rail"]["groups"]) == 4 and len(data["rail"]["items"]) == 12
        assert all(i["aria"] for i in data["rail"]["items"])
        assert data["afterArrow"] == "media"
        assert data["paletteView"] == "view-tts"
        for name in ("tablet", "mobile"):
            assert not data["audits"][name]["overflow"], data["audits"][name]
            assert data["audits"][name]["unnamed"] == 0, data["audits"][name]
        assert data["audits"]["mobile"]["navCollapsed"] is True
        assert data["audit"]["dir"] == "rtl" and not data["audit"]["overflow"] and data["audit"]["unnamed"] == 0
        assert data["audit"]["brandMark"] is True
        for n in ("projects-first-run-rtl.png", "projects-rtl.png", "tts-empty-rtl.png",
                  "profiles-empty-rtl.png", "palette-rtl.png", "projects-mobile.png"):
            assert (SHOTS / n).is_file(), n
    finally:
        server.should_exit = True
        thread.join(timeout=5)
