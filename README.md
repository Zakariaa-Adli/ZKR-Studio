# ZKR Studio

**Offline-first video production application for Windows 11 — built for Arabic, Darija, French and English.**

ZKR Studio is an original desktop studio for turning talking-head footage into captioned, mastered, ready-to-post vertical video. It runs on ordinary CPU hardware, keeps every file on your machine, and works without an AI agent, an API key or a paid subscription.

| Status | Detail |
| --- | --- |
| M0 — Research | Complete (`ZKR_STUDIO_RESEARCH.md`) |
| M1 — Feasibility spike | Complete, **conditional GO** (`m1/M1_REPORT.md`); 13/13 automated tests passing |
| M2 — Core pipeline MVP | Implemented on `m2/core-pipeline` (PR #3, open); 60 s offline acceptance 9/9 assertions |
| M3 — Desktop application | Implemented on `m3/desktop-ui` (PR #4, open); local FastAPI + Chrome app window, RTL caption editor |
| M4 - Cross-agent bridge | Implemented on `m4/cross-agent-bridge` (PR #5); 34-capability manifest, MCP stdio, 4 agent configs |
| M5 - Creative video intelligence | Implemented on `m5/creative-video-intelligence`; 5 original OFL style presets, YuNet face-aware 9:16 reframing, deterministic motion; 52/52 tests passing |
| M6 - Audio intelligence | Implemented on `m6/audio-intelligence`; optional denoise, offline Arabic/English/French TTS, consent-gated local voice profiles; 67/67 tests passing |
| Merge state | PRs are not merged automatically; merge M5 (PR #6) before M6 (PR #7) |

The default visual language follows the ZAKARIAA brand tokens (`#070A0F` obsidian canvas, `#101622` surfaces, `#38BDF8` sky accent, `#2DD4BF` verified teal, `#F59E0B` warning amber). No logo or restricted asset is invented or bundled.

---

## Vision and product goals

1. **Local-first and offline-capable.** After explicit model download, the complete editing pipeline runs with no network access. No paid API is ever required for core processing.
2. **CPU-first on real hardware.** Designed and benchmarked on an HP EliteBook 845 G8 (Ryzen 5 PRO 5650U, 16 GB RAM, integrated Radeon graphics). Optional GPU acceleration is never a prerequisite.
3. **Provider-agnostic.** The deterministic core works with no AI agent. OpenCode, Claude Code, Codex, Gemini CLI and other agents are optional clients through one versioned capability contract over CLI / local API / MCP stdio.
4. **Stage-gated and resumable.** Every stage has versioned JSON contracts, approval gates, explicit failures and content-hash caching so work can be inspected, undone and resumed.
5. **Clean-room and licence-clean.** Built from specifications, never from restricted source code, fonts, audio or branding. Every dependency and model is recorded in `m1/licences/registry.json`.

---

## Architecture overview

Four surfaces sit above an application core, deterministic domain services and swappable engine adapters. Only adapters touch subprocesses, browsers or models.

```mermaid
flowchart TB
    subgraph Surfaces["Surfaces (M2-M4)"]
        UI["Dark desktop UI<br/>RTL/LTR · stage gates"]
        CLI["zkr CLI<br/>JSON · stable exit codes"]
        API["Local HTTP API<br/>127.0.0.1 + session token"]
        MCP["MCP stdio server<br/>read-only by default"]
    end

    subgraph Contract["M4 unified capability contract (v1.0.0)"]
        MANIFEST["57 capabilities<br/>JSON Schema · permissions"]
        LOCK["Cross-process lock<br/>+ job ownership"]
    end

    subgraph App["Application core"]
        ORC["Stage orchestrator<br/>checkpoints · locks · undo"]
        GATES["Approval gates<br/>hashed decisions"]
        REG["Provider & licence registry<br/>consent · cost · offline guard"]
        MODELS["Model manager<br/>size · SHA256 · licence"]
    end

    subgraph Domain["Deterministic domain services"]
        PLAN["Cut / silence planner"]
        ASR["Transcription & alignment"]
        CAP["Caption engine<br/>RTL · line break · manual edit"]
        LAY["Layout & safe zones"]
        TL["Timeline model frame(t)"]
        AUD["Audio chain & loudness"]
        QA["QA suite"]
        EXP["Exporters MP4 · SRT/TXT"]
    end

    subgraph Adapters["Engine adapters"]
        FFMPEG["FFmpeg / FFprobe"]
        WHISPER["faster-whisper int8<br/>whisper.cpp fallback"]
        CHROME["Chrome headless compositor"]
        FONTS["Local OFL fonts"]
    end

    Surfaces --> Contract
    Contract --> App
    App --> Domain
    Domain --> Adapters
```

**Data flow:**

```text
Import -> Probe -> Silence cut plan -> Offline ASR -> Captions (auto + manual edit)
       -> Style & safe zones -> Preview -> Chrome frame render -> Audio cleanup/loudness
       -> Mux + MP4 QA -> final.mp4 + subtitles.srt + transcript.txt
```

Architecture decisions: `docs/decisions/ADR-001…008.md`; UI design direction: `DESIGN.md`; M4 design: `m4/M4_DESIGN.md`.

---

## Capability status (verified vs proposed vs experimental)

| Status | Capabilities |
| --- | --- |
| **Verified in M1** | Isolated Python 3.12 runtime; FFmpeg audio cleanup and two-pass `-14 LUFS` loudness master; silence/cut planning; offline faster-whisper and whisper.cpp transcription with measured WER/CER; deterministic Chrome `frame(t)` caption rendering with independently licensed OFL fonts; safe-zone pixel QA; SRT export; end-to-end offline 30 s 1080×1920 chain. |
| **Implemented in M2/M3** (PR #3/#4 open) | Versioned project contracts, media import/probe, silence cut, offline ASR, Arabic/Darija-aware captions with manual editing and undo/redo, styles and safe zones, preview/final Chrome compositor, SRT/TXT export, final MP4 QA, dark desktop UI, `zkr` CLI. |
| **Implemented in M4** (PR #5 open) | Versioned 34-capability manifest, unified service layer for CLI/API/MCP, official MCP stdio server (read-only by default), cross-process project locking and job ownership, generated configs for OpenCode, Claude Code, Codex and Gemini CLI (protocol-level tested; real host clients untested). |
| **Implemented in M5** | Five original OFL style presets + custom presets, optional YuNet (232 KB, MIT) face-aware 9:16 reframing with smoothing/fallbacks/manual overrides, deterministic reduced-motion-safe motion, focused Style/Reframe/Motion UI workspaces, 46-capability CLI/API/MCP parity. |
| **Implemented in M6** | Optional denoise (FFmpeg `afftdn` deterministic default; opt-in 25.7 MB DeepFilterNet3 binary), offline local TTS (Apache-2.0 Tiny-Voca Arabic MSA + Kokoro English/French via sherpa-onnx, custom pronunciation dictionary), consent-gated local voice profiles with no bundled cloning model, focused Denoise/TTS/Profiles UI workspaces, 57-capability CLI/API/MCP parity. |
| **Proposed later (M7)** | CapCut/OTIO export, installer, optional owner-supplied authorised voice-cloning adapter. |
| **Experimental / unresolved** | Darija ASR accuracy (no labelled transcript set yet), `whisper.cpp` word timestamps, background matting / "words behind speaker", semantic shot search, native Darija TTS (no verified-licence voice found), voice-cloning synthesis (no permissive CPU-feasible model bundled, Fish Audio optional only), local LLM helper. |
| **Optional paid (never mandatory)** | fal.ai generated scenes, Adobe Enhance Speech, cloud agents, Fish Audio API. Disabled by default; any metered call requires explicit consent and a visible cost estimate. |

---

## Offline-first philosophy

- Core editing requires **no agent, no LLM provider, no API key and no network** after models are installed.
- Models are acquired only with explicit consent showing name, size, licence and SHA256, and cached outside project folders (`m1/models/` in M1).
- Local HTTP services bind to `127.0.0.1` with a session token; CORS is disabled and LAN exposure requires explicit opt-in.
- Telemetry is off. All external or metered calls would be recorded in an append-only provenance log.
- Paid providers are isolated capability plugins; the application is complete if they are removed.

---

## Languages

| Language | Status |
| --- | --- |
| Arabic (MSA) | Verified offline transcription on FLEURS ar_eg (CER 0.000 on clean read speech); RTL caption shaping visually verified. |
| Darija (Moroccan Arabic) | Real human Darija produced coherent Arabic script in qualitative checks; **accuracy is not yet measured** — manual caption editing is first-class. |
| French | Verified offline transcription (faster-whisper-small mean CER 0.053 on FLEURS fr_fr). |
| English | Verified offline transcription (faster-whisper-small mean CER 0.071 on FLEURS en_us); one 4.14 s short clip remains an outlier under investigation. |

Auto-detection is advisory; language selection is explicit per project to handle Arabic/French code-switching honestly.

---

## Hardware and runtime requirements

Validated on the target machine:

| Component | Requirement / observed |
| --- | --- |
| OS | Windows 11 Pro (64-bit) |
| CPU | AMD Ryzen 5 PRO 5650U, 6 cores / 12 threads (CPU-first; no CUDA required) |
| RAM | 16 GB (15.3 GB usable); serialized heavy stages keep peak RSS below 1 GB in the M1 chain |
| Disk | 256 GB SSD; ~62.8 GB free at M1 end. MVP default model 141 MB; 60 s final frame cache ~63.5 MB; final render preflight requires ≥ 5 GB free |
| FFmpeg | 9.1-full_build (Gyan) installed externally; verified `afftdn`, `ebur128`, `loudnorm`, `sidechaincompress`, `silencedetect`, `ass`, `subtitles`, `zscale`, `tonemap`, `libx264`, `aac`, `prores_ks` |
| Python | Isolated managed **CPython 3.12.14** via `uv` (`uv sync --locked`); system Python 3.15 and uv-managed 3.14 are never modified |
| Node.js | v24.21.0 with local `puppeteer-core@25.15.0` |
| Browser | Google Chrome 159 (headless CDP compositor); WebView2 runtime present |

---

## Technology stack

| Layer | Choice | Licence |
| --- | --- | --- |
| Python runtime | 3.12 pinned via `uv` + `uv.lock` | PSF-2.0 / Apache-2.0 OR MIT |
| ASR (default) | `faster-whisper==1.1.0` int8 + CTranslate2 4.9.5 + `av==16.1.0` + `requests==2.32.5` | MIT / BSD-3-Clause / Apache-2.0 |
| ASR (fallback) | `whisper.cpp` release `b5907` win-x64 CPU, `ggml-base-q5_1.bin` | MIT |
| Media | FFmpeg / FFprobe (external process) | GPL-enabled build; not redistributed |
| Compositor | Chrome headless via local `puppeteer-core@25.15.0` | Apache-2.0 (Chrome: proprietary, free to use) |
| Fonts | IBM Plex Sans Arabic + Inter from upstream `google/fonts` | OFL-1.1 (licence texts bundled) |
| Tests | `pytest==8.4.2`, Pillow, psutil | MIT / HPND / BSD-3-Clause |
| Desktop shell (M3) | FastAPI + uvicorn on `127.0.0.1` + Chrome app window (ADR-005/007), `python-multipart` | MIT / BSD-3-Clause / Apache-2.0 |
| Cross-agent bridge (M4) | Official MCP Python SDK `mcp==2.4.1` + `jsonschema==4.26.0` + `httpx==0.28.1` | MIT / MIT / BSD-3-Clause |

Full dependency and model provenance: `m1/licences/registry.json` and `m1/licences/model_download_manifest.json`.

---

## M1 benchmark results

Measured on the HP EliteBook 845 G8; complete evidence in `m1/M1_REPORT.md` and `m1/results/`. An unrelated Remotion render in another workspace was active during later runs, so throughput figures include conservative CPU contention.

**ASR bake-off** (offline, 36 exact runs + 2 qualitative Darija, 0 errors):

| Engine / model | Model | ar / fr / en mean CER | RTF | Peak RSS |
| --- | --- | --- | --- | --- |
| faster-whisper int8 · base *(default)* | 141 MB | 0.000 / 0.115 / 0.170 | 0.30–0.41 | 298–308 MB |
| faster-whisper int8 · small *(opt-in)* | 464 MB | 0.000 / 0.053 / 0.071 | 0.82–1.12 | 666–684 MB |
| whisper.cpp q5_1 · base *(fallback)* | 57 MB | 0.000 / 0.118 / 0.157 | 0.37–0.43 | 214–215 MB |
| whisper.cpp q5_1 · small | 181 MB | 0.000 / 0.073 / 0.077 | 1.12–1.35 | 481–484 MB |

**Chrome compositor** (300 frames/tier, pure `frame(t)`, local OFL fonts):

| Tier | Best | Under contention | 60 s prediction |
| --- | --- | --- | --- |
| Proxy 360×640 | 23.40 fps | 11.39 fps | 1.28–2.63 min |
| Draft 720×1280 | 19.72 fps | 7.82 fps | 1.52–3.84 min |
| Final 1080×1920 | 12.69 fps | 5.98 fps | 2.36–5.02 min |

Peak RSS 535–569 MB; 3/3 sample frames perceptually deterministic (0 significant pixel differences).

**Audio and offline chain:** master `-14.8 LUFS / -1.0 dBTP`; hot input `-13.6 LUFS / -2.0 dBTP`; 30 s final encode (1080×1920 medium CRF18) 49.97 s, 1761.7 MB RSS, 35.29 MB. Offline 30 s end-to-end chain produced a verified 1080×1920 H.264 `yuv420p` / AAC 48 kHz MP4 with `-14.0 LUFS`, `-2.9 dBTP`, 0 safe-zone violations and a valid SRT — all 6 assertions passed; peak stage RSS 879.7 MB.

---

## Installation and reproducibility

```powershell
cd C:\Users\admin\Documents\ZKR-Studio

# One isolated environment; never touches system Python
uv sync --locked

cd m1\bench-render
npm ci
cd ..\..\zkr\render
npm ci
cd ..\..

# Explicit, checksummed model acquisition (851.7 MB total; MVP needs only 141 MB)
.\.venv\Scripts\python.exe m1\scripts\download_models.py

# Rebuild licence-clean fixtures and evidence
.\.venv\Scripts\python.exe m1\scripts\build_fixtures.py
.\.venv\Scripts\python.exe m1\scripts\audio_bench.py
.\.venv\Scripts\python.exe m1\scripts\frame_bench.py
.\.venv\Scripts\python.exe m1\scripts\asr_bench.py
.\.venv\Scripts\python.exe m1\scripts\spike_chain.py --asr faster-whisper --model faster-whisper-base
```

To reproduce the environment on a clean machine, install `uv` and Node 24, then run `uv sync --locked` and `npm ci`. FFmpeg 9.1 and Chrome 159 must be installed externally.

---

## Testing

```powershell
.\.venv\Scripts\python.exe -m pytest -q m1\tests m2\tests m3\tests m4\tests m5\tests m6\tests
```

**Current result on `m6/audio-intelligence`: 67/67 passed** (M1 13, M2 13, M3 4, M4 11, M5 11, M6 15). Covers runtime compatibility, fixture hashes, audio loudness/encode, perceptual frame determinism, offline ASR, 60 s acceptance contracts, FastAPI auth/security/jobs, real Chrome UI interaction (RTL, live sync, undo/redo, exact frame), capability manifest consistency, MCP stdio protocol via the official SDK, cross-process locking, job ownership, adapter configurations, original style presets, deterministic motion, real-portrait YuNet detection and fallbacks, M5 UI workspaces, optional denoise presets, offline Arabic/English/French TTS, consent-gated voice profiles and M6 UI workspaces.

**Windows Smart App Control note:** if your machine blocks the unsigned `.venv\Scripts\python.exe` (Smart App Control enforcement), do not disable system security; run the pinned managed CPython 3.12 interpreter with the project's site-packages on `PYTHONPATH` (exact commands in `m5/M5_REPORT.md` §5).

Launch the desktop app with `python -m zkr.launcher` from the isolated environment.

---

## Project structure

```text
ZKR-Studio/
├── ZKR_STUDIO_RESEARCH.md          # M0: clean-room research report
├── m1/
│   ├── M1_REPORT.md                # M1: benchmarks, budget, GO conditions
│   ├── assets/fonts/               # Upstream OFL-1.1 fonts + licences + manifest
│   ├── bench-render/               # Isolated Chrome CDP benchmark harness
│   ├── fixtures/                   # Fixture manifest + reproducible builder
│   ├── licences/                   # Registry + checksummed model download manifest
│   ├── results/                    # Machine-readable benchmark evidence
│   ├── scripts/                    # Reproducible probe, benchmark and chain scripts
│   └── tests/test_m1.py            # Automated M1 verification suite
├── zkr/                            # Core library, CLI, FastAPI, MCP stdio, launcher, UI
├── docs/decisions/ADR-001..010.md  # Architecture decisions M1-M6
├── DESIGN.md                       # M3 UI design direction (source of truth)
├── m2/ m3/ m4/ m5/ m6/             # Milestone reports, benchmarks, adapters, tests
├── pyproject.toml / uv.lock        # Pinned isolated Python 3.12 environment
└── .gitignore                      # Excludes .venv, models, caches, generated media
```

---

## Roadmap

| Phase | Scope | State |
| --- | --- | --- |
| M0 | Clean-room research, licence and hardware audit | Complete |
| M1 | Runtime, fixtures, ASR, compositor, audio/budget benchmarks, ADRs, GO/NO-GO | Complete (conditional GO) |
| M2 | Core pipeline MVP: projects, import, probe, silence cut, offline ASR, captions + manual editing, styling/safe zones, preview/render, SRT/TXT, final MP4 QA | Implemented (`m2/core-pipeline`, PR #3 open) |
| M3 | Dark Windows desktop UI, RTL caption editor, live preview, local FastAPI | Implemented (`m3/desktop-ui`, PR #4 open) |
| M4 | Unified 34-capability manifest, CLI/API/MCP service layer, MCP stdio, 4 agent configs, cross-process locking | Implemented (`m4/cross-agent-bridge`, PR #5 open) |
| M5 | Original style kit, face-aware reframe, lightweight motion | Implemented (`m5/creative-video-intelligence`); 52/52 tests |
| M6 | Optional denoise, local TTS / voice cloning (opt-in only) | Implemented (`m6/audio-intelligence`); 67/67 tests |
| M7 | CapCut/OTIO export, packaging and release hardening | Planned |

---

## Known limitations

- **Darija accuracy is unmeasured.** No labelled Darija evaluation set was available in M1; manual correction is mandatory in the design.
- **Clean read-speech bias.** CER 0.000 on Arabic FLEURS does not predict spontaneous speech, noise or dialectal code-switching.
- **Short-clip ASR outlier** (`fleurs_en_us_02`, 4.14 s) shows high WER across all tested engines; under investigation.
- **CPU contention variance.** Chrome capture ranged 5.98–12.69 fps at 1080×1920 depending on unrelated background load; run `frame_bench.py` on an idle machine for a clean baseline.
- **whisper.cpp word timestamps** were not validated in M1 (`--no-timestamps` used); validate `-wt` before treating it as a full fallback.
- **Safe-zone presets** cover reels-like, shorts, TikTok and YouTube subsets; full platform overlays should be visually verified per destination.
- **Idle-machine frame benchmark** remains blocked by an unrelated Remotion render in `My Videos`; all measurements include conservative CPU contention (`m3/results/idle_benchmark_status.md`).
- **M4 real agent host connections are untested.** Protocol-level MCP tests pass for all four agent config contracts; launching each host binary with its generated config is a separate verification step.
- **Single active heavy job per project** across processes by design (16 GB RAM protection).
- **Sampled face detection** (0.5 s default) can miss very fast subject motion; low-light/profile faces fall back to centre crop with a warning.
- **Windows Smart App Control** may block the unsigned virtualenv `python.exe` on some systems; see `m5/M5_REPORT.md` §5 for the verified non-invasive workaround.
- **No native Darija TTS.** The Arabic MSA voice is used best-effort for `ary` with a custom pronunciation dictionary; generated speech is always labelled AI-generated.
- **Voice cloning is consent-gated metadata only.** No cloning synthesis model is bundled; profiles never upload or clone imported media automatically, and third-party/public-figure impersonation is rejected.

---

## M5 creative benchmark (target hardware)

Real-portrait 3 s 1280×720 clip → 1080×1920 final render (`m5/results/benchmark.json`):

| Stage | Wall time | Peak RSS |
| --- | --- | --- |
| YuNet face-aware crop plan (7 samples) | 1.45 s | 124.7 MB |
| render_final 1080×1920 | 12.76 s | 751.2 MB |
| audio master / QA / exports | ≤ 1.5 s each | ≤ 189 MB |

Detection: **6/7 samples**, mean confidence **0.9223**, 0 warnings, identical crop-path SHA256 on re-run; final QA **9/9 assertions pass**, `-13.9 LUFS`, `-11.9 dBTP`, 0 safe-zone violations. Visual evidence: `m5/results/reframe_before_after.jpg`, `m5/results/style_showcase.jpg`, `m5/results/screenshots/05–07-*.png`.

---

## M6 audio intelligence benchmark (target hardware)

5 s deterministic noisy speech (`m6/results/benchmark.json`, ~96% unrelated CPU contention):

| Stage | Wall time | Peak RSS |
| --- | --- | --- |
| FFmpeg denoise light / balanced / strong | 1.52–1.59 s (RTF 0.10) | ≤ 68 MB |
| DeepFilterNet3 balanced (opt-in 25.7 MB) | 2.97 s (RTF 0.38) | 85.8 MB |
| TTS Arabic (Tiny-Voca + CATT) | 2.31 s | 202.6 MB |
| TTS English / French (Kokoro int8) | 11.85 / 9.85 s (first load) | 522.6 MB |

Denoise output matches input loudness within 0.8 LUFS with no clipping and identical SHA256 on repeat; total model + binary disk 304.4 MB. Visual evidence: `m6/results/screenshots/08–10-*.png`; architecture and limitations: `docs/decisions/ADR-010-m6-audio-intelligence.md`, `m6/M6_REPORT.md`.

---

## Cross-agent setup (M4)

One versioned capability manifest (`zkr/capabilities.py`, v1.0.0, **57 capabilities** after M6; 34 at M4) is shared by the CLI, local API and MCP stdio server. Read-only tools (19) are enabled by default; mutating tools (38) require explicit `ZKR_MCP_PERMISSIONS=write`. Destructive operations are never exposed over MCP. Cross-process file locks and job ownership prevent conflicting writes.

Replace `<ZKR_VENV_PYTHON>` with `.venv\Scripts\python.exe` from this repository, or generate a config with `.\.venv\Scripts\python.exe -m zkr adapters generate <agent> --permissions read --output <path>`.

**OpenCode V2** (`opencode.jsonc`):
```jsonc
{ "$schema": "https://opencode.ai/config.json",
  "mcp": { "servers": { "zkr": { "type": "local",
    "command": ["<ZKR_VENV_PYTHON>", "-m", "zkr.mcp"],
    "environment": { "ZKR_MCP_PERMISSIONS": "read" } } } } }
```

**Claude Code** (`.mcp.json`):
```json
{ "mcpServers": { "zkr": { "type": "stdio",
  "command": "<ZKR_VENV_PYTHON>", "args": ["-m", "zkr.mcp"],
  "env": { "ZKR_MCP_PERMISSIONS": "read" } } } }
```

**OpenAI Codex** (`~/.codex/config.toml`):
```toml
[mcp_servers.zkr]
command = "<ZKR_VENV_PYTHON>"
args = ["-m", "zkr.mcp"]
[mcp_servers.zkr.env]
ZKR_MCP_PERMISSIONS = "read"
```

**Gemini CLI** (`.gemini/settings.json`):
```json
{ "mcpServers": { "zkr": { "command": "<ZKR_VENV_PYTHON>",
  "args": ["-m", "zkr.mcp"],
  "env": { "ZKR_MCP_PERMISSIONS": "read" }, "trust": false } } }
```

Capability reference: `.\.venv\Scripts\python.exe -m zkr --json capabilities`, or `GET /api/manifest` on the local API. Full setup, troubleshooting (`E_LOCKED` recovery via `zkr lock status/release`), security model and honest test-status matrix: `m4/adapters/README.md`, `m4/M4_DESIGN.md`, `m4/M4_REPORT.md`.

---

## Licence and third-party attribution

ZKR Studio is original work. It does not contain or derive from the restricted reference project examined in M0, nor any of its fonts, audio, images or copy.

Core dependency policy: MIT, BSD-2/3, Apache-2.0, ISC, Unlicense, MPL-2.0 (file-level) and OFL-1.1 fonts; LGPL/GPL tools only as external processes, never linked or bundled. No copyleft or custom two-tier licence in the core.

Attribution:

- **FFmpeg** — external GPL-enabled build (Gyan), invoked as a subprocess; not redistributed.
- **faster-whisper / CTranslate2 / PyAV / requests** — MIT / MIT / BSD-3-Clause / Apache-2.0.
- **whisper.cpp** and Whisper-derived model weights — MIT (upstream OpenAI Whisper MIT); verify per-weight provenance before public redistribution.
- **MCP Python SDK (`mcp==2.4.1`)** and its transitive dependencies — MIT / BSD / Apache-2.0 / PSF-2.0; recorded in `m1/licences/registry.json`.
- **OpenCV (`opencv-python-headless==5.1.0.95`, Apache-2.0)** and **YuNet ONNX model (MIT, © Shiqi Yu, 232 KB)** — optional CPU face detection.
- **Aref Ruqaa, Cairo, Amiri, Instrument Serif, Space Grotesk** — SIL OFL 1.1 from `google/fonts`, full licence texts in `m1/assets/fonts/`.
- **Ada Lovelace / Marie Curie public-domain portraits** — Wikimedia Commons; real-media face detection fixtures only.
- **IBM Plex Sans Arabic** and **Inter** — SIL Open Font License 1.1, obtained directly from `google/fonts`; full licence texts in `m1/assets/fonts/`.
- **FLEURS** (`google/fleurs`) — CC BY 4.0; test fixtures only.
- **Moroccan Darija ASR Wikipedia** (`anasmoutaoikil/Moroccan-Darija-ASR-Wikipedia`) — CC BY-SA 4.0; test fixture only, attributed to its contributors and cited via `https://anasmtk.dev/posts/darija-forced-alignment/`.

Machine-readable provenance for every dependency and model: `m1/licences/registry.json` and `m1/licences/model_download_manifest.json`.

---

## Contributing and security

- Work on dedicated feature branches with small, meaningful commits and tests before every pull request.
- Architecture changes require an ADR in `docs/decisions/`.
- Never introduce a mandatory paid API, telemetry, network dependency for core processing, or an unlicensed asset. Run the clean-room and licence checks in `m1/tests/test_m1.py`.
- Never modify `My Videos`, the portfolio repository, XAMPP, system Python or other unrelated projects.
- **Security reports:** local services must bind to `127.0.0.1`, require a per-session token and reject path traversal. Do not commit API keys, tokens or private media. Report vulnerabilities privately via GitHub security advisories on this repository rather than public issues.
