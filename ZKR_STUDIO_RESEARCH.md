# ZKR Studio — Technical Research Report

| Field | Value |
| --- | --- |
| Document | `ZKR_STUDIO_RESEARCH.md` |
| Version | 0.1 (research baseline) |
| Date | 2026-12-29 |
| Status | Research and documentation only — **no implementation exists yet** |
| Scope | Clean-room technical audit of a reference project, licence analysis, hardware feasibility, and an original architecture / MVP / roadmap proposal for ZKR Studio |
| Target machine | HP EliteBook 845 G8 · Windows 11 Pro · Ryzen 5 PRO 5650U · 16 GB RAM · 256 GB SSD |
| Reference audited | `https://github.com/HibaBenzahra/HibAi-Editing-Studio` at commit `8db1475f3fa6d0a39b18ec3816fffef89c1a7ecd` (2026-11-09, default branch `main`) |
| Research clone | `C:\Users\admin\Documents\ZKR-Studio-research\HibAi-Editing-Studio` (outside every project repo) |
| Working rule | Research only. No pushes, no publishes, no implementation, no changes to `My Videos` or the profile repository. |

### Evidence labels used in this report

| Label | Meaning |
| --- | --- |
| `[V]` | **Verified** — directly observed in reference source code, licence files, repository metadata, or on the target machine during this audit. |
| `[D]` | **Documented claim** — stated in the reference project's documentation, but not reproduced or benchmarked by this audit. |
| `[P]` | **Proposed** — planned capability or design decision for ZKR Studio. Not built yet. |
| `[X]` | **Experimental** — uncertain feasibility, licence, or CPU cost; requires a spike before becoming a commitment. |
| `[PAID]` | **Paid / externally metered / third-party service** — strictly optional in ZKR Studio, never required for core processing. |

---

## 1. Executive summary

1. **The reference is an agent skill, not a standalone application.** `HibAi-Editing-Studio` packages a Claude Code skill (`skills/hibai-studio/`, 413 files, 26.1 MB) whose workflow is driven by an LLM agent reading a 43 KB `SKILL.md` plus 29 Arabic reference documents. The deterministic part is a set of 60 script files (~9,866 lines) with file-based contracts in a per-video work directory. `[V]`
2. **The reference licence forbids reuse.** The wrapper is *source-visible, not open source*: it forbids sharing, redistributing, selling, publishing modified versions, or publishing "a product substantially based on it", and forbids removing its branding. Only the third-party editing engine (`scripts/`, `motion/`, `references/`, `studio/`) is MIT (© 2026 Majed Alzaabi). ZKR Studio must therefore be built from scratch from requirements and specifications — this report deliberately documents behaviour, not code. `[V]`
3. **Bundled asset licensing is only partially documented.** 30 font files are shipped in `motion/fonts/` with 9 OFL licence texts; 12 of the 26 font families are not named in `LICENSES.txt` at all. Three collage photos are documented as public domain (Wikimedia Commons), and the vendored `three.js` has an MIT licence. ZKR Studio will not reuse any of these bundled assets; it will source its own fonts and assets with recorded licences. `[V]`
4. **Windows is supported but second-class in the reference.** macOS-only Swift helpers provide face tracking, hand tracking, person matting and HDR→SDR. Windows/Linux rely on documented fallbacks (OpenCV YuNet, `rembg`, FFmpeg `zscale`+`tonemap`) and the docs state the behind-text cut-out effect is macOS-only. Shell scripts assume bash (`_compat.sh`, `CHROME_PATH` overrides). `[V]`/`[D]`
5. **No paid API is needed for the reference's core pipeline.** Silence cutting, Whisper transcription, captions, layout, browser rendering, SFX synthesis, loudness master, SRT/TXT, safe-zone checks, CapCut export and the local mobile studio all run locally. Paid/external services are confined to: fal.ai generated scenes (`FAL_KEY`), an optional Adobe Enhance Speech connector, CapCut desktop (free but proprietary) for opening exported projects, and the LLM agent's own subscription/token cost. `[V]`/`[D]`
6. **The reference has quality gates but no automated test suite.** Three approval gates, a review page, a safe-zone pixel checker and a contact sheet exist as process/tooling; no `*test*` or `*spec*` files were found outside `node_modules`. The local Studio web server advertises a LAN URL and exposes state-mutating POST endpoints without authentication in the audited handlers. `[V]`
7. **The target laptop can run a CPU-first pipeline, with constraints.** It already has FFmpeg 9.1 (full/GPL build), FFprobe, Node 24.21, npm 11.19, Git 2.53, Chrome, `winget`, and `uv` 0.12.17. The default Python is 3.15.0 (plus a `uv`-managed 3.14.7); no ML packages are installed yet. Many ML wheels lag new Python releases, so ZKR Studio should pin its own Python (recommended 3.12 via `uv`) or prefer standalone native binaries (e.g. `whisper.cpp`, `deep-filter.exe`). Disk headroom is **79.4 GB** on the 256 GB SSD, so model/cache budgets and cleanup are mandatory. `[V]`
8. **ZKR Studio's opportunity is a different product, not a clone.** A Windows-first, dark desktop application with a deterministic, resumable, provider-agnostic core; built-in gates; localhost-only services; an explicit licence register; an optional agent bridge (CLI + local API + MCP) that any agent (OpenCode, Claude Code, Codex, Gemini CLI, …) can use — and that works fully with no agent and no paid service. `[P]`
9. **Recommended next milestone (M1): a five-day feasibility spike** on a clean-room synthetic fixture: pin runtime, benchmark ASR options on Arabic/Darija/French/English, measure browser-compositor frame throughput, verify loudness tooling, and write ADR-001…005. No product code before the spike's exit criteria pass. See §14.

---

## 2. Audit scope, method, and limits

### 2.1 What was inspected

- Repository metadata: GitHub API (stars, forks, licence flag, default branch), git commit, tracked file count (425), directory layout, `.claude-plugin/plugin.json`, marketplace manifest, install notes.
- Root `README.md`, `LICENSE`, `THIRD_PARTY_NOTICES.txt`.
- Skill `SKILL.md` (609 lines) and reference docs including `script-map.md`, `windows.md`, `any-environment.md`, `start.md`, `onboarding.md`, `studio.md`, `cut-styles.md`, `capcut.md`, `gen-scenes.md`, `audio-enhance.md`, `find-shots.md`, `review-page.md`, `remotion.md`, `phone-cloud-playbook.md`.
- Core scripts: `00_setup.sh`, `00_onboard.py`, `00_theme_refs.py`, `01_cut_plan.py`, `02_captions.py`, `02c_denoise.py`, `03_cut_zoom.py`, `_landscape.py`, `04_render_frames.js`, `05_sfx.py`, `06_encode.sh`, `06b_master.sh`, `08_safe_check.js`, `09_srt.py`, `10_script_edit.py`, `11_behind_text.js`, `13_assets.py`, `17_gen_scenes.py`, `22_hook.py`, `25_scopes.py`, `26_find_shots.py`, `35_moves.py`, `38_jaw.py`, `40_capcut.py`, `42_web_assets.py`, `44_layout.py`, `studio/studio.py`, and others listed in Appendix A.
- Composition engine surface: `scripts/compose.REFERENCE.html`, `motion/` (`engine.js`, `moves.js`, `styles.js`, `backgrounds.js`, catalogs), `onboarding/index.html`, `studio/`.
- Licence and asset files: `motion/fonts/LICENSES.txt`, `motion/vendor/three/LICENSE`, `scripts/collage-assets/LICENSES.md`, `package.json`.
- Target-machine environment: CPU, RAM, GPU, OS build, free disk, installed tools (`ffmpeg`, `ffprobe`, Python versions, `uv`, Node, npm, Git, `winget`, browsers), installed Python packages of interest, FFmpeg filters.
- Complementary open-source projects: licence identifiers retrieved via GitHub API on 2026-12-29 (Appendix C).

### 2.2 What was *not* done (and is therefore not claimed)

- The reference pipeline was **not executed**. No timing, quality, accuracy, or cost number in the reference is reproduced here.
- The reference author's claims (e.g. a real cloud/mobile run, a showcase render, rembg speed, token consumption) are labelled `[D]` and are not our test results.
- ZKR Studio has **not** been prototyped. Every ZKR design element is `[P]` or `[X]`.
- No third-party model weights were downloaded or legally analysed beyond their repository licence metadata; model weight licences must be checked individually before use.
- No automated tests, benchmarks, or builds were run for ZKR Studio (none exist yet).

### 2.3 Clean-room rules followed

- The reference clone lives outside every project repository: `C:\Users\admin\Documents\ZKR-Studio-research\HibAi-Editing-Studio`.
- ZKR Studio design is specified from requirements. Reference code, copy, branding, fonts, audio, templates and JSON layouts are **not** copied into ZKR Studio.
- This report describes *what the reference does and how its pipeline is structured*, with file names only as audit evidence.
- `C:\Users\admin\Documents\My Videos` was opened for read-only context (workspace README, brand guidelines, export settings, voice folders). No file in `My Videos` was written during this audit.
- The profile repository `C:\Users\admin\Documents\Zakariaa-Adli` was not modified.

---

## 3. Reference project under audit

### 3.1 Facts

| Item | Value | Label |
| --- | --- | --- |
| Repository | `HibaBenzahra/HibAi-Editing-Studio` | `[V]` |
| Audited commit | `8db1475f3fa6d0a39b18ec3816fffef89c1a7ecd`, 2026-11-09 | `[V]` |
| GitHub metadata at audit | 11 stars, 1 fork, JavaScript, default `main`, licence detected as `NOASSERTION`/Other | `[V]` |
| Tracked files | 425; `skills/hibai-studio/` = 413 files, 26.1 MB | `[V]` |
| Scripts | 60 files: 33 `.py`, 11 `.js`, 8 `.sh`, 4 `.html`, 4 `.swift`; ~9,866 lines | `[V]` |
| Motion engine directory | 303 files, 25.2 MB; `moves.js` 261 KB, `engine.js` 59 KB, `styles.js` 52 KB | `[V]` |
| Motion catalogs | 100 moves in 4 families; 17 styles | `[V]` |
| Fonts | 30 `.ttf`/`.otf` files (26 families) + `fonts.json`; 9 OFL licence texts | `[V]` |
| Node runtime dependency | `puppeteer-core ^25.15.0` only (in skill `package.json`) | `[V]` |
| Python imports used | `numpy` (18 files), `PIL` (13), `scipy` (4), `cv2` (2), `rembg` (2), `torch` (1), `transformers` (1), standard library | `[V]` |
| Swift helpers | `facetrack.swift`, `handpose.swift`, `hdr2sdr.swift`, `personmask.swift` | `[V]` |
| Automated tests | None found (`*test*` / `*spec*` outside `node_modules`) | `[V]` |
| Distribution | Claude Code plugin + skill (`SKILL.md`), install scripts, `VERSION 1.0.0` inside skill; docs describe v2.8+ Windows support and later feature versions | `[V]`/`[D]` |

### 3.2 Licence structure

**Wrapper licence — HibAI Studio License (restrictive).** `[V]` Key terms read verbatim from `LICENSE`:

- "The source is visible so you can install and use it. It is not open source."
- Covers "the HibAI dashboard and branding, the HibAI voice and instructions, and every change and addition made by HibAI".
- Allowed: install/use to edit your own videos (including published, monetised, client work); modify your own installed copy for your own use.
- Not allowed without written permission: share/re-upload/redistribute the software or any part (as plugin, skill, template, or course material); sell/rent/sublicense or offer as a paid service; publish a modified version or a product substantially based on it; remove or change branding/notice.
- Videos made with the software belong to the user.

**Consequence for ZKR Studio:** the wrapper cannot be reused, and a product "substantially based on it" is also forbidden. ZKR Studio therefore treats the whole reference as read-only learning material. Even the MIT-licensed third-party engine is **not** copied, because (a) ZKR Studio must be original, and (b) the MIT portions have been modified and mixed with restrictive wrapper content in the same directory, so provenance per file is not clean.

**Third-party notices.** `[V]`

- Editing engine (`scripts/`, `motion/`, `references/`, `studio/`): MIT, © 2026 Majed Alzaabi, originating from `https://github.com/majedphotos/video-ad-editor`.
- Bundled fonts: pointed to `motion/fonts/LICENSES.txt` ("SIL Open Font License").
- three.js: `motion/vendor/three/LICENSE` (MIT).
- Collage textures: `scripts/collage-assets/LICENSES.md`.

**Bundled font audit.** `[V]` `LICENSES.txt` contains 9 licence texts (Aref Ruqaa, Cairo, IBM Plex Sans Arabic, Inter, Lalezar, Noto Kufi Arabic, Readex Pro, Tajawal, Amiri Quran). Of the 26 font families shipped, **12 are not named in `LICENSES.txt`**: Archivo Black, Bebas Neue, DM Sans, EYEN Ammon, Hail Elastic, Instrument Serif, KO Mission, PCB Salama, Playfair Display, Space Grotesk, YR Speed Arabic, Zain Rounded. Absence of a licence entry does not prove a font is unlawfully licensed, but it means ZKR Studio must not treat the bundle as cleared. We will not redistribute these files.

