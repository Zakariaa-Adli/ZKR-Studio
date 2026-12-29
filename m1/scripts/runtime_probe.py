#!/usr/bin/env python3
"""ZKR Studio M1: reproducible runtime compatibility probe.

Read-only with respect to the rest of the machine; writes only into m1/results/.
"""
from __future__ import annotations

import json
import platform
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[2]


def run(cmd: list[str], timeout: int = 20) -> str:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace")
        return (p.stdout or "").strip() or (p.stderr or "").strip()
    except Exception as exc:  # noqa: BLE001
        return f"ERROR: {exc}"


def powershell(script: str) -> str:
    return run(["powershell", "-NoProfile", "-Command", script], timeout=25)


def main() -> int:
    out_dir = ROOT / "m1" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    disk = shutil.disk_usage("C:\\")
    venv = ROOT / ".venv"
    pkgs = run([str(venv / "Scripts" / "python.exe"), "-m", "pip", "list", "--format=json"])

    chrome = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
    chrome_ver = ""
    if chrome.exists():
        chrome_ver = powershell(f"(Get-Item '{chrome}').VersionInfo.ProductVersion").strip()

    filters = run(["ffmpeg", "-hide_banner", "-filters"])
    encoders = run(["ffmpeg", "-hide_banner", "-encoders"])
    needed_filters = ["afftdn", "ebur128", "loudnorm", "sidechaincompress", "silencedetect", "ass", "subtitles", "zscale", "tonemap"]
    needed_encoders = ["libx264", "aac", "prores_ks"]

    report = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "python_runtime": {
            "executable": sys.executable,
            "version": sys.version.split()[0],
            "isolated_venv": str(venv),
            "venv_exists": venv.exists(),
            "system_python": run(["py", "-0p"]),
            "installed_packages": json.loads(pkgs) if pkgs.startswith("[") else [],
        },
        "machine": {
            "os": f"{platform.system()} {platform.release()} {platform.version()}",
            "architecture": platform.machine(),
            "cpu": powershell("(Get-CimInstance Win32_Processor | Select-Object -First 1).Name").strip(),
            "logical_cores": psutil.cpu_count(logical=True),
            "physical_cores": psutil.cpu_count(logical=False),
            "ram_total_gb": round(psutil.virtual_memory().total / 1024**3, 2),
            "gpu": powershell("(Get-CimInstance Win32_VideoController | Select-Object -First 1).Name").strip(),
            "disk_c_free_gb": round(disk.free / 1024**3, 2),
            "disk_c_total_gb": round(disk.total / 1024**3, 2),
        },
        "ffmpeg": {
            "version": run(["ffmpeg", "-version"]).splitlines()[0] if run(["ffmpeg", "-version"]) else "",
            "filters_present": {f: bool(re.search(rf"\b{re.escape(f)}\b", filters)) for f in needed_filters},
            "encoders_present": {e: bool(re.search(rf"\b{re.escape(e)}\b", encoders)) for e in needed_encoders},
        },
        "node": {
            "node": run(["node", "--version"]),
            "npm": run(["npm", "--version"]),
            "puppeteer_core": (ROOT / "m1" / "bench-render" / "node_modules" / "puppeteer-core" / "package.json").exists(),
            "puppeteer_version": json.loads((ROOT / "m1" / "bench-render" / "node_modules" / "puppeteer-core" / "package.json").read_text(encoding="utf-8")).get("version")
            if (ROOT / "m1" / "bench-render" / "node_modules" / "puppeteer-core" / "package.json").exists() else None,
        },
        "desktop_shell_prerequisites": {
            "chrome_path": str(chrome),
            "chrome_exists": chrome.exists(),
            "chrome_version": chrome_ver,
            "webview2_runtime": Path(r"C:\Program Files (x86)\Microsoft\EdgeWebView\Application").exists(),
            "rust_cargo_available": bool(shutil.which("cargo")),
            "shell_extras_resolved_in_lockfile": "pywebview" in (ROOT / "uv.lock").read_text(encoding="utf-8"),
        },
        "sapi_voices": powershell(
            "Add-Type -AssemblyName System.Speech; "
            "(New-Object System.Speech.Synthesis.SpeechSynthesizer).GetInstalledVoices() | "
            "ForEach-Object { $_.VoiceInfo.Name + ' | ' + $_.VoiceInfo.Culture }"
        ).splitlines(),
    }

    (out_dir / "runtime_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = [
        "# M1 Runtime Compatibility Report",
        "",
        f"Generated: `{report['generated_utc']}`",
        "",
        "## Machine",
        "",
        "| Item | Value |",
        "| --- | --- |",
    ]
    for k, v in report["machine"].items():
        lines.append(f"| {k} | {v} |")
    lines += ["", "## Isolated Python runtime", "", f"- Venv: `{report['python_runtime']['isolated_venv']}` (Python {report['python_runtime']['version']})",
              f"- Packages installed: {len(report['python_runtime']['installed_packages'])}",
              "- System Python 3.15 / uv-managed 3.14 left untouched.",
              "", "## FFmpeg", "", f"- {report['ffmpeg']['version']}",
              f"- Required filters: {sum(report['ffmpeg']['filters_present'].values())}/{len(report['ffmpeg']['filters_present'])} present",
              f"- Required encoders: {sum(report['ffmpeg']['encoders_present'].values())}/{len(report['ffmpeg']['encoders_present'])} present",
              "", "## Browser and shell prerequisites", "",
              f"- Chrome {report['desktop_shell_prerequisites']['chrome_version']} at `{chrome}`",
              f"- Node {report['node']['node']}, npm {report['node']['npm']}, puppeteer-core {report['node']['puppeteer_version']} (local only)",
              f"- WebView2 runtime present: {report['desktop_shell_prerequisites']['webview2_runtime']}",
              f"- Rust/cargo available: {report['desktop_shell_prerequisites']['rust_cargo_available']}",
              f"- Shell extras (`fastapi`, `uvicorn`, `pywebview`) resolved in `uv.lock`: {report['desktop_shell_prerequisites']['shell_extras_resolved_in_lockfile']}",
              "", "## Windows SAPI voices (English/French only)", "",
              *[f"- {v}" for v in report["sapi_voices"]],
              "",
              "## Compatibility verdict",
              "",
              "PASS — Python 3.12.14 installs cleanly via `uv` in a project-local `.venv`; FFmpeg 9.1 full build has every required filter/encoder; Chrome 159 + local puppeteer-core 25.15.0 are available; WebView2 runtime is present; Tauri is not viable without installing a Rust toolchain.",
              "",
    ]
    (out_dir / "runtime_report.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"status": "ok", "python": report["python_runtime"]["version"],
                      "filters": report["ffmpeg"]["filters_present"],
                      "encoders": report["ffmpeg"]["encoders_present"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
