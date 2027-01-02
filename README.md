# ZKR Studio

<p align="center">
  <img src="docs/assets/logo.svg" width="72" alt="ZKR Studio logo">
</p>

**Offline-first video production for Windows 11 — Arabic, Darija, French and English.**

Turn talking-head footage into captioned, mastered, ready-to-post vertical video.
Everything runs on your own CPU: no account, no API key, no subscription, no cloud.

![ZKR Studio — Projects workspace (RTL)](docs/assets/projects-first-run-rtl.png)

## Features

| Area | What you get |
| --- | --- |
| **Edit** | Media import, silence cut, timeline, live 9:16 preview with safe zones |
| **Captions** | Offline Arabic/Darija-aware transcription, editable cards, undo/redo, SRT/TXT export |
| **Create** | Five original caption styles, YuNet face-aware 9:16 reframing, deterministic motion |
| **Audio** | Two-pass loudness mastering, optional denoise (FFmpeg or DeepFilterNet), local Arabic/English/French TTS, consent-gated voice profiles |
| **Everywhere** | One 57-capability contract shared by the desktop UI, CLI, local API and MCP server for AI agents |

AI-generated speech is always labelled. Voice profiles are local-only and require explicit consent; no cloning model is bundled. No native Darija TTS voice exists with a verified licence — Arabic MSA is used best-effort with a pronunciation dictionary, and the UI says so.

## Quick start

Requires Windows 11, Python 3.12 (isolated via [`uv`](https://docs.astral.sh/uv/)) and Node.js for rendering.

```powershell
uv sync
.\.venv\Scripts\python.exe -m zkr.launcher   # desktop app (local service on 127.0.0.1)
.\.venv\Scripts\python.exe -m pytest -q m1\tests m2\tests m3\tests m4\tests m5\tests m6\tests m7\tests
```

Optional models (denoise/TTS) download explicitly with licence and checksum:
`.\.venv\Scripts\python.exe m6\scripts\download_models.py`

> Windows Smart App Control may block the unsigned venv Python. Do not disable security —
> use the pinned managed CPython instead (exact command in `m5/M5_REPORT.md` §5).

## Technology

Python 3.12 · FastAPI (127.0.0.1, session token) · vanilla ES-module UI (no build step) ·
FFmpeg · faster-whisper (offline ASR) · Chrome compositor for frame-accurate rendering ·
ONNX Runtime / sherpa-onnx for local TTS · MCP stdio for agent clients.

Benchmarked on an HP EliteBook 845 G8 (Ryzen 5 PRO 5650U, 16 GB RAM): CPU-first by design.

## Project status

| Milestone | Scope | State |
| --- | --- | --- |
| M0–M1 | Research, feasibility spike | Complete (conditional GO) |
| M2 | Core pipeline MVP | Complete |
| M3 | Desktop application | Complete |
| M4 | Cross-agent bridge (CLI/API/MCP) | Complete |
| M5 | Style kit, face-aware reframing, motion | Complete |
| M6 | Audio intelligence: denoise, TTS, voice profiles | Complete |
| M7 | Premium platform design, grouped IA, command palette, presentation | This release — 68/68 tests |

Detailed reports, benchmarks and decisions live in `m1/`–`m7/`, `docs/decisions/` (ADR-001…011)
and `DESIGN.md`. Every dependency and model licence is recorded in `m1/licences/registry.json`.

## Screenshots

| Workspace | View |
| --- | --- |
| First run | ![First run](docs/assets/projects-first-run-rtl.png) |
| Command palette | ![Command palette](docs/assets/palette-rtl.png) |
| Text-to-speech | ![TTS](docs/assets/tts-empty-rtl.png) |
| Voice profiles | ![Voice profiles](docs/assets/profiles-empty-rtl.png) |

More captures: `m3/results/screenshots/`, `m5/results/screenshots/`, `m6/results/screenshots/`.

---

Founded and created by **Zakariaa Adli** ·
Contact: [zakariaaadlii@gmail.com](mailto:zakariaaadlii@gmail.com)