**Collage assets.** `[V]` `collage-assets/LICENSES.md` documents three public-domain Wikimedia Commons photographs (`bug_note.jpg`, `mcc_bw.jpg`, `cards_bw.jpg`); other logos are expected to be supplied by the user in `<work>/logos/`. We will not reuse these either.

**SFX files.** `[V]` `studio/` contains four short generated WAV files (`tap.wav`, `thud.wav`, `whoosh_down.wav`, `whoosh_up.wav`); their provenance/licence is not documented in the files inspected. ZKR Studio will synthesise or license its own.

### 3.3 Reference workflow (as designed by its author)

`[V]` from `SKILL.md`, `script-map.md`, and script headers.

```mermaid
flowchart TD
    U["User sends a talking-head video"] --> D["Dashboard / presets<br/>onboarding + theme.json"]
    D --> G1{"Gate 1<br/>theme & presets approved"}
    G1 --> A["Analyse: cut plan, transcript, captions,<br/>layout, audio cleanup, optional assets"]
    A --> G2{"Gate 2<br/>script gate: drop / keep / undo sentences"}
    G2 --> S["Storyboard: scenes, styles, moves,<br/>hook card, SFX, safe zones"]
    S --> G3{"Gate 3<br/>storyboard approved"}
    G3 --> R["Render frames -> encode -> master<br/>-> QA -> exports"]
    R --> O["ad-final.mp4, ad-master.mp4,<br/>SRT/TXT, CapCut project, review page"]
```

Characteristics observed in source:

- **Three approval gates** (dashboard/presets → script → storyboard) before final render, per `SKILL.md`. The gates are agent-workflow rules, not enforced by a scheduler in code.
- **Agent-mediated orchestration.** Scripts are small CLI tools with positional arguments and a shared work directory; the agent reads their stdout/JSON and decides the next command. `SKILL.md` documents token-saving rules so the agent reads references selectively. `[D]` The skill reports multi-million-token consumption for a 36 s video.
- **File-based contracts.** State lives in the work directory (`src.mov`, `cut.json`, `a.json`, `fixes.json`, `caps.json`, `theme.json`, `studio.json`, `sfx.json`, `behind.json`, `safe.json`, `shots.json`, `review.json`, `stage.json`, `outro.json`, `profile.json`, `script.txt`, `comments.json`, `vfr/`, `prev/`, `out/`, `ad-final.mp4`, `ad-master.mp4/.srt/.txt`). No database.
- **Browser as the compositor.** A reference HTML page evaluates a pure `draw(t)` function over timeline state (theme + captions + scenes + behind-text + outro), and a Puppeteer script screenshots each frame in Chrome. `[V]`
- **FFmpeg as the media backbone.** Cut/zoom, HDR tone-map, encode (`libx264`), loudness master (`-14 LUFS`), subtitle burn-in, contact sheets, scopes. `[V]` (tools) / `[D]` (exact filter parameters of every shell script were not all re-verified).
- **Local optional ML.** Whisper word timestamps, OpenCV YuNet jaw/face, rembg matting, DeepFilterNet3 denoise, SigLIP2 semantic shot search. `[V]`/`[D]`
- **Optional external services.** fal.ai generated scenes via `FAL_KEY`; Adobe Enhance Speech connector; Wikimedia/Iconify/Simple Icons/Google Fonts fetching; `yt-dlp` downloads; GitHub release update checks. `[V]`

---

## 4. Reference architecture (audited)

### 4.1 Layered view

```mermaid
flowchart TB
    subgraph Agent["Agent layer (optional but assumed)"]
        SK["SKILL.md 43 KB + 29 reference docs"]
        AG["Claude Code / plugin marketplace"]
        PR["Presets & onboarding<br/>~/.hibai-studio/profile.json"]
    end

    subgraph Orch["Orchestration & file contracts (work dir)"]
        WD["src.mov · cut.json · a.json · caps.json<br/>theme.json · studio.json · sfx.json · behind.json<br/>out/ · prev/ · vfr/ · ad-final.mp4"]
    end

    subgraph Engines["Local engines"]
        FF["FFmpeg / FFprobe"]
        WH["OpenAI Whisper CLI<br/>python -m whisper"]
        BR["Chrome + puppeteer-core<br/>compose.REFERENCE.html + motion/*"]
        NU["numpy / scipy / PIL<br/>SFX, scopes, layout"]
        CV["OpenCV YuNet / rembg<br/>DeepFilterNet3 / SigLIP2"]
        SW["macOS Swift helpers<br/>Vision face, hand, matte; HDR"]
    end

    subgraph Ext["Optional external services"]
        FAL["fal.ai image / video [PAID]"]
        ADB["Adobe Enhance Speech [PAID] connector"]
        NET["Wikimedia · Iconify · Simple Icons<br/>Google Fonts · yt-dlp · GitHub"]
    end

    subgraph Out["Deliverables"]
        MP4["ad-final.mp4 / ad-master.mp4"]
        SUB["SRT / TXT"]
        CAP["CapCut project"]
        REV["Review page / share page"]
        WEB["Local Studio server /m"]
    end

    AG --> SK --> WD
    PR --> WD
    WD --> Engines
    CV --> NU
    SW --> CV
    FAL --> WD
    ADB --> FF
    NET --> WD
    Engines --> Out
```

### 4.2 Stage-by-stage inventory

`[V]` script presence and main roles read from script headers/source; details marked `[D]` where behaviour comes only from docs. Platform notes apply to the reference, not to ZKR Studio.

| Step | Reference artefact | Role | Local? | Platform notes |
| --- | --- | --- | --- | --- |
| Setup | `00_setup.sh` | Check/install FFmpeg, Whisper, numpy, OpenCV, yt-dlp, rembg, puppeteer-core, optional `deep-filter` binary, Chrome path detection, update check | Mostly, downloads on first run | Bash; `_compat.sh` for Windows paths/UTF-8; prompts for installs |
| Onboarding | `00_onboard.py` + `onboarding/index.html` | Colour/font/caption/pace choices, presets, profile, `theme.json` generation, contrast calculation (`onacc`) | Yes, local browser page | ~627 lines Python; profile in `~/.hibai-studio` |
| Theme | `00_theme_refs.py` | Extract palette from reference images, enforce 4.5+ text / 3+ UI contrast, write `theme.json` | Yes | PIL/numpy |
| Cut plan | `01_cut_plan.py` | FFmpeg `silencedetect` at `-32 dB`, build kept ranges → `cut.json` | Yes | FFmpeg |
| Denoise | `02c_denoise.py` | DeepFilterNet3 standalone binary (48 kHz) or FFmpeg `afftdn` fallback; speech chain `highpass → acompressor → loudnorm` | Yes, binary downloaded once | `deep-filter.exe` on Windows; extras required |
| Audio enhance | `02b_enhance_audio.sh` | Optional cloud speech enhancement path | No (optional) | Alternative is local DeepFilterNet/FFmpeg `[D]` |
| Transcription & captions | `02_captions.py` | Word timestamps via `python -m whisper` (medium model ~1.4 GB; `--language ar` recommended for Arabic/Darija), caption cards, phrase fixes | Yes (after model download) | Requires PyTorch/Whisper; slow on CPU `[D]` |
| Cut, zoom, reframe | `03_cut_zoom.py` + `_landscape.py` | Apply cuts, zoom/crop, HDR→SDR, landscape face-centred 9:16 crops, `shots.json` | Yes | Swift Vision face track; Windows falls back to centre crop with warning |
| Frame rendering | `04_render_frames.js` | Puppeteer + Chrome screenshots of the HTML compositor at 1080×1920 / 30 fps; font loading; design fingerprint + resume; cache | Yes | Chrome path via `CHROME_PATH`/local installs |
| Remotion path | `04b_remotion.sh` | Alternative composition in Remotion (`remotion/src/Scenes.tsx`) | Yes | ~500 MB install `[D]`; Remotion licence is two-tier (see §7) |
| SFX | `05_sfx.py` | numpy-generated sound effects → `sfx.json` | Yes | — |
| Encode | `06_encode.sh` | Assemble frames/audio, `libx264` output | Yes | FFmpeg |
| Master | `06b_master.sh`, `06c_loudfix.sh` | Loudness master `-14 LUFS`, optional background music with sidechain ducking, loudness fix | Yes | FFmpeg |
| Contact sheet | `07_contact_sheet.sh` | Frame overview for review | Yes | FFmpeg |
| Safe zones | `08_safe_check.js` | Re-render overlay over flat backgrounds and count overlay pixels inside Reels/Shorts/other UI danger zones; `--shot` produces `safe.jpg`; `safe.json` overrides | Yes | Chrome renderer |
| Subtitles | `09_srt.py` | Export SRT / TXT | Yes | — |
| Script edit | `10_script_edit.py` | Show sentences, detect repeated sentences, drop/keep/apply/undo, updates cut/caption/SFX timings | Yes | Last-edit undo |
| Behind-text cut-out | `11_behind_text.js` + `personmask.py/.swift` | Stretch a word behind the speaker using per-frame person mattes; plan/build/drop/off | Yes | **macOS Vision + Swift**; Windows documented unsupported; rembg `personmask.py` fallback exists for cut-out layout generally (`~3 fps` per docs `[D]`) |
| Assets | `13_assets.py`, `13_collage.js`, `13_collage_sfx.py`, `14_backdrop.py` | Wikimedia Commons fetch with licence filter (PD/CC0/CC BY/CC BY-SA) + attribution record; optional rembg cut-out; collage & backdrop styling | Network for fetch; local render | Wikipedia API |
| Generated scenes | `17_gen_scenes.py` | Paid fal.ai image/video generation, cost command, gen frames | No (optional) | `FAL_KEY`; docs list `fal-ai/nano-banana` ≈ $0.04/image, `fal-ai/wan-25-preview` 720p ≈ $0.05/s `[D]` |
| Hook / beat FX | `22_hook.py`, `22b_hook_center.py`, `beat.py`, `23_beatfx_render.js` | Hook card variants; beat detection & beat-synced FX | Yes | Chrome renderer |
| Scopes / analysis | `25_scopes.py`, `32_midframes.py`, `37_env.py` | Waveform/vectorscope/loudness-style analysis, midframe extraction, environment reporting | Yes | numpy/scipy/PIL/FFmpeg |
| Semantic shot finder | `26_find_shots.py` | Natural-language shot search via SigLIP2 embeddings | Yes, heavy | Torch + transformers, ~1.5 GB model `[D]`; CPU/MPS/CUDA `[D]` |
| Hand track | `29_handtrack.py` | Hand pose for effects | Yes | Swift-only (`handpose.swift`) `[V]` |
| Motion | `35_moves.py`, `motion/`, `moves-compose.js`, `motion-kit.js`, `hook-card.js` | 100 moves / 17 styles / engine for browser compositor | Yes | Chrome |
| Face / jaw | `36_facetrack.py`, `38_jaw.py`, `23_headcrop.py` | Face-aware crops, caption placement under jaw, head crop | Yes | Swift Vision primary; OpenCV YuNet fallback on Windows |
| Fonts | `39_fonts.py` | Font mapping/loading helpers | Yes | Bundled fonts |
| CapCut export | `40_capcut.py` | Build CapCut desktop draft: cuts, ProRes 4444 overlays, native text, per-sentence voice clips, per-FX clips, music bed | Yes | Requires CapCut desktop closed; draft path was `~/Movies/capcut-<name>/` in code |
| Review page | `41_review.py` | Local HTML review index from `review.json`; comments and approvals | Yes | Local file; claude.ai Artifact publishing optional `[D]` |
| Web assets | `42_web_assets.py` | Simple Icons / Iconify / CDN fetches | Network | External hosts |
| Storyboard / layout | `43_storyboard.py`, `44_layout.py` | Storyboard artifacts, layout planner | Yes | — |
| Local Studio server | `studio/studio.py` + `studio-mobile.html`, `studio-share.html` | Mobile/browser editor: state, save, render, progress, recut, drop, behind, cutout, undo, broll upload, comments, client share page. Default port 8792; writes `studio.json`, `caps.json`, `theme.json`, `sfx.json` | Local network | Python `http.server`; no auth on handlers; prints LAN URL |

### 4.3 Key design patterns worth learning (without copying code)

1. **Files as the contract between stages** — each stage is independently runnable and inspectable; easy to debug and resume. ZKR will keep this idea but add a formal, versioned schema and a provenance log.
2. **Separate "plan" from "render"** — cut plans, caption cards, layout scenes and theme are plain JSON; rendering is a pure function of them. This enables previews, undo, QA, and agent inspection.
3. **Compositor as deterministic time function** — a browser page that can draw any frame given `t` is a portable way to get typography, Arabic shaping, CSS effects and motion in one stack. ZKR will use a pure `timeline → frame(t)` model with deterministic seeking and a proxy/draft/final ladder.
4. **Human gates at high-leverage points** — after preset choice, after transcript editing, after storyboard; avoids expensive re-renders.
5. **QA as rendered truth** — safe-zone checking uses the same renderer/payload as final output, so the check reflects what viewers see.
6. **Optional capabilities as fallbacks** — local-first paths exist for most features; paid generation and cloud enhancement are explicit opt-ins.

