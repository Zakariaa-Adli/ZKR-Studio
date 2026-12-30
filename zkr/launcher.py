"""ZKR Studio desktop launcher: local FastAPI on 127.0.0.1 + Chrome app window (ADR-005/007)."""
from __future__ import annotations

import argparse
import secrets
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import uvicorn

from .api import create_app

CHROME_CANDIDATES = [
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
]


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def chrome_path() -> Path | None:
    env = __import__("os").environ.get("ZKR_CHROME_PATH")
    if env and Path(env).is_file():
        return Path(env)
    return next((p for p in CHROME_CANDIDATES if p.is_file()), None)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="zkr.launcher")
    ap.add_argument("--no-browser", action="store_true", help="serve locally without opening Chrome")
    ap.add_argument("--workspace", help="project workspace root")
    ap.add_argument("--port", type=int, default=0, help="fixed localhost port (default: auto)")
    args = ap.parse_args(argv)

    port = args.port or free_port()
    token = secrets.token_urlsafe(24)
    app = create_app(token, args.workspace)
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", access_log=False)
    server = uvicorn.Server(config)

    import threading
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    url = f"http://127.0.0.1:{port}"
    for _ in range(50):
        try:
            req = urllib.request.Request(url + "/api/health", headers={"Authorization": "Bearer " + token})
            with urllib.request.urlopen(req, timeout=0.5):
                break
        except Exception:  # noqa: BLE001
            time.sleep(0.1)
    else:
        print("ZKR Studio: local server failed to start", file=sys.stderr)
        return 1

    print(f"ZKR Studio running at {url} (localhost only)", flush=True)
    chrome = None if args.no_browser else chrome_path()
    if chrome:
        proc = subprocess.Popen([
            str(chrome), f"--app={url}/?session={token}",
            "--window-size=1440,900", "--no-first-run", "--disable-background-networking",
        ])
        try:
            while proc.poll() is None:
                time.sleep(0.5)
        except KeyboardInterrupt:
            pass
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    pass
    else:
        if not args.no_browser:
            print("Chrome not found; server is running — open the URL manually.", file=sys.stderr)
        try:
            while True:
                time.sleep(0.5)
        except KeyboardInterrupt:
            pass
    server.should_exit = True
    thread.join(timeout=5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
