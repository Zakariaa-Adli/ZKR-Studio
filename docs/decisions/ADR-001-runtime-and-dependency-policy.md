# ADR-001 — Runtime and dependency policy

| Field | Value |
| --- | --- |
| Status | Accepted (M1) |
| Date | 2026-12-29 |
| Evidence | `m1/results/runtime_report.json`, `uv.lock`, `pyproject.toml` |

## Context

The default system Python is 3.15.0, with a uv-managed 3.14.7 also present. New Python releases commonly lack wheels for CTranslate2 / PyTorch / ONNX Runtime, and the user requires that no existing Python environment or global package set be modified. ZKR Studio must install reproducibly on the HP EliteBook 845 G8 (Windows 11, Ryzen 5 PRO 5650U, 15.3 GB RAM).

## Decision

1. **Pin Python 3.12 via `uv` in a project-local `.venv`** (`requires-python = "==3.12.*"`, `python-preference = "only-managed"`). `uv` 0.12.17 already provides managed CPython 3.12.14 on this machine; no system download or global install required.
2. **All Python packages pinned with exact versions in `uv.lock`**, created with `uv lock` and installed with `uv sync --locked`. Shell extras (`fastapi`, `uvicorn`, `pywebview`) are declared as optional extras and resolved in the same lockfile.
3. **Node tooling isolated per directory**: `m1/bench-render/node_modules` with exact `puppeteer-core@25.15.0` in `package-lock.json`; no `npm install -g`.
4. **FFmpeg/FFprobe remain external installed binaries** (Gyan 9.1-full_build, GPL-configured); verified present filters: `afftdn`, `ebur128`, `loudnorm`, `sidechaincompress`, `silencedetect`, `ass`, `subtitles`, `zscale`, `tonemap`; encoders: `libx264`, `aac`, `prores_ks`. No binary redistributed.
5. **Heavy optional models live in a gitignored cache** (`m1/models/`, later `<workspace>/models/`), acquired only with explicit consent, with URL, licence and SHA256 recorded in a download manifest.
6. **Licence allowlist** (per `ZKR_STUDIO_RESEARCH.md` §7.3): MIT, BSD-2/3, Apache-2.0, ISC, Unlicense, MPL-2.0 (file-level), LGPL only for external tools invoked as processes. No GPL/AGPL linked or bundled in core; no custom two-tier licences in core.

## Verified outcome

`uv sync --locked` created `.venv` with Python 3.12.14 and 35 packages (including `faster-whisper==1.1.0`, `ctranslate2==4.9.5`, `onnxruntime==1.32.0`, `pyarrow==21.0.0`, `psutil==7.0.0`, `pytest==8.4.2`, `Pillow==11.3.0`, plus explicitly pinned `requests==2.32.5`) without touching system Python 3.15 or uv-managed 3.14.7. `npm install` installed `puppeteer-core@25.15.0` locally (25 packages).

**Spike findings (dependency compatibility):** `faster-whisper==1.1.0` imports `requests` at runtime but its resolved dependency set under `uv` did not include it (`ModuleNotFoundError` on first ASR smoke run) — fixed by pinning `requests==2.32.5`. Its `decode_audio()` calls `av.open(..., metadata_errors="ignore")`, which was removed in `av==19.1.0` (the unpinned resolver result) while `av==14.4.0` has no Python 3.12 Windows wheel (source build blocked by Application Control policy). Pinned **`av==16.1.0`** (cp312 win_amd64 wheel present, `metadata_errors` supported) and verified a real Arabic transcription. These findings justify an explicit upper bound on `av` and an import/decoding smoke test in CI.

## Consequences

- Positive: fresh, offline-reproducible installer command (`uv sync --locked` + `npm ci` in the render bench dir); no dependency conflicts with `My Videos`, XAMPP or other projects.
- Negative: users need `uv` (or a shipped launcher that invokes it); Python 3.12 runtime must be maintained as ML wheels evolve.
- Risk: if a future ML dependency drops Python 3.12 wheels, bump the pin in a new ADR rather than drifting to system Python.