### 4.4 Reference limitations and risks (observed)

| Area | Finding | Label |
| --- | --- | --- |
| Portability | Four macOS-only Swift helpers; behind-text and podcast mode documented macOS-only; Windows needs bash-compatible shell and path/encoding workarounds | `[V]`/`[D]` |
| Testing | No automated test suite; correctness depends on the agent and the user reviewing outputs | `[V]` |
| Security | Studio server binds/listens for LAN access and has no visible authentication or CSRF protection in its handlers; uploaded b-roll accepted via POST body | `[V]` |
| Dependencies | Setup installs unpinned `pip` packages; model downloads from third-party hosts at runtime; Whisper medium ~1.4 GB and no hardware guidance for CPU-only machines | `[V]`/`[D]` |
| Agent dependence | Workflow, gates and invocation knowledge live in prompt documents; without an LLM agent the user must run ~20 scripts manually with undocumented argument orders | `[V]` |
| Determinism | Frame rendering depends on installed browser and system fonts; renderer checks a design fingerprint, but cross-machine parity is not guaranteed | `[V]` |
| Cost transparency | Paid generation exists inside the same pipeline; cost command exists, but nothing structurally prevents a paid call without consent | `[V]` |
| Licence | Wrapper licence forbids derivative products; bundled fonts partially undocumented | `[V]` |
| Scale | Single-user, single-work-dir design; no project registry/database, no concurrency lock, last-edit-only undo in script editing | `[V]` |

---

## 5. Feature analysis

Status legend: **Verified in reference** (`V-ref`) = code/asset observed; **Doc claim** (`D-ref`) = documented only; **Platform** notes are for the reference on Windows 11.

| Capability | Evidence in reference | Status | Windows notes | Paid? |
| --- | --- | --- | --- | --- |
| Silence-based rough cut | `01_cut_plan.py` (`silencedetect -32 dB`) | `V-ref` | Works (FFmpeg) | No |
| Word-level transcription (Arabic/Darija/English/French) | `02_captions.py` invokes Whisper CLI; docs recommend `--language ar` for Darija | `V-ref`/`D-ref` | CPU-only medium model slow; model ~1.4 GB | No |
| Caption cards, line-breaking, phrase fixes | `02_captions.py`, `10_script_edit.py`, `fixes.json` | `V-ref` | Local | No |
| Script gate (drop/keep/dupes/apply/undo) | `10_script_edit.py` | `V-ref` | Updates `cut.json`, `caps.json`, `sfx.json`; single-step undo | No |
| Cut + zoom, HDR→SDR | `03_cut_zoom.py` | `V-ref` | Swift HDR helper macOS-only; FFmpeg `zscale`+`tonemap` fallback if build has `zscale` | No |
| Landscape/podcast reframing to 9:16 | `_landscape.py`, `36_facetrack.py` | `V-ref` | Face-aware via Vision on macOS; centre crop on Windows | No |
| Caption placement under jaw | `38_jaw.py`, `23_headcrop.py`, `26_find_shots.py` | `V-ref` | OpenCV YuNet fallback | No |
| Browser-based deterministic compositor | `compose.REFERENCE.html`, `04_render_frames.js`; 100 moves, 17 styles | `V-ref` | Chrome + puppeteer-core; font load by known install paths | No |
| Render resume/fingerprint cache | `04_render_frames.js` | `V-ref` | Local | No |
| Safe-zone/Reels UI pixel check | `08_safe_check.js` | `V-ref` | Chrome | No |
| SFX synthesis | `05_sfx.py` (numpy) | `V-ref` | Local | No |
| Loudness master, music ducking | `06b_master.sh`, `06c_loudfix.sh` | `V-ref` | FFmpeg | No |
| SRT/TXT export | `09_srt.py` | `V-ref` | Local | No |
| Background cut-out layout | `personmask.py` (rembg) / `personmask.swift` (Vision) | `V-ref`/`D-ref` | rembg on Windows; model ~170 MB; slow on CPU `[D]` | No |
| "Words behind speaker" effect | `11_behind_text.js` | `V-ref`/`D-ref` | Docs: macOS-only (Vision + Swift) | No |
| Hand tracking FX | `29_handtrack.py`, `handpose.swift` | `V-ref` | macOS-only Swift | No |
| Beat-synced FX | `beat.py`, `23_beatfx_render.js`, `beat-fx.js` | `V-ref` | Local | No |
| Hook cards | `22_hook.py`, `22b_hook_center.py`, `hook-card.js` | `V-ref` | Local | No |
| Collage / backdrop | `13_collage.js`, `14_backdrop.py`, public-domain textures | `V-ref` | Local | No |
| Wikimedia asset fetch with licence filter | `13_assets.py` | `V-ref` | Network; records source/licence JSON | No |
| Icon / logo fetch | `42_web_assets.py` | `V-ref` | Network; third-party licences vary by icon set | No |
| Semantic shot search | `26_find_shots.py` (SigLIP2) | `V-ref`/`D-ref` | Optional heavy deps; CPU cost high `[X]` | No |
| Local denoise | `02c_denoise.py`: DeepFilterNet3 binary / `afftdn` | `V-ref` | Binary downloaded from GitHub releases; works on Windows | No |
| Cloud speech enhance | `02b_enhance_audio.sh`, `audio-enhance.md` | `D-ref` | Optional connector; local fallback exists | `[PAID]` optional |
| Generated image/video scenes | `17_gen_scenes.py` → fal.ai (`FAL_KEY`) | `V-ref`/`D-ref` | Network; API key; per-call cost; docs price $0.04/image, $0.05/s video | `[PAID]` optional |
| CapCut desktop project export | `40_capcut.py` | `V-ref`/`D-ref` | Requires CapCut desktop; ProRes 4444 overlays; draft path hard-coded to home/Movies in parts | CapCut app free (proprietary) |
| Review page & comments | `41_review.py`, `review-page.md` | `V-ref`/`D-ref` | Local HTML; Artifact publish optional | No |
| Local mobile studio + share page | `studio/studio.py` | `V-ref` | LAN server, no auth | No |
| Onboarding dashboard & presets | `00_onboard.py`, `onboarding/index.html` | `V-ref` | Local browser | No |
| Remotion alternative renderer | `04b_remotion.sh`, `remotion.md` | `V-ref`/`D-ref` | Extra ~500 MB; Remotion licence two-tier | Licence-dependent |
| Claude plugin packaging | `.claude-plugin/plugin.json`, marketplace | `V-ref` | Agent-specific | No |
| Any-agent compatibility | — | Absent (Claude-only workflow docs) | — | — |
| Standalone desktop UI | — | Absent (browser pages + CLI only) | — | — |
| Automated tests | — | Absent | — | — |
| Built-in paid-call consent | — | Absent (cost command only) | — | — |

**Other findings**

- The reference is explicitly scoped to **talking videos**, not podcasts, montages or explainers without a person (`SKILL.md` description). `[V]`
- Reference UI and docs are Arabic-first (RTL), which is relevant to the target audience but is also part of the protected branding/voice — ZKR Studio must write its own copy and UI.
- Motion catalog counts: `motion/moves/catalog.json` declares **100 moves / 4 families**; `motion/styles/catalog.json` declares **17 styles**. `[V]`

---

## 6. Target environment and hardware feasibility

### 6.1 Verified machine snapshot (2026-12-29)

| Item | Observed | Label |
| --- | --- | --- |
| Device | HP EliteBook 845 G8 Notebook PC | `[V]` |
| OS | Microsoft Windows 11 Pro, version 10.0.26200, 64-bit | `[V]` |
| CPU | AMD Ryzen 5 PRO 5650U, 6 cores / 12 logical processors | `[V]` |
| RAM | 15.3 GB usable | `[V]` |
| GPU | AMD Radeon integrated graphics; reported adapter RAM 512 MB; driver 31.0.21925.1001 | `[V]` |
| Disk | C: 157.9 GB used, **79.4 GB free** (~237 GB volume) | `[V]` |
| FFmpeg / FFprobe | 9.1-full_build (Gyan), gcc 16.2.0, configured `--enable-gpl --enable-version3`; verified filters: `afftdn`, `ebur128`, `loudnorm`, `sidechaincompress`, `silencedetect`, `ass`, `subtitles`, `tonemap`, `zscale`; verified encoders: `libx264`, `prores_ks` | `[V]` |
| Node / npm | v24.21.0 / 11.19.0 | `[V]` |
| Python | Default 3.15.0 (`py -0p`); uv-managed CPython 3.14.7; `uv` 0.12.17 | `[V]` |
| Git / winget | git 2.53.0.windows.2; winget available | `[V]` |
| Browser | Chrome at `C:\Program Files\Google\Chrome\Application\chrome.exe`; Edge not found at common paths | `[V]` |
| Python ML packages | `whisper`, `faster_whisper`, `ctranslate2`, `torch`, `cv2`, `mediapipe`, `numpy`, `scipy`, `rembg`, `onnxruntime`, `transformers`, `fastapi`, `uvicorn`, `pydantic`, `mcp`: **not installed**; `PIL` present | `[V]` |
| Existing video workspace | `C:\Users\admin\Documents\My Videos` with Remotion 4.0.551, HyperFrames 0.10.70, GSAP 3.15.0, React 19.3.1, TypeScript ^5.9.0, Chrome Headless Shell 158.x, local Qwen3-TTS voice engine and voice-cloning scripts. **Not modified by this work.** | `[V]` |
| Existing brand tokens (read from `My Videos/documentation/BRAND_GUIDELINES.md`) | `bg #070A0F`, `surface #101622`, `surfaceElevated #161F30`, `ink #F8FAFC`, `muted #94A3B8`, `accent #38BDF8`, `teal #2DD4BF`, `warm #F59E0B`; ZAKARIAA logo/watermark rules | `[V]` |

### 6.2 Constraints and implications

1. **No CUDA.** The integrated Radeon GPU is not a dependable CUDA target. ZKR Studio must be CPU-first; GPU acceleration (DirectML/ONNX Runtime DirectML, Vulkan in whisper.cpp, or a future discrete GPU) is an optional accelerator, never a requirement. `[P]`
2. **16 GB RAM.** Running an LLM agent, a Whisper model, a browser with many tabs, and FFmpeg concurrently can exhaust memory. ZKR Studio should run one heavy stage at a time, use small/batched models, reserve a memory budget per stage, and expose limits (e.g. max 2 render tabs). `[P]`
3. **79.4 GB free disk.** Models (Whisper ~0.15–1.5 GB, rembg ~0.17 GB, SigLIP2 ~1.5 GB), Python environments (PyTorch CPU wheels can be several GB), frame caches (thousands of PNG/JPEG frames), rendered drafts and ProRes exports (CapCut overlays are very large) can add up quickly. Requirements: a single managed cache root, content-hash reuse, automatic temp cleanup, storage usage display, and preflight disk check (e.g. refuse final render if < 5 GB free). `[P]`
4. **Python 3.15 is bleeding-edge.** `uv` can install and pin an older interpreter (3.12 recommended for ML wheel coverage) in a project-local environment. ZKR Studio should **never depend on the system Python**; it should ship/pin its runtime via `uv` or use standalone native binaries for heavy components. `[P]`
5. **Chrome is present.** A browser compositor is viable now; headless capture via Chrome DevTools Protocol is the lowest-friction render path on this machine. Edge/WebView2 could be supported later as a shell/runtime (Windows 11 includes WebView2), but should be verified in M1. `[P]`/`[X]`
6. **FFmpeg is GPL-configured.** Using the installed Gyan full build as an external process is fine for local use. If ZKR Studio ever distributes binaries, it must either ship an LGPL build or comply with GPL obligations; this is a packaging decision for later. `[P]`
7. **Existing `My Videos` workspace overlaps in purpose.** It already contains Remotion/HyperFrames, TTS and voice cloning. ZKR Studio must not mutate it. Integration options (read-only brand/asset import, launching HyperFrames/Remotion as optional external renderers) are deferred to the roadmap and require explicit user approval. `[P]`

### 6.3 Stage resource profile (to be measured in M1)

The values below are **engineering estimates to validate**, not measurements.

