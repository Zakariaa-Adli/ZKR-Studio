# ZKR Studio

**Offline-first video production application for Windows 11 — built for Arabic, Darija, French and English.**

ZKR Studio is an original desktop studio for turning talking-head footage into captioned, mastered, ready-to-post vertical video. It runs on ordinary CPU hardware, keeps every file on your machine, and works without an AI agent, an API key or a paid subscription.

| Status | Detail |
| --- | --- |
| M0 — Research | Complete (`ZKR_STUDIO_RESEARCH.md`) |
| M1 — Feasibility spike | Complete, **conditional GO** (`m1/M1_REPORT.md`); 13/13 automated tests passing |
| M2 — Core pipeline MVP | In progress on a separate branch |
| Product UI | Not yet implemented — do not expect a runnable desktop app from this revision |

The default visual language follows the ZAKARIAA brand tokens (`#070A0F` obsidian canvas, `#101622` surfaces, `#38BDF8` sky accent, `#2DD4BF` verified teal, `#F59E0B` warning amber). No logo or restricted asset is invented or bundled.

---

## Vision and product goals

1. **Local-first and offline-capable.** After explicit model download, the complete editing pipeline runs with no network access. No paid API is ever required for core processing.
2. **CPU-first on real hardware.** Designed and benchmarked on an HP EliteBook 845 G8 (Ryzen 5 PRO 5650U, 16 GB RAM, integrated Radeon graphics). Optional GPU acceleration is never a prerequisite.
3. **Provider-agnostic.** The deterministic core works with no AI agent. OpenCode, Claude Code, Codex, Gemini CLI and other agents are optional clients through planned CLI / local API / MCP surfaces.
4. **Stage-gated and resumable.** Every stage has versioned JSON contracts, approval gates, explicit failures and content-hash caching so work can be inspected, undone and resumed.
5. **Clean-room and licence-clean.** Built from specifications, never from restricted source code, fonts, audio or branding. Every dependency and model is recorded in `m1/licences/registry.json`.

---

## Architecture overview

Four surfaces sit above an application core, deterministic domain services and swappable engine adapters. Only adapters touch subprocesses, browsers or models.

```mermaid
flowchart TB
    subgraph Surfaces["Surfaces (M2+)"]
        UI["Dark desktop UI<br/>RTL/LTR · stage gates"]
        CLI["zkr CLI<br/>JSON · stable exit codes"]
        API["Local HTTP API<br/>127.0.0.1 + session token"]
        MCP["MCP stdio server<br/>optional agent bridge"]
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

    Surfaces --> App
    App --> Domain
    Domain --> Adapters
```

**Data flow (M2 target):**

```text
Import -> Probe -> Silence cut plan -> Offline ASR -> Captions (auto + manual edit)
       -> Style & safe zones -> Preview -> Chrome frame render -> Audio cleanup/loudness
       -> Mux + MP4 QA -> final.mp4 + subtitles.srt + transcript.txt
```

Architecture decisions are documented in `docs/decisions/ADR-001…005.md`.

---

## Capability status (verified vs proposed vs experimental)

