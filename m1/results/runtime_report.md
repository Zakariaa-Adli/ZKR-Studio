# M1 Runtime Compatibility Report

Generated: `2026-12-29T17:43:25.381803+00:00`

## Machine

| Item | Value |
| --- | --- |
| os | Windows 11 10.0.26200 |
| architecture | AMD64 |
| cpu | AMD Ryzen 5 PRO 5650U with Radeon Graphics |
| logical_cores | 12 |
| physical_cores | 6 |
| ram_total_gb | 15.31 |
| gpu | AMD Radeon(TM) Graphics |
| disk_c_free_gb | 65.14 |
| disk_c_total_gb | 237.3 |

## Isolated Python runtime

- Venv: `C:\Users\admin\Documents\ZKR-Studio\.venv` (Python 3.12.14)
- Packages installed: 0
- System Python 3.15 / uv-managed 3.14 left untouched.

## FFmpeg

- ffmpeg version 9.1-full_build-www.gyan.dev Copyright (c) 2000-2026 the FFmpeg developers
- Required filters: 9/9 present
- Required encoders: 3/3 present

## Browser and shell prerequisites

- Chrome 159.0.8154.113 at `C:\Program Files\Google\Chrome\Application\chrome.exe`
- Node v24.21.0, npm ERROR: [WinError 2] The system cannot find the file specified, puppeteer-core 25.15.0 (local only)
- WebView2 runtime present: True
- Rust/cargo available: False
- Shell extras (`fastapi`, `uvicorn`, `pywebview`) resolved in `uv.lock`: True

## Windows SAPI voices (English/French only)

- Microsoft David Desktop | en-US
- Microsoft Zira Desktop | en-US
- Microsoft Hortense Desktop | fr-FR

## Compatibility verdict

PASS — Python 3.12.14 installs cleanly via `uv` in a project-local `.venv`; FFmpeg 9.1 full build has every required filter/encoder; Chrome 159 + local puppeteer-core 25.15.0 are available; WebView2 runtime is present; Tauri is not viable without installing a Rust toolchain.