| Stage | Dominant resource | Expected behaviour on target laptop | Mitigation / fallback |
| --- | --- | --- | --- |
| Probe / cut plan | FFmpeg decode, CPU | Faster than real-time; low RAM | none needed |
| Transcription | CPU, RAM, model disk | Largest early bottleneck. Whisper medium CPU is slow; faster-whisper small/medium int8 or whisper.cpp quantised models likely several× faster. Arabic/Darija accuracy must be evaluated, not assumed. | Model picker per language; VAD to skip silence; optional GPU later |
| Denoise | CPU | `afftdn` is immediate; DeepFilterNet binary is near real-time | Default `afftdn`, opt-in DeepFilterNet |
| Frame capture | CPU + Chrome RAM | 1080×1920×30 fps = 1,800 frames/min of output. Capture overhead dominates. | Proxy/draft resolutions; frame cache; capped tabs; FFmpeg/ASS lite renderer fallback |
| Encode | CPU (libx264) | Hardware has no guaranteed NVENC/QSV; use `veryfast`/`faster` draft and `medium` final | Presets; CRF ladder |
| Loudness | FFmpeg, seconds | Two-pass loudnorm is fast | — |
| CapCut export | Disk + CPU | ProRes 4444 overlays are large and slow to encode | Optional feature; warn on disk usage `[X]` |
| SigLIP2 search | RAM + disk + CPU | Heavy, optional | Defer; use keyword/metadata search for MVP `[X]` |

---

## 7. Licence audit and policy

### 7.1 Reference licence summary

| Component | Licence | Can ZKR Studio reuse? | Label |
| --- | --- | --- | --- |
| HibAI wrapper (dashboard, branding, voice/instructions, additions) | HibAI Studio License (source-visible; no redistribution; no derivative products) | **No** | `[V]` |
| Third-party engine (`scripts/`, `motion/`, `references/`, `studio/`) | MIT (© 2026 Majed Alzaabi) | **Not copied** by ZKR policy (original work only; avoid mixed-provenance files) | `[V]` |
| Bundled fonts (14 families with OFL texts; 12 families without named licence text) | OFL / undocumented | **No** — acquire independently from upstream | `[V]` |
| `three.js` | MIT | Not copied; may be installed independently via npm if needed | `[V]` |
| Collage photos (3) | Public domain (per repo documentation) | Not copied | `[V]` |
| SFX WAVs in `studio/` | Undocumented | Not copied; generate our own | `[V]` |

### 7.2 Complementary open-source candidates (licence IDs verified via GitHub API on 2026-12-29)

Licence IDs below are repository-level metadata. **Model weights and bundled assets are separate** and must be verified individually before distribution.

| Area | Project | Licence (repo) | Notes for ZKR |
| --- | --- | --- | --- |
| Media | FFmpeg | LGPL/GPL depending on build (`NOASSERTION`) | External process; installed build is GPL. Packaging decision if redistributing. |
| Media | ffprobe | same | — |
| ASR | openai/whisper | MIT | Reference uses CLI; CPU-only with PyTorch. Model sizes up to ~1.5 GB. |
| ASR | SYSTRAN/faster-whisper | MIT | CTranslate2 backend, int8 CPU-friendly candidate. Check model weight cards. |
| ASR | OpenNMT/CTranslate2 | MIT | Inference backend. |
| ASR | ggml-org/whisper.cpp | MIT | Native binary candidate; avoids Python ML stack; quantised models. |
| ASR | m-bain/whisperX | BSD-2-Clause | Alignment/diarisation pipeline; more deps. |
| VAD | snakers4/silero-vad | MIT | Skip silence; check model card. |
| Audio | Rikorose/DeepFilterNet | Apache-2.0 OR MIT (dual) | `deep-filter` release binary used by reference; check checkpoint licence file. |
| Video | WyattBlue/auto-editor | Unlicense | Reference for silence-cut ideas; we write our own planner. |
| Vision | opencv/opencv | Apache-2.0 | Face/landmark fallback. |
| Vision | opencv/opencv_zoo | Apache-2.0 | YuNet model host; check model licence. |
| Vision | google-ai-edge/mediapipe | Apache-2.0 | Face/hand landmarks alternative; Python wheel availability on Windows must be tested. |
| Matting | danielgatis/rembg | MIT | Model weights vary by model (u2net, isnet, …) — verify each. |
| Renderer | puppeteer/puppeteer (`puppeteer-core`) | Apache-2.0 | Drives installed Chrome; no bundled browser in core package. |
| Renderer | microsoft/playwright | Apache-2.0 | Alternative automation; bundles its own browser only in full package. |
| Renderer | remotion-dev/remotion | Two-tier custom licence | Free for individuals and small for-profit organisations; larger companies need a licence. **Not open source.** Do not make it a core dependency without a licence decision. |
| Renderer | heygen-com/hyperframes | Apache-2.0 | Already installed in `My Videos` (0.10.70); could be an optional external renderer, subject to CLI terms review. |
| Renderer | OpenCut-app/OpenCut | MIT | Reference only; not needed for MVP. |
| Renderer | motion-canvas/motion-canvas, redotvideo/revideo | MIT | Reference only. |
| Timeline | AcademySoftwareFoundation/OpenTimelineIO | Apache-2.0 | Future interchange export (EDL/OTIO). |
| Timeline | mltframework/mlt | LGPL-2.1 | Reference only. |
| Timeline | mltframework/shotcut | GPL-3.0 | Do not embed in a permissive core. |
| Timeline | mifi/lossless-cut | GPL-2.0 | Avoid embedding. |
| Timeline | Zulko/moviepy | MIT | Optional scripting; FFmpeg invocation is enough for core. |
| Desktop shell | tauri-apps/tauri | Apache-2.0 (or MIT) | Candidate native desktop shell; Rust toolchain cost on Windows. |
| Desktop shell | electron/electron | MIT | Candidate shell; larger footprint. |
| Desktop shell | r0x0r/pywebview | BSD-3-Clause | Candidate lightweight Python desktop shell using WebView2. |
| Backend | fastapi/fastapi | MIT | Candidate local API framework. |
| Backend | encode/uvicorn | BSD-3-Clause | ASGI server. |
| Backend | pydantic/pydantic | MIT | Schema validation. |
| Agent bridge | modelcontextprotocol/python-sdk | MIT | Cross-agent MCP stdio server. |
| Local LLM | ollama/ollama, ggml-org/llama.cpp | MIT | Optional experimental local reasoning; not MVP. |
| Voice (optional) | SWivid/F5-TTS | MIT | Code MIT; check checkpoint/model card before any use. Heavy on CPU. |
| Voice (optional) | resemble-ai/chatterbox | MIT | Code MIT; verify weights/terms; heavy on CPU. |
| Voice (optional) | FunAudioLLM/CosyVoice | Apache-2.0 | Verify weights/terms; heavy on CPU. |
| Voice (optional) | index-tts/index-tts | `NOASSERTION` | Licence unclear from API — avoid until reviewed. |
| Voice (optional) | fishaudio/fish-speech | Fish Audio Community License; S2-Pro weights under Fish Audio Research License | **Optional only**, licence review required; not core. User rule: Fish Audio cloning is optional only. |
| Voice (optional) | hexgrad/kokoro / thewh1teagle/kokoro-onnx | Apache-2.0 / MIT | Lightweight local TTS candidates; verify voice pack licences. |
| Voice (optional) | rhasspy/piper (MIT, archived) / OHF-Voice/piper1-gpl (GPL-3.0) | MIT / GPL-3.0 | Be careful with the GPL successor. |
| Voice (optional) | coqui-ai/TTS | MPL-2.0 | Heavy; mostly dormant. |
| Voice (optional) | rany2/edge-tts | `NOASSERTION` | Calls Microsoft's online service; terms/ToS risk → not core `[PAID]`/online. |
| Voice (optional) | pyannote/pyannote-audio | MIT | Gated model terms; speaker diarisation only if needed later. |
| Downloaders | yt-dlp/yt-dlp | Unlicense | Optional user-initiated fetch; respect platform ToS. |
| Datasets/assets | Wikimedia Commons API | Per-file licences | Assets must carry licence metadata and attribution in the project. |

### 7.3 ZKR Studio licence policy (proposed)

1. **Core runtime allowlist:** MIT, BSD-2/3, Apache-2.0, ISC, Unlicense, MPL-2.0 (file-level), LGPL only for external tools invoked as processes (FFmpeg). **No GPL/AGPL** code linked or bundled in core; GPL tools may be documented as optional external installs only.
2. **Two-tier/custom licences** (e.g. Remotion) are excluded from the core unless a written decision approves them. `[P]`
3. **Every dependency and model** is recorded in `licences/registry.json`: name, version/commit, licence SPDX, source URL, usage mode (linked, subprocess, model), attribution text, verified date. Generated into `THIRD_PARTY_NOTICES` at build time.
4. **No model download without consent.** On first use, show name, size, licence link, and destination; store checksum; keep a per-model record.
5. **No asset reuse from reference.** Fonts are acquired from their own upstream projects with licence files (OFL candidates for ZKR: Inter, IBM Plex Sans Arabic, Cairo, Tajawal, Readex Pro, Noto Kufi Arabic, etc. — we can fetch these directly from Google Fonts/GitHub with OFL texts, independent of the reference bundle). SFX are synthesised by us.
6. **Paid-service isolation:** every metered provider is a plugin implementing a capability interface; it must declare cost model, require explicit consent per project/job, log estimated and actual cost, and be absent-able (core works with it uninstalled).
7. **Clean-room log:** each ZKR module lists "requirements source" (this report / user story / ADR) and never references reference-repo source files as implementation inputs.

---

## 8. Capability classification for ZKR Studio

### 8.1 Verified facts about the reference (not ZKR capabilities)

`[V]` The reference source verifies: FFmpeg silence cutting, Whisper CLI word timestamps, script-edit cut list updates, caption/card data structures, landscape crop planning, HDR fallback paths, browser frame renderer with resume fingerprint, numpy SFX generation, loudness master scripts, safe-zone pixel checking, SRT/TXT export, onboarding/presets page, local Studio server routes, CapCut draft builder, bundled motion engine counts (100 moves / 17 styles / 30 fonts), external hosts and `FAL_KEY` usage, macOS Swift helpers, licence terms in §3.2, absence of a test suite.

### 8.2 ZKR capability matrix

| Capability | Classification | Rationale / notes |
| --- | --- | --- |
| Project folder + versioned JSON contracts + provenance log | `[P]` MVP | Foundation for resumability, undo, QA, agent safety |
| Deterministic stage runner with checkpoints and resume | `[P]` MVP | One heavy stage at a time; content-hash reuse |
| FFmpeg-based ingest, probe, proxy, cut, encode | `[P]` MVP | FFmpeg 9.1 already installed |
| Silence/VAD-driven rough cut plan | `[P]` MVP | Energy/VAD first; Silero VAD `[X]` later if needed |
| Local transcription (Arabic MSA/Darija, French, English) | `[P]` MVP | Bake-off between whisper.cpp and faster-whisper in M1; quality on Darija measured |
| Caption builder: RTL/LTR shaping, line breaking, word timing, 2–3 original styles | `[P]` MVP | Must validate with Arabic/French mixed text |
| Safe-zone checker (Reels/Shorts/TikTok/YouTube presets) | `[P]` MVP | Pixel check against rendered frames |
| Audio cleanup (FFmpeg highpass/compressor/`afftdn`) + loudness master `-14 LUFS` + music ducking | `[P]` MVP | Verify integrated loudness/true peak with `ebur128` |
| SRT/TXT export | `[P]` MVP | — |
| Local desktop UI (dark, Windows 11) with stage gates | `[P]` MVP/v0.2 | Shell decision in M1 (pywebview vs Tauri vs browser app + local server) |
| CLI (`zkr`) with JSON output, idempotent commands | `[P]` MVP | Automation and agent surface |
| Local HTTP API bound to `127.0.0.1` with session token | `[P]` MVP | UI ↔ core boundary |
| MCP stdio server + agent adapters (OpenCode, Claude Code, Codex, Gemini CLI) | `[P]` v0.2 | Same validated commands for every agent; no agent-specific logic |
| Original style/theme system + presets | `[P]` v0.2 | Brand tokens from ZAKARIAA brand guidelines as the default starter |
| Browser compositor renderer (Chrome, deterministic `frame(t)`) | `[P]` v0.2 after spike | Proxy → draft → final; frame cache; capped tabs |
| Auto-reframe (centre → face-aware crop) | `[P]` v0.2 | Centre crop MVP; face detection later (`[X]` MediaPipe/OpenCV) |
| Optional DeepFilterNet denoise | `[P]`/`[X]` | Binary from GitHub releases; verify model licence; FFmpeg fallback default |
| Hook card / title cards / beat FX / lightweight motion | `[P]` later | Original motion library; build gradually |
| Background cut-out / "words behind speaker" | `[X]` later | CPU matting slow; macOS Vision not available; evaluate ONNX matting on CPU only after benchmark |
| CapCut draft export | `[P]` later | Requires reverse-engineering/validating draft schema against installed CapCut; `[X]` on Windows versioning |
| Timeline interchange export (OTIO/EDL/XML) | `[X]` later | Lower risk than CapCut internals |
| Semantic shot search (SigLIP2) | `[X]` later | Heavy on CPU; revisit when background/optional feature system exists |
| Local TTS and voice cloning | `[X]` optional | User rule: Fish Audio cloning optional only. Evaluate lightweight local TTS in later milestone; no paid API mandatory |
| Optional generated scenes (fal.ai, local image/video models) | `[PAID]` optional | Capability plugin, explicit consent, cost estimate, disabled by default |
| Optional Adobe Enhance Speech / cloud providers | `[PAID]` optional | Never required; local fallback always present |
| Local LLM agent helper (Ollama/llama.cpp) | `[X]` optional | Never required; deterministic rules + templates cover the no-agent path |
| Auto-update | `[P]` later | Manual download only unless user enables; no telemetry |