| Status | Capabilities |
| --- | --- |
| **Verified in M1** | Isolated Python 3.12 runtime; FFmpeg audio cleanup and two-pass `-14 LUFS` loudness master; silence/cut planning; offline faster-whisper and whisper.cpp transcription with measured WER/CER; deterministic Chrome `frame(t)` caption rendering with independently licensed OFL fonts; safe-zone pixel QA; SRT export; end-to-end offline 30 s 1080×1920 chain. |
| **Proposed for M2 MVP** | Project creation/management, media import, versioned contracts and stage runner, timeline/editing foundations, Arabic/Darija-aware caption generation and first-class manual editing, caption styling and safe-zone presets, preview/render, final MP4 quality verification, dark desktop UI, `zkr` CLI. |
| **Proposed later (M4–M7)** | MCP stdio server and cross-agent adapters, expanded original style kit, face-aware reframe, optional DeepFilterNet denoise, CapCut/OTIO export, installer. |
| **Experimental / unresolved** | Darija ASR accuracy (no labelled transcript set yet), `whisper.cpp` word timestamps, background matting / "words behind speaker", semantic shot search, local TTS and voice cloning (Fish Audio optional only, licence review required), local LLM helper. |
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
| Planned shell (M3) | FastAPI + uvicorn on `127.0.0.1` + Chrome app window (ADR-005) | MIT / BSD-3-Clause |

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
.\.venv\Scripts\python.exe -m pytest -q m1\tests\test_m1.py
```

**Current result: 13/13 passed.** The suite verifies runtime compatibility, fixture SHA256 hashes and `ffprobe` metadata, audio loudness and FFmpeg outputs, frame-capture throughput and perceptual determinism, ASR bake-off integrity, offline chain assertions, presence of five ADRs, licence registry completeness, and a clean-room identifier scan.

M2 will add unit tests for project contracts, cut/caption timing, RTL line breaking, safe-zone geometry, undo patches, API/CLI schemas and security (localhost binding, token, path traversal).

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
├── docs/decisions/ADR-001..005.md  # Runtime, ASR, renderer, budget, shell
├── pyproject.toml / uv.lock        # Pinned isolated Python 3.12 environment
└── .gitignore                      # Excludes .venv, models, caches, generated media
```

---

## Roadmap

| Phase | Scope | State |
| --- | --- | --- |
| M0 | Clean-room research, licence and hardware audit | Complete |
| M1 | Runtime, fixtures, ASR, compositor, audio/budget benchmarks, ADRs, GO/NO-GO | Complete (conditional GO) |
| M2 | Core pipeline MVP: projects, import, probe, silence cut, offline ASR, captions + manual editing, styling/safe zones, preview/render, SRT/TXT, final MP4 QA | Next |
| M3 | Dark Windows desktop UI, stage gates, presets, model manager | Planned |
| M4 | Cross-agent CLI / local API / MCP bridge and adapters | Planned |
| M5 | Original style kit, face-aware reframe, lightweight motion | Planned |
| M6 | Optional denoise, local TTS / voice cloning (opt-in only) | Planned |
| M7 | CapCut/OTIO export, packaging and release hardening | Planned |

---

## Known limitations

- **Darija accuracy is unmeasured.** No labelled Darija evaluation set was available in M1; manual correction is mandatory in the design.
- **Clean read-speech bias.** CER 0.000 on Arabic FLEURS does not predict spontaneous speech, noise or dialectal code-switching.
- **Short-clip ASR outlier** (`fleurs_en_us_02`, 4.14 s) shows high WER across all tested engines; under investigation.
- **CPU contention variance.** Chrome capture ranged 5.98–12.69 fps at 1080×1920 depending on unrelated background load; run `frame_bench.py` on an idle machine for a clean baseline.
- **whisper.cpp word timestamps** were not validated in M1 (`--no-timestamps` used); validate `-wt` before treating it as a full fallback.
- **Safe-zone check** in M1 covers a reels-like subset (bottom 20%, sides 8% from 25% height); full platform presets arrive in M2.
- **No full 60 s end-to-end acceptance render** has been executed yet; M2 will run one.
- **No product UI or CLI exists yet** — this revision is research and feasibility evidence only.

---

## Licence and third-party attribution

ZKR Studio is original work. It does not contain or derive from the restricted reference project examined in M0, nor any of its fonts, audio, images or copy.

Core dependency policy: MIT, BSD-2/3, Apache-2.0, ISC, Unlicense, MPL-2.0 (file-level) and OFL-1.1 fonts; LGPL/GPL tools only as external processes, never linked or bundled. No copyleft or custom two-tier licence in the core.

Attribution:

- **FFmpeg** — external GPL-enabled build (Gyan), invoked as a subprocess; not redistributed.
- **faster-whisper / CTranslate2 / PyAV / requests** — MIT / MIT / BSD-3-Clause / Apache-2.0.
- **whisper.cpp** and Whisper-derived model weights — MIT (upstream OpenAI Whisper MIT); verify per-weight provenance before public redistribution.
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