### 8.3 Paid / external services register

| Service | What it does | Trigger in reference | Required by ZKR core? | ZKR handling |
| --- | --- | --- | --- | --- |
| fal.ai (`fal-ai/nano-banana`, `fal-ai/wan-25-preview`) | Generated images / video scenes | `FAL_KEY` + `17_gen_scenes.py` | **No** | Optional plugin; estimate shown before call; no calls in offline mode |
| Adobe Enhance Speech | Cloud speech enhancement | Optional connector in reference docs | **No** | Not integrated in MVP; later optional plugin only |
| CapCut desktop | Opens exported project for manual editing | `40_capcut.py` | **No** | Optional later; the MP4/SRT path is complete without it |
| Claude / Codex / other agent subscriptions | Planning, natural-language editing drive | Reference requires a Claude skill | **No** | Agents are optional clients of ZKR's CLI/API/MCP |
| Fish Audio (API or local weights) | Voice cloning | User optional requirement | **No** | Opt-in optional adapter in later milestone; licence review first |
| Stock/icon/font/model CDNs | Assets and models | Setup and asset scripts | **No** (models downloaded by explicit setup) | ZKR-managed downloads with checksum, licence record, offline cache |
| Remotion | Alternative programmatic renderer | `04b_remotion.sh` | **No** | Not a core dependency |

---

## 9. ZKR Studio: product definition and architecture (proposed)

### 9.1 Product requirements distilled

- **Platform:** Windows 11 desktop application, dark UI, ZKR branding, Arabic-first with RTL support, English/French UI strings eventually.
- **Hardware:** HP EliteBook 845 G8 CPU-first; optional GPU acceleration; 16 GB RAM; 256 GB SSD.
- **Workflow:** staged processing with explicit gates (ingest → analyse → script/captions → visuals → render/export), each stage inspectable and resumable.
- **No mandatory AI:** core editing works with no AI agent and no LLM provider; agent integration is an optional bridge.
- **Cross-agent:** OpenCode, Claude Code, Codex, Gemini CLI, etc. access the same capabilities via CLI/API/MCP and validated JSON.
- **Providers optional:** no paid API required; local models only by default; paid providers opt-in with cost consent.
- **Isolation:** `C:\Users\admin\Documents\My Videos` is never modified. Projects live under a ZKR Studio workspace root chosen by the user.
- **Originality:** new architecture, contracts, UI, copy, rendering templates, styles, fonts, audio.
- **Research-first:** every milestone starts with evidence; claims carry labels; tests are part of definition of done.

### 9.2 System architecture

```mermaid
flowchart TB
    subgraph Surfaces["4. Surfaces"]
        UI["ZKR Studio desktop UI<br/>dark · RTL/LTR · stage gates"]
        CLI["zkr CLI<br/>JSON output · exit codes"]
        API["Local HTTP API<br/>127.0.0.1 + token"]
        MCP["MCP stdio server"]
        ADP["Agent adapters<br/>AGENTS.md · skills · plugin"]
    end

    subgraph App["1. Application core"]
        ORC["Pipeline orchestrator<br/>stage graph · jobs · locks"]
        PRJ["Project service<br/>projects · presets · undo"]
        GAT["Gate & approval service"]
        REG["Provider registry<br/>capabilities · consent · cost"]
        MOD["Model & licence manager"]
    end

    subgraph Domain["2. Domain services (pure / deterministic)"]
        CUT["Cut planner"]
        ASR["Transcription<br/>& alignment"]
        CAP["Caption engine<br/>RTL · line break · timing"]
        LAY["Layout & reframe planner"]
        STY["Theme & style tokens"]
        TL["Timeline model<br/>frame(t)"]
        AUD["Audio graph<br/>cleanup · mix · loudness"]
        QA["QA suite<br/>safe zones · levels · probes"]
        EXP["Exporters<br/>MP4 · SRT/TXT · timeline"]
    end

    subgraph Adapters["3. Engine adapters"]
        FFA["FFmpeg / FFprobe"]
        ASRA["whisper.cpp or faster-whisper"]
        BRW["Chrome renderer<br/>proxy · draft · final"]
        CVA["OpenCV / MediaPipe<br/>optional face"]
        DNA["deep-filter or ffmpeg denoise"]
        GEN["Optional providers<br/>fal.ai · TTS · voice"]
        FS["Project store<br/>files + SQLite catalog"]
    end

    Surfaces --> App
    App --> Domain
    Domain --> Adapters
    ADP --> CLI
    ADP --> MCP
    GEN -.->|network + consent| REG
```

### 9.3 Layer responsibilities

| Layer | Components | Responsibilities | Non-responsibilities |
| --- | --- | --- | --- |
| Surfaces | Desktop UI, CLI, local API, MCP server, agent adapters | Collect intent, show state/errors/costs, call validated application services | No media processing, no direct file mutation of project state, no provider-specific prompt logic |
| Application core | Orchestrator, project service, gates, provider registry, model manager | Stage graph, job queue, single-writer lock per project, checkpoints/resume, undo stack, schema migrations, consent gate, licence registry | No encoding/decoding, no rendering math |
| Domain services | Planners, caption engine, timeline model, audio graph, QA, exporters | Pure functions over JSON + media metadata; deterministic outputs; unit-testable | No direct subprocess calls or network I/O (adapters do that) |
| Engine adapters | FFmpeg, ASR, browser, CV, denoise, optional providers | Execute commands/models, return structured results and artifact hashes; enforce timeouts/output capture | No product decisions |
| Storage | Project folder + optional SQLite catalog | Durable artifacts, event log, cache index, schema version | No hidden global state outside declared roots |

### 9.4 Proposed project data contracts (original design)

```text
<project>/
  project.json                 # id, schemaVersion, name, aspect, language, status
  source.json                  # input media references + hashes (never modified)
  analysis/
    probe.json                 # stream/format metadata from ffprobe
    transcript.json            # words/segments + ASR model id, language, confidence
    silence.json               # VAD/energy windows
  edit/
    cut-plan.json              # kept ranges, removed ranges + reasons
    reframe.json               # per-shot crop/zoom keyframes (optional)
    captions.json              # cards: lines, words, timings, style ref
  design/
    theme.json                 # tokens, typography, safe-zone preset, font licence refs
    timeline.json              # deterministic scene/layer tree evaluated as frame(t)
  audio/
    plan.json                  # sources, gain, ducking, denoise mode
    report.json                # integrated loudness, true peak, LRA
  gates/
    gate-1.json, gate-2.json, gate-3.json   # decision, editor, timestamp, diff hash
  render/
    manifest.json              # inputs hash, engine version, frame ranges, outputs
  provenance.jsonl             # append-only event log incl. provider calls + costs
  exports/
    final.mp4, master.mp4, subtitles.srt, transcript.txt
  cache/                       # content-hash frames, proxies, model refs (cleanable)
```

Design notes:

- Contracts are versioned (`schemaVersion`) with forward migrations and JSON Schema validation at every boundary (UI, CLI, API, MCP).
- Every stage records input/output hashes; resuming skips stages whose inputs and settings are unchanged.
- Undo is an explicit stack of patches to JSON documents plus artifact invalidation, not just "last edit".
- Approval gates store the hash of the document being approved; any later edit invalidates the gate until re-approved.
- Project folders are portable and self-describing; the SQLite catalog only indexes projects for the home screen and is rebuildable.

### 9.5 Processing pipeline (stage state machine)

```mermaid
stateDiagram-v2
    [*] --> Ingest
    Ingest --> Analyse: probe + normalize + proxy
    Analyse --> Gate1: cut plan + transcript + caption draft
    Gate1 --> Editing: approve theme/settings
    Editing --> Gate2: script & caption edits
    Gate2 --> Design: approve script
    Design --> Gate3: scenes + styles + audio plan
    Gate3 --> Render: approve storyboard
    Render --> QA: frames + encode + master
    QA --> Export: pass
    QA --> Editing: fail (user revisits)
    Export --> [*]
```

Stage policy (proposed):

- **Draft-first:** proxy previews at 360×640/540×960, draft render at 720×1280, final only after Gate 3.
- **One heavy stage at a time**, with explicit resource budgets and cancellation.
- **Resumable:** frame cache keyed by `(timelineHash, frameIndex, resolution, rendererVersion)`.
- **Explicit failure objects:** every stage returns structured errors (missing model, ffmpeg missing filter, insufficient disk, etc.) with remedies.
- **Offline mode:** after model/asset install, all processing works without network. Network calls are always visible in the provenance log.

### 9.6 Rendering architecture

Two render paths are proposed, selected by capability and style:

1. **Compositor renderer (primary for styled content).** A deterministic HTML/CSS/JS scene where `frame(t)` is a pure function of the timeline JSON; Chrome headless is driven via CDP (`Page.captureScreenshot` or canvas `toDataURL`) by a worker pool (1–3 tabs depending on memory). Fonts are loaded from content-hashed local files registered in `theme.json`; no web fonts at render time. Animations are seekable (time is passed in; no wall-clock CSS animations, no timers). Frame cache + resume are built in. Preview and final share the engine, differing only in resolution/quality.
2. **FFmpeg fast renderer (lite path / fallback).** For simple caption styles and basic crops, render with FFmpeg + ASS subtitle file and overlay filters directly. Faster on CPU, fewer dependencies, lower visual ceiling. Useful if M1 shows the browser renderer is too slow or unstable on the target.

Optional later: external renderer adapters for HyperFrames or Remotion, off by default, documented licence terms, invoked in a project copy.

Stage cost controls: JPEG for intermediate frames unless alpha is needed; PNG only where transparency is required; hardware-agnostic `libx264` with `veryfast` draft/`medium` final; audio AAC 48 kHz; final container MP4 with faststart.

### 9.7 Audio architecture

- **Chain (default):** decode to 48 kHz PCM → high-pass 80 Hz → gentle compression → FFmpeg `afftdn` (or optional DeepFilterNet) → two-pass `loudnorm` to `-14 LUFS` (true peak ceiling configurable, default -1.0 dBTP) → AAC 192 kbps.
- **Music ducking:** sidechaincompress or volume automation driven by speech activity; never alters the voice master.
- **Verification:** integrated loudness, true peak and loudness range measured with FFmpeg `ebur128` and stored in `audio/report.json`; mismatch beyond tolerance fails QA.
- **Voice cloning / TTS:** optional provider capability in a later milestone, explicitly requested per project, never assumed. Fish Audio remains optional only per the product constraints.

### 9.8 AI and provider architecture

- **Capability interfaces** (proposed names): `Transcriber`, `TextRefiner`, `HookSuggester`, `ImageGenerator`, `VideoGenerator`, `VoiceSynthesizer`, `VoiceCloner`, `Denoiser`.
- Each capability registry entry declares: `kind` (local/model/service), `available()`, `estimatedCost(job)`, `consentRequired`, `licenceRef`, `offlineCapable`.
- **No AI agent required:** all decisions needed for the default pipeline (silence thresholds, caption chunking, safe-zone snap, layout defaults, export presets) are deterministic rules and defaults, all editable in the UI.
- **Optional agents:** connect via CLI, local API, or MCP. Agents receive validated state summaries and call commands such as `project.open`, `analyse.run`, `cut.apply`, `caption.update`, `design.setTheme`, `render.draft`, `qa.run`, `export.final`. They cannot bypass gates or paid-call consent.
- **Optional text LLM providers** (experimental): user-supplied keys (OpenAI/Anthropic/Gemini/Ollama etc.) behind a `TextRefiner` adapter, stores keys in Windows Credential Manager, never logs them. Every proposal from an LLM is shown as a diff that the user accepts. No provider is bundled or required.
- **Cost guard:** before any metered call, show provider, model, estimated units and cost; require confirmation; record actual usage if the provider reports it.

### 9.9 Cross-agent interoperability

```mermaid
flowchart LR
    A1["OpenCode"] --> MCP
    A2["Claude Code"] --> MCP
    A3["Codex"] --> CLI
    A4["Gemini CLI"] --> CLI
    A5["Desktop UI"] --> API
    MCP["zkr-mcp server<br/>stdio · JSON Schema tools"] --> CORE["ZKR application services<br/>single-writer project lock"]
    CLI["zkr CLI<br/>stable commands · --json"] --> CORE
    API["Local HTTP API<br/>127.0.0.1 · token"] --> CORE
```

Proposed interoperability rules:

- One capability surface, three transports (CLI, local HTTP, MCP stdio). No agent-specific pipeline logic.
- Machine-readable capability manifest (`zkr capabilities --json`) lists commands, schemas, stage names, and requires-agent-free defaults.
- Thin adapter documents per agent (plain Markdown instructions generated by `zkr agent install <target>`), kept separate from core. No dependency on a specific agent's skill format.
- Output discipline: stdout is JSON only with `--json`; progress goes to stderr/events; exit codes stable; idempotency keys for mutating commands.
- Concurrency: per-project lock file with owner PID/agent id; second writer gets a clear error.
- Security: MCP server runs with the user's privileges; destructive commands require explicit flags and approvals recorded in `gates/`.

### 9.10 Desktop UI direction (dark, ZKR branding)

- **Visual language:** reuse ZAKARIAA brand tokens from the existing brand guidelines (`bg #070A0F`, `surface #101622`, `surfaceElevated #161F30`, `ink #F8FAFC`, `muted #94A3B8`, `accent #38BDF8`, `teal #2DD4BF`, `warm #F59E0B`) as the default dark theme for ZKR Studio; ZAKARIAA logo/watermark rules remain respected and are never redrawn or recoloured.
- **Typography (proposed, independently licensed OFL fonts):** a Latin UI sans (e.g. Inter), an Arabic UI sans (e.g. IBM Plex Sans Arabic or Cairo), and an Arabic display face for captions selected from upstream OFL releases with the licence file stored alongside. Final font list to be chosen with visual tests in M3.
- **Information architecture (5 screens):**
  1. **Home / Projects** — recent projects, presets, new project, storage/model status, offline indicator.
  2. **Import & Analysis** — drag-drop media, probe summary, language selector (auto/ar/fr/en), analysis progress with stage log.
  3. **Script & Captions** — transcript list with word-timed preview, play selection, drop/keep, caption text edit, duplicate detection, undo history.
  4. **Studio (Design & Review)** — preview canvas (9:16/16:9), scene/layout list, style/theme panel, safe-zone overlay, audio panel, gate approval.
  5. **Render & Export** — draft/final queue, QA checklist, outputs, export options (MP4/SRT/TXT), open folder.
- **Settings:** workspace root, cache root/cleanup, model manager, licences, agent bridge (MCP/CLI), provider consent and keys, UI language and theme.
- **UX principles:** no dead ends; every disabled action explains why; cancellable long stages; every paid/network action is clearly marked; keyboard-first with visible focus; WCAG 2.2 AA contrast (brand tokens checked: accent/teal/warm on obsidian are high contrast; muted text needs verification during UI build); RTL mirroring tested from the first UI milestone.
- **Shell options to decide in M1:** (a) local web UI in Chrome app window + Python/FastAPI backend behind a launcher; (b) `pywebview` (WebView2) desktop window; (c) Tauri shell (Rust). Recommendation leaning: (a) for MVP speed with localhost-only API and token, then evaluate (b)/(c) for packaging.

### 9.11 Clean-room development process

1. Specifications and tests originate from this report, user stories and public standards (FFmpeg docs, W3C, OpenTimelineIO, CapCut-observed behaviour from our own tests), never from reference source.
2. Contributors do not open the reference clone while implementing ZKR code.
3. Each module's PR references requirement IDs (e.g. `ZR-CUT-001`) and ADRs.
4. Code review includes a licence/dependency checklist; CI runs a licence scan on the lockfile.
5. No reference names, Arabic strings, fonts, SFX, images, templates or engine code appear in the ZKR repository; a string/branding scan is part of CI.

---

## 10. Gap analysis: reference vs ZKR Studio target

| Dimension | Reference | ZKR Studio target | Decision |
| --- | --- | --- | --- |
| Primary interface | Agent skill + CLI scripts + browser pages | Dark Windows desktop app + CLI + local API | Build UI from MVP, agent surface optional |
| Agent requirement | Claude Code workflow assumed | No agent required; optional MCP/CLI for any agent | Core deterministic; adapters thin |
| Platform | macOS-first, Windows second-class, bash scripts | Windows 11 first-class, native paths, pinned runtime | No Swift/macOS assumptions |
| Licence | Restrictive wrapper, partially documented fonts/assets | Permissive dependency allowlist, registry, no copied assets | Clean-room |
| Paid services | fal.ai in pipeline; cloud enhance optional | Plugin + consent + cost log; disabled by default | Never mandatory |
| State & undo | Files in work dir; one-step script undo | Versioned schemas + provenance log + undo stack + gate hashes | Better editor reliability |
| Testing | None found | Unit/contract/integration/golden/perf/a11y/licence tests | Definition of done |
| Security | LAN server without visible auth | Localhost-only default, token, per-project lock, explicit LAN opt-in | Secure by default |
| Resource management | Unpinned installs, ad-hoc model downloads | Pinned runtime via `uv`, managed model/cache root, disk preflight | Fits 16 GB/256 GB laptop |
| Motion/visual scope | 100 moves, 17 styles, 30 fonts, 25 MB engine | Much smaller, original style kit at MVP; grow deliberately | Avoid recreating a 25 MB engine up front |
| TTS/voice cloning | Not part of reference core | Optional later; Fish Audio optional only | Out of MVP |
| Existing workspace | — | Separate from `My Videos`; read-only brand reference; optional external renderer adapters later | Preserve user work |

---

## 11. MVP (v0.1) definition

### 11.1 MVP goal

On the target laptop, with **no network during processing, no AI agent, and no paid service**, a user can take a talking-head video, cut dead air, get accurate word-timed captions in Arabic (including Darija as supported by the chosen model), French or English, adjust the script/captions, apply a clean ZKR style with safe zones, clean and master the audio, and export a ready-to-post 9:16 MP4 plus SRT/TXT — all inside a dark desktop app with a saved, resumable project.

### 11.2 MVP scope (in)

- Project workspace: create/open project, project folder contract, presets, provenance log, undo/redo, single-writer lock.
- Ingest: drag-drop video/audio, `ffprobe` summary, proxy generation, audio extraction, aspect detection.
- Analysis: silence/VAD windows with editable threshold; canonical cut plan; local transcription with language selection (auto/ar/fr/en) and word timings; transcript export.
- Script & captions gate: sentence list, word timing, drop/keep with timing shift, duplicate detection, caption text editing, undo.
- Caption builder: phrase chunking, RTL/LTR/mixed text handling, 2–3 original ZKR caption styles with independently licensed fonts.
- Layout: 9:16 output for portrait sources; centre-crop reframe for landscape sources; safe-zone presets (Reels/Shorts/TikTok/YouTube) with overlay and pixel check.
- Audio: high-pass/compression/`afftdn`, optional music track with ducking, two-pass loudnorm to `-14 LUFS`, `ebur128` verification report.
- Render: draft (720×1280) and final (1080×1920) MP4 via browser compositor; frame cache and resume; final faststart MP4 with AAC 48 kHz.
- Export: MP4, SRT, TXT; open output folder; QA report (duration, resolution, codec, loudness, safe-zone result).
- Desktop UI shell: dark ZKR theme, 5 screens from §9.10, progress/cancel, error remedies.
- CLI: same operations exposed as `zkr` commands with `--json`.
- Model manager: explicit download with size/licence/checksum; cache location; offline status indicator.
- Packaging: local dev launcher at MVP; installer deferred.

### 11.3 Out of MVP scope

CapCut export, timeline interchange export, background cut-out and behind-text effects, hand tracking, beat-synced FX, 3D motion packs, semantic shot search, hook-card generator, generated scenes (fal.ai or local), cloud speech enhancement, TTS and voice cloning, review/share web portal, mobile studio, MCP server and agent adapters (v0.2), local LLM features, multi-user collaboration, custom style editor.

### 11.4 MVP acceptance criteria

1. End-to-end run on a licence-clean 30–60 s talking-head fixture in each of Arabic, French and English, producing a playable 1080×1920 H.264/AAC MP4 with burned-in captions and sidecar SRT/TXT.
2. Steps 1–8 work with the network cable disabled after models are installed (verified by network-blocked run), with no agent running and no API keys configured.
3. Audio master reports integrated loudness within ±1 LUFS of `-14 LUFS` and true peak ≤ -1.0 dBTP by `ebur128`; report saved.
4. Safe-zone checker flags a deliberately misplaced caption and passes the corrected layout.
5. Closing and reopening the app mid-analysis resumes from the last completed stage; corrupt cache entries are detected and rebuilt.
6. Dropping/keeping sentences shifts all downstream caption and audio timings consistently; undo restores the previous state and invalidates stale renders.
7. Every JSON contract validates against its schema; schema version migration test passes.
8. All UI controls are keyboard-operable with visible focus; automated colour-contrast checks pass WCAG 2.2 AA for text; RTL layout has no clipped or misaligned controls at 1440×900, 1024×768 and 390 px narrow (responsive is only for the optional local web surface, not the desktop app).
9. Licence registry lists every dependency and model with SPDX id and source; CI licence check passes; no reference-derived strings/assets present.
10. Peak resident memory during a 60 s final render stays below 6 GB and disk usage stays within the declared cache budget; a 60 s final render completes within the target set after the M1 benchmark (initial target: ≤ 8 minutes wall-clock; confirm or adjust in M1).

### 11.5 Key MVP design decisions / defaults

| Decision | MVP choice | Alternative / trigger |
| --- | --- | --- |
| Runtime | Project-local `uv` environment with pinned Python 3.12 (or 3.11) and lockfile | If `uv` distribution is undesirable, bundle standalone binaries |
| Transcription | Winner of M1 bake-off between `faster-whisper` (int8) and `whisper.cpp` | Keep both behind `Transcriber` adapter |
| Compositor capture | Chrome headless via CDP (`puppeteer-core` or Playwright) | FFmpeg/ASS lite renderer if browser throughput fails target |
| Local API | FastAPI on `127.0.0.1` with per-session bearer token; CORS off | Later desktop shell embeds or replaces it |
| UI | Web UI served locally, opened as Chrome app window | pywebview/Tauri in later milestone |
| Storage | Project folder JSON + SQLite catalog | No server database |
| Language scope | Arabic (MSA, Darija best-effort), French, English | More languages later; never claim Darija accuracy without eval |
| Default style | Two original ZKR caption styles (bold Arabic-first, clean bilingual) | More styles via style packs later |
| GPU | Not used | Optional ONNX/DirectML/Vulkan acceleration later |

---

## 12. Roadmap (phases and exit criteria)

```mermaid
flowchart LR
    M0["M0 Research<br/>this report"] --> M1["M1 Feasibility spike<br/>5 days"]
    M1 --> M2["M2 Core pipeline MVP<br/>CLI + contracts + render"]
    M2 --> M3["M3 Desktop UI<br/>dark · gates · presets"]
    M3 --> M4["M4 Agent bridge<br/>MCP · adapters"]
    M4 --> M5["M5 Visual kit<br/>styles · reframe · motion"]
    M5 --> M6["M6 Audio & optional voice<br/>denoise · TTS · cloning"]
    M6 --> M7["M7 Exports & release<br/>CapCut · OTIO · packaging"]
```

| Phase | Scope | Exit criteria | Main risks |
| --- | --- | --- | --- |
| **M0 Research** | This report; licence and environment audit | Report reviewed; scope confirmed | none |
| **M1 Feasibility spike** | Pin runtime; ASR bake-off; frame-render benchmark; loudness check; disk/RAM baseline; ADR-001…005; licence registry seed | See §14 | Python/wheel gaps; model CPU speed; browser capture speed |
| **M2 Core pipeline MVP** | Contracts, stage runner, cut plan, transcription, caption builder, audio chain, compositor renderer, safe-zone QA, SRT/TXT, CLI, resumability | MVP CLI acceptance criteria 1–8, 10 on fixtures | Caption RTL correctness; renderer determinism; scope creep |
| **M3 Desktop UI MVP** | Local API, dark desktop shell, 5 screens, gates, presets, undo, model manager | MVP acceptance criteria 8–9; usability smoke with 3 real clips | UI shell choice; accessibility; Windows packaging |
| **M4 Agent interoperability** | MCP stdio server, agent adapters (OpenCode, Claude Code, Codex, Gemini CLI), project locks, capability manifest | Two different agents complete the same scripted workflow without breaking gates | Agent errors; security; over-coupling to one agent |
| **M5 Visual kit** | Original style packs, fonts with licences, safe-zone presets expansion, face-aware reframe `[X]`, hook/title cards, beat FX/motion | Visual regression snapshots pass; CPU render budget holds | CPU render cost; visual quality; licence of new assets |
| **M6 Audio & optional voice** | Optional DeepFilterNet, music library import, optional local TTS `[X]`, optional Fish Audio cloning adapter (opt-in only), provider consent/cost ledger | Every optional provider can be removed without breaking core | Licence of weights; CPU cost; privacy |
| **M7 Exports & release** | CapCut export `[X]`, OTIO/EDL export, optional generated-scene plugins `[PAID]`, installer, updater (opt-in), docs | Clean-machine install test; full QA matrix; release checklist | CapCut schema changes; packaging/GPL compliance; update security |

---

## 13. Testing strategy

> Status: proposed. No ZKR tests exist yet; M1 adds the first benchmark harness.

### 13.1 Test pyramid

| Level | Scope | Tooling (proposed) | Runs on |
| --- | --- | --- | --- |
| Unit | Cut-plan math, time mapping, caption line breaking (Arabic/French/English/punctuation), RTL bidi handling, safe-zone geometry, audio graph parameters, schema validators, undo patches, cost estimator | pytest | Every commit |
| Contract | JSON Schema validation for every project artefact; CLI `--json` output stability; exit codes; MCP tool schemas | pytest + jsonschema | Every commit |
| Integration | Stage runner on fixture projects: plan → cut → caption → render → audio → export; resume after injected failure; cache invalidation | pytest + FFmpeg-generated fixtures | Every merge |
| Media correctness | ffprobe assertions: resolution, fps, codec, pix_fmt, duration within tolerance, audio sample rate/channels/bitrate, faststart; `ebur128` loudness/true peak | pytest + FFmpeg | Every merge |
| Golden visuals | Selected frames compared to approved golden images with perceptual tolerance; RTL/LTR caption snapshots; safe-zone pass/fail | Frame renderer + image diff | Every merge |
| Performance | Per-stage wall time, peak RSS, disk delta, frame-capture throughput on the target laptop | Benchmark script + JSON report | Weekly / before release |
| UI / accessibility | Keyboard traversal, focus visibility, accessible names, contrast checks, RTL mirroring, scalable text, no motion-triggered traps | Playwright/puppeteer + axe-core | UI merges |
| Security / privacy | Server binds `127.0.0.1` by default, bearer token enforced, CORS disabled, path traversal rejected, upload size limits, secrets never logged, offline-mode network guard | pytest + local network checks | Every merge |
| Licence / provenance | Lockfile licence scan; model registry entries have licence + source; no forbidden strings/assets; clean-room check | CI script | Every commit |

### 13.2 Test fixtures (licence-clean)

- Synthetic video generated locally with FFmpeg test sources: colour bars/`testsrc2` plus animated shapes, with a distraction-free 16:9 and 9:16 variant.
- Synthetic speech: short recorded/own-voice or public-domain/CC0 speech samples, plus TTS-generated fixtures where the TTS licence permits; **no reference assets**.
- Hand-built fixture projects with known expected timings (e.g. silence at 2.0–4.0 s must be removed exactly).
- A "bad caption in safe zone" fixture to test QA failure, and a "loudness too hot" fixture to test audio failure.
- Deliberately long 60 s fixture for performance gates.

### 13.3 Test matrix

| Area | Arabic (MSA) | Darija | French | English | Mixed AR/FR |
| --- | --- | --- | --- | --- | --- |
| Transcription accuracy (WER/CER against hand-checked reference) | Required | Required (report honestly; no marketing claims without data) | Required | Required | Required |
| Caption shaping/line-break snapshots | Required | Required | Required | Required | Required |
| Export/loudness/QA | Required | Required | Required | Required | Required |

### 13.4 Definition of done per milestone

- Acceptance criteria met and evidenced by automated logs/screenshots.
- New dependencies and models added to the licence registry with verified SPDX ids; no new copyleft in core.
- Docs updated (user guide + ADRs); performance report recorded on target hardware.
- No regression in golden frames, loudness, schema validation, or offline run.
- Clean-room check passes (no reference-derived text/assets).

---

## 14. Recommended next implementation milestone — M1 feasibility spike

**Goal:** reduce the four biggest uncertainties (runtime/wheels, ASR speed/quality on CPU, browser render throughput, offline end-to-end feasibility) before committing to product code. **Time-box: 5 working days. Output: findings + ADRs + benchmark harness, no product UI.**

### 14.1 Tasks and deliverables

| # | Task | Deliverable | Exit signal |
| --- | --- | --- | --- |
| 1 | Create ZKR Studio dev environment spec: `uv` project pinned to a Python version with wheels for the chosen ML stack (test 3.12; note system 3.15/3.14 risk). Record why. | `ADR-001 runtime and dependency policy` + `pyproject.toml`/lockfile in a spike repo | Fresh install reproduces on this laptop without touching system Python |
| 2 | Build licence-clean fixtures: 9:16 and 16:9 synthetic videos; 30–60 s speech samples in Arabic, Darija, French, English (own/CC0 recordings). | `fixtures/` + fixture manifest | Fixtures pass `ffprobe`; provenance recorded |
| 3 | ASR bake-off: `faster-whisper` (int8, small/medium) vs `whisper.cpp` (quantised small/medium) on the fixtures. Measure wall time, peak RAM, WER/CER vs hand-checked transcript, Arabic/Darija behaviour. | Benchmark report JSON + markdown summary; `ADR-002 transcription engine and default models` | A default and a fallback are chosen with measured numbers |
| 4 | Frame-capture benchmark: minimal pure-`frame(t)` HTML caption scene (RTL Arabic + Latin) rendered via Chrome CDP at 360×640 proxy and 1080×1920 for 10 s / 300 frames. Measure frames/sec, peak RAM, output determinism (re-render hash). | Benchmark report; `ADR-003 renderer path and resolution ladder` | 1080×1920 throughput allows a 60 s clip to render within the draft/final budget (target ≤ 8 min final; adjust with evidence) |
| 5 | FFmpeg audio + encode verification: `afftdn`, two-pass `loudnorm -14 LUFS`, `ebur128` check; x264 draft/final encode times; verify `zscale`/`tonemap` availability in installed build. | Audio/encode benchmark notes | Measured loudness within tolerance; encode times known |
| 6 | Disk/RAM budget and cache layout: model sizes, frame cache estimate, cleanup policy, disk preflight threshold. | `ADR-004 storage, cache and resource budgets` | Budget table for 60 s and 3 min clips fits 79.4 GB free |
| 7 | Shell decision brief: Chrome app + local FastAPI vs pywebview vs Tauri (no build yet, just evaluation of prerequisites on the machine). | `ADR-005 desktop shell decision` | Decision with rationale and risks |
| 8 | Seed licence registry with the tools/models used in the spike; write `docs/benchmarks/M1_REPORT.md`. | Licence registry + M1 report | All spike dependencies have verified licence entries |
| 9 | Go/no-go review against §14.2. | Decision record | Go with conditions or pivot |

### 14.2 Exit criteria

- One command installs the spike environment from a clean state on this laptop.
- A 30–60 s fixture completes the full spike chain (**probe → cut plan → transcribe → browser-rendered captioned clip → audio cleanup/loudness → muxed MP4 → SRT**) **with the network disabled**, no agent, no API key, no paid service.
- Measured: ASR wall time and accuracy per engine/language, frame-capture throughput, peak RAM of each stage, disk delta, final MP4 verified by `ffprobe`, loudness verified by `ebur128`.
- All five ADRs written; licence entries complete for everything used.
- `My Videos` and the profile repo remain untouched; all spike work in a new `ZKR-Studio` repository with meaningful commits.

### 14.3 Pivot triggers

| If… | Then… |
| --- | --- |
| No ML wheels for the pinned Python | Prefer native binaries (`whisper.cpp`, `deep-filter.exe`) and a minimal Python core; avoid PyTorch |
| Browser capture is too slow or non-deterministic at 1080×1920 | Use FFmpeg/ASS lite renderer for MVP captions; keep compositor for later with lower frame rate or segmented tricks |
| Darija accuracy is poor with local models | Be explicit in product copy; offer language hints/manual caption editing as first-class; evaluate a larger model as opt-in download |
| Peak RAM exceeds budget with a browser + model | Serialize stages strictly; release models after use; cap render tabs to 1–2 |
| 60 s final render exceeds 8 min significantly | Lower draft resolution/fps defaults; optimise frame loop; offer "fast style" path |

---

## 15. Complexity assessment

Indicative sizing for a single experienced developer; re-baseline after M1. T-shirt sizes are relative effort, not calendar promises.

| Workstream | Complexity | Key drivers | Risk | Notes |
| --- | --- | --- | --- | --- |
| Project contracts + stage runner + undo/provenance | Medium-High | Schema evolution, hashing, resume correctness, undo invalidation | Medium | Foundation; do early, test heavily |
| Ingest + cut planner + proxy pipeline | Low-Medium | FFmpeg edge cases (VFR, rotation, audio-less clips) | Low | Keep time-base canonical (seconds → frames) |
| ASR integration + Arabic/Darija/French/English captioning | High | Model choice, CPU speed, bidi/RTL shaping, punctuation, chunking | High | Largest uncertainty; measure in M1 |
| Deterministic compositor + style system | High | Pure time functions, font loading, browser capture determinism, performance | High | Start with 2 styles, not 100 moves |
| Safe-zone QA + visual regression | Medium | Rendering equivalence, geometry presets | Medium | Pixel check can piggyback on renderer |
| Audio chain + loudness verification | Low-Medium | Filter tuning, two-pass loudnorm, ducking | Low | FFmpeg handles most; verify with ebur128 |
| Desktop UI (dark, RTL/LTR, gates) | High | Screen count, state sync, accessibility, Windows shell | Medium-High | Web UI first reduces risk |
| Local API + CLI | Medium | Stable schemas, security, concurrency locks | Medium | Token + localhost-by-default |
| MCP/agent adapters | Medium | Cross-agent testing, capability manifest, safety | Medium | Thin layer once core commands are solid |
| Optional providers (fal.ai, TTS, cloning) | Medium each | Consent, cost ledger, key storage, licence of weights | Medium | Never on MVP critical path |
| CapCut/timeline export | High | Undocumented/versioned draft formats | High | Defer past MVP; prefer OTIO first `[X]` |
| Packaging, installer, updater, model manager | Medium-High | Signing, GPL/LGPL FFmpeg distribution, first-run downloads | Medium | Decide distribution model before public release |

**Scale comparison.** The reference's deterministic surface is ~9,900 lines of scripts plus a 25 MB motion/engine directory with 100 moves and 17 styles. ZKR Studio's MVP intentionally targets a much smaller deterministic surface: the stage runner, ASR/caption layer, two or three original styles, compositor, audio chain, QA, CLI and a five-screen UI. CapCut export, matting, semantic search and a large motion catalog are explicitly post-MVP to avoid inheriting the reference's complexity and platform debt.

---

## 16. Risks and mitigations

| # | Risk | Impact | Mitigation |
| --- | --- | --- | --- |
| 1 | Licence contamination from reference (code/assets/fonts) | Legal / product invalidation | Clean-room rules, no copying, registry, CI brand/asset scan |
| 2 | Python/ML wheel gaps on 3.15 | Cannot install ASR stack | Pin 3.12 via `uv`; native binaries fallback; M1 test |
| 3 | CPU-only ASR too slow or inaccurate, especially Darija | Poor UX / trust | Bake-off; VAD skip; model picker; manual caption editing first-class; honest accuracy reporting |
| 4 | Browser frame rendering slow or non-deterministic | Missed render budget | Benchmark in M1; proxy/draft; frame cache; FFmpeg/ASS fallback |
| 5 | 16 GB RAM / 79 GB disk exhaustion | Crashes, failed renders | One heavy stage at a time; budgets; disk preflight; cache cleanup; cache root configurable |
| 6 | Model weight licences differ from repo code licence | Redistribution risk | Registry per model; consent screen with licence link; exclude non-commercial weights from installers |
| 7 | Remotion/HyperFrames or other two-tier licences creep into core | Licence obligation | Core has no such dependency; optional external adapters only with documented terms |
| 8 | Paid API creep | Violates product rule | Provider registry enforces consent + offline default; tests assert core works with no keys/network |
| 9 | Local server exposed on LAN | Unauthorised access to media/edits | Bind `127.0.0.1`, session token, no CORS, LAN opt-in only with explicit warning; never reuse reference's open LAN model |
| 10 | Arabic/RTL text shaping or mixed AR/FR line-breaking bugs | Broken captions | Golden snapshots with real Arabic strings and bidi cases; manual QA; browser text engine |
| 11 | Scope explosion toward 100 moves / every reference feature | Never ships | Locked MVP list; post-MVP roadmap; small original style kit |
| 12 | Overlap/confusion with existing `My Videos` workspace | User data loss / duplicated tooling | Strict isolation; ZKR workspace separate; read-only brand tokens; optional adapters later with approval |
| 13 | GPL FFmpeg distribution issue | Packaging/legal | Local external install now; LGPL build or GPL compliance review before distributing |
| 14 | CapCut draft format compatibility | Feature failure | Defer; spike against installed CapCut versions before committing `[X]` |
| 15 | Agent mis-operation (deleting/overwriting) | Data loss | Validated commands only, project lock, async approvals, undo stack, provenance log |

---

## 17. Open questions and decisions needed

1. **ZKR Studio repository name/location:** proposed new repo at `C:\Users\admin\Documents\ZKR-Studio` (this report is its first commit). Confirm vs another location.
2. **Default transcription language strategy:** auto-detect vs explicit per project. Recommendation: explicit with auto suggestion, because Arabic/Darija/French code-switching is error-prone.
3. **Darija policy:** treat as Arabic script with model hints; avoid promising Darija ASR quality until measured in M1. Confirm user expectation.
4. **Desktop shell:** Chrome app window + local FastAPI (recommended for MVP), pywebview, or Tauri. ADR-005 in M1.
5. **UI languages at MVP:** Arabic-first (RTL) + English? French? Recommendation: Arabic + English UI at MVP, French later; caption languages ar/fr/en from MVP.
6. **Default caption styles at MVP:** two original styles — confirm names/visual direction (ZKR brand tokens as defaults).
7. **Workspace root default:** e.g. `C:\Users\admin\Documents\ZKR Studio Projects` (must not be `My Videos`). Confirm.
8. **Distribution model:** portable folder + `uv` bootstrap at first, installer later. Confirm whether public release is ever planned (affects GPL FFmpeg and licence notices).
9. **Optional voice cloning scope:** confirm Fish Audio remains API/opt-in only and excluded from MVP; local TTS evaluation deferred to M6.
10. **Whether ZKR Studio may eventually import from `My Videos` read-only** (brand assets/skills) or must remain fully independent. Recommendation: fully independent code; brand tokens reused only because they are the user's own brand guidelines.

---

## 18. Appendices

### Appendix A — Reference script inventory (audited)

Core pipeline: `00_setup.sh`, `00_onboard.py`, `00_theme_refs.py`, `01_cut_plan.py`, `02_captions.py`, `02b_enhance_audio.sh`, `02c_denoise.py`, `03_cut_zoom.py`, `04_render_frames.js`, `04b_remotion.sh`, `05_sfx.py`, `06_encode.sh`, `06b_master.sh`, `06c_loudfix.sh`, `07_contact_sheet.sh`, `08_safe_check.js`, `09_srt.py`, `10_script_edit.py`.

Visual & layout: `11_behind_text.js`, `13_collage.js`, `13_collage_sfx.py`, `14_backdrop.py`, `22_hook.py`, `22b_hook_center.py`, `23_beatfx_render.js`, `23_headcrop.py`, `29_handtrack.py`, `32_midframes.py`, `35_moves.py`, `36_facetrack.py`, `38_jaw.py`, `39_fonts.py`, `43_storyboard.py`, `44_layout.py`, `beat-fx.js`, `beat.py`, `collage.TEMPLATE.html`, `compose.EXAMPLES.js`, `compose.REFERENCE.html`, `hibai-kit.js`, `hook-card.js`, `motion-kit.js`, `moves-compose.js`, `review.TEMPLATE.html`, `studio.html`.

Analysis, assets & integration: `13_assets.py`, `17_gen_scenes.py`, `25_scopes.py`, `26_find_shots.py`, `37_env.py`, `40_capcut.py`, `41_review.py`, `42_web_assets.py`, `_landscape.py`, `_compat.sh`, `personmask.py`.

Swift helpers (macOS): `facetrack.swift`, `handpose.swift`, `hdr2sdr.swift`, `personmask.swift`.

Studio: `studio/studio.py`, `studio/studio-mobile.html`, `studio/studio-share.html`, `studio/README.md`, four WAV files.

Motion: `motion/engine.js`, `motion/moves.js` (261 KB), `motion/styles.js` (52 KB), `motion/backgrounds.js`, `motion/render.js`, `motion/engine.html`, `motion/ENGINE-API.md`, `motion/README.md`, `motion/vendor/three/`, `motion/moves/` (catalog + 100 moves, 4 families), `motion/styles/` (catalog + 17 styles), `motion/fonts/` (30 font files, `fonts.json`, `LICENSES.txt`).

Largest scripts by line count: `00_onboard.py` 627, `40_capcut.py` 603, `beat-fx.js` 514, `moves-compose.js` 352, `beat.py` 333, `22_hook.py` 298, `compose.EXAMPLES.js` 295, `35_moves.py` 255, `motion-kit.js` 246, `08_safe_check.js` 244, `25_scopes.py` 230, `26_find_shots.py` 230, `hook-card.js` 224.

### Appendix B — External hosts and keys observed in reference

| Host / key | Where | Purpose | Label |
| --- | --- | --- | --- |
| `queue.fal.run`, `fal.run` | `17_gen_scenes.py` | Generated image/video scenes | `[PAID]` |
| `FAL_KEY` env var | generation script/docs | fal.ai auth | `[PAID]` |
| `commons.wikimedia.org` | `13_assets.py` | Asset search/fetch with licence filter | Free, attribution |
| `api.iconify.design`, `icon-sets.iconify.design`, `simpleicons.org`, `cdn.jsdelivr.net`, `cdnjs.cloudflare.com` | `42_web_assets.py`, compositor helpers | Icons/logos | Free, per-set licences |
| `fonts.googleapis.com` | templates/scripts | Web font hints | Free, OFL fonts (but ZKR will ship local fonts) |
| `github.com`, `api.github.com` | `00_setup.sh`, `deep-filter` binary | Release downloads / update check | Free |
| `openaipublic.azureedge.net` | `00_setup.sh` | Whisper model weights host | Free |
| `claude.ai` | docs | Optional review page as Artifact | `[PAID]` agent subscription |
| `youtu.be` | docs | Reference links | — |
| `127.0.0.1` / `localhost` | studio servers | Local web UI | Local |
| Env vars `CHROME_PATH`, `PUPPETEER_PATH`, `ProgramFiles`, `LOCALAPPDATA` | renderer scripts | Browser/path discovery | Local |

Additionally, docs mention `openai`, `anthropic`, `gemini`, `Eleven` in prompt/connector contexts; no core script read those keys in the audited files except `FAL_KEY`. `[V]`

### Appendix C — Verified licence register (seed for ZKR)

Collected 2026-12-29 from repository licence metadata (GitHub API) and local licence files. Re-verify before shipping; model weights are separate.

| Project / asset | Licence (repo) | Planned role in ZKR | Notes |
| --- | --- | --- | --- |
| HibAi-Editing-Studio wrapper | Custom restrictive | None (audit only) | No reuse |
| majedphotos/video-ad-editor engine | MIT | None (not copied) | Attribution recorded for audit only |
| Reference bundled fonts | OFL (14 named) / undocumented (12) | None | ZKR sources its own OFL fonts |
| FFmpeg (installed 9.1 Gyan full) | GPL-configured build | Required external tool | Packaging review before distribution |
| openai/whisper | MIT | Candidate ASR (reference) | Not installed |
| SYSTRAN/faster-whisper | MIT | Candidate ASR | Not installed |
| OpenNMT/CTranslate2 | MIT | Backend of faster-whisper | Not installed |
| ggml-org/whisper.cpp | MIT | Candidate native ASR | Evaluate M1 |
| m-bain/whisperX | BSD-2-Clause | Optional alignment later | Not planned MVP |
| snakers4/silero-vad | MIT | Optional VAD | Evaluate M1 |
| Rikorose/DeepFilterNet | Apache-2.0 OR MIT | Optional denoise | Verify checkpoint licence |
| opencv/opencv | Apache-2.0 | Optional vision | Not installed |
| opencv/opencv_zoo | Apache-2.0 | YuNet model host | Verify model licence |
| google-ai-edge/mediapipe | Apache-2.0 | Optional vision | Windows wheel test needed |
| danielgatis/rembg | MIT | Optional matting (post-MVP) | Verify model licence per weight |
| puppeteer/puppeteer (core) | Apache-2.0 | Browser automation candidate | Chrome installed |
| microsoft/playwright | Apache-2.0 | Browser automation alternative | — |
| remotion-dev/remotion | Two-tier custom | Not core | Licence required for larger for-profit orgs |
| heygen-com/hyperframes | Apache-2.0 | Optional external adapter later | Already in `My Videos` |
| OpenCut-app/OpenCut | MIT | Reference only | — |
| motion-canvas/motion-canvas, redotvideo/revideo | MIT | Reference only | — |
| AcademySoftwareFoundation/OpenTimelineIO | Apache-2.0 | Future interchange export | — |
| mltframework/mlt | LGPL-2.1 | Reference only | — |
| mltframework/shotcut | GPL-3.0 | Avoid embedding | — |
| mifi/lossless-cut | GPL-2.0 | Avoid embedding | — |
| Zulko/moviepy | MIT | Not needed for core | — |
| tauri-apps/tauri | Apache-2.0 | Desktop shell candidate | Rust toolchain |
| electron/electron | MIT | Desktop shell candidate | Large footprint |
| r0x0r/pywebview | BSD-3-Clause | Desktop shell candidate | WebView2 |
| fastapi/fastapi | MIT | Local API candidate | — |
| encode/uvicorn | BSD-3-Clause | ASGI server candidate | — |
| pydantic/pydantic | MIT | Schema validation candidate | — |
| modelcontextprotocol/python-sdk | MIT | MCP server candidate | — |
| ollama/ollama, ggml-org/llama.cpp | MIT | Experimental local LLM | Not MVP |
| SWivid/F5-TTS | MIT | Optional TTS | Verify weights/model card |
| resemble-ai/chatterbox | MIT | Optional TTS | Verify weights/terms |
| FunAudioLLM/CosyVoice | Apache-2.0 | Optional TTS | Verify weights/terms |
| index-tts/index-tts | `NOASSERTION` | Not planned | Licence unclear |
| fishaudio/fish-speech | Fish Audio Community License; S2-Pro weights under Fish Audio Research License | Optional only (per user rule) | Licence review required; not core |
| hexgrad/kokoro / thewh1teagle/kokoro-onnx | Apache-2.0 / MIT | Optional lightweight TTS candidate | Verify voice packs |
| rhasspy/piper / OHF-Voice/piper1-gpl | MIT (archived) / GPL-3.0 | Reference only | Prefer MIT lineage if ever used |
| coqui-ai/TTS | MPL-2.0 | Not planned | Heavy, dormant |
| rany2/edge-tts | `NOASSERTION` (uses Microsoft online service) | Not core | Online service terms risk |
| pyannote/pyannote-audio | MIT | Optional diarisation later | Gated model terms |
| yt-dlp/yt-dlp | Unlicense | Optional user-initiated download | Respect platform ToS |
| PaddlePaddle/PaddleOCR | Apache-2.0 | Not planned | — |
| WyattBlue/auto-editor | Unlicense | Reference only | — |
| modelscope/FunClip | MIT | Reference only | — |
| VAST-AI-Research/TripoSR | MIT | Not planned | — |

### Appendix D — Reference claims not independently verified

- Any runtime duration, token count, or cost of a reference run (including the reported "43 s cloud/mobile run", "22 s showcase", and "36 s video ≈ 3.1M tokens"). Verifying these would require running an agent-driven reference workflow, which is out of scope; they are treated as author statements only. `[D]`
- rembg cut-out speed "~3 fps" on CPU and model size "~170 MB" (`00_setup.sh` text; SKILL/docs). `[D]`
- SigLIP2 model size "~1.5 GB" and CPU/MPS/CUDA support. `[D]`
- Whisper medium "~1.4 GB" and `--language ar` Darija recommendation. `[D]`
- Current fal.ai prices ($0.04/image, $0.05/s 720p video); pricing changes and must be checked live before any call. `[D]`/`[PAID]`
- Remotion setup size "~500 MB". `[D]`
- Reference docs' "Windows supported from v2.8" is consistent with observed `_compat.sh`/Windows branches but no Windows end-to-end run was performed by this audit. `[D]`

### Appendix E — Glossary

| Term | Meaning |
| --- | --- |
| Gate | A user approval checkpoint after which later stages may proceed; edits after approval invalidate it |
| Contract | Versioned JSON document passed between stages, validated against JSON Schema |
| Compositor | Renderer that evaluates a timeline JSON into frames, typically in a headless browser |
| Pure `frame(t)` | Frame output depends only on timeline + time `t`, not wall-clock time or external state |
| Proxy / draft / final | Increasing resolution/quality render tiers used for preview, review, and delivery |
| Loudness master | Audio normalisation pass targeting integrated loudness (e.g. -14 LUFS) and true-peak ceiling |
| Safe zone | Region of the frame not covered by platform UI overlays (caption, buttons) |
| CLI / MCP | Agent integration surfaces: CLI = command line interface; MCP = Model Context Protocol server over stdio/HTTP |
| Capability registry | Declarative list of providers/capabilities with availability, licence, cost and consent requirements |
| Content-hash cache | Cache keyed by hash of timeline/settings/frame index so unchanged work is reused |
| Clean-room | Implementing from specifications without copying protected source, assets, branding, or expression |

---

### Document status

- This is a research deliverable only. Nothing has been implemented, installed into a product, pushed, or published.
- Next action requires explicit approval: run **M1 feasibility spike** (§14) in the new `ZKR-Studio` repository, or revise scope/decisions in §17 first.
