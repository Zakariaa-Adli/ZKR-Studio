# ADR-006 — M2 core pipeline architecture

| Field | Value |
| --- | --- |
| Status | Accepted (M2) |
| Date | 2026-12-29 |
| Requirements | `ZKR_STUDIO_RESEARCH.md` §9, §11; `m1/M1_REPORT.md` §13 |

## Context

M1 proved the offline building blocks on the target CPU: faster-whisper int8, deterministic Chrome `frame(t)` capture, FFmpeg audio master, safe-zone QA. M2 must turn these into a genuinely usable vertical-video workflow without building a full desktop UI yet (deferred to M3) and without copying any reference implementation.

## Decision

1. **Layered Python package `zkr/`** with strict separation:
   - `contracts.py` — versioned (`schemaVersion = 1`) JSON document validators and migration entry point; pure functions.
   - `project.py` — folder layout, single-writer PID lock (`.zkr.lock`), append-only `provenance.jsonl`, snapshot-based undo history.
   - `media.py` — FFprobe probe, `silencedetect` plan, range concat audio extraction, single-pass `select` video cut, proxy generation.
   - `asr.py` — `Transcriber` interface with `FasterWhisperAdapter` (default, word timestamps, `initial_prompt` support) and `WhisperCppAdapter` (explicitly segment-level only, per `m2/results/whisper_cpp_timestamp_probe.md`). All inference offline (`HF_HUB_OFFLINE=1`, invalid proxy, local model path).
   - `captions.py` — word/segment chunking with Arabic↔Latin script-switch splitting (prevents mixed RTL/LTR cards), plus first-class manual editing (`edit_text`, `split`, `merge`, `shift`, `drop`, `keep`, `undo`) and SRT/TXT export.
   - `style.py` — ZKR dark tokens, two original styles (`zkr-bold-ar`, `zkr-bilingual`) using upstream OFL-1.1 fonts, four safe-zone presets, and alpha-aware overlay pixel QA.
   - `render.py` — generates pure `frame(t)` HTML; preview contact sheet on dark canvas; final render = reframed/pillarboxed cut footage + clipped transparent PNG caption overlay + mastered audio.
   - `qa.py` — final MP4 stream/loudness/safe-zone/exports assertions.
   - `cli.py` — `python -m zkr` with `--json`, stable exit codes (0 ok, 2 contract, 3 dependency, 4 locked, 5 QA), and `pipe` one-command workflow.
2. **Compositor overlay geometry:** Chrome viewport matches output resolution; CDP captures only the caption band (`y ≥ 0.625 × height`) as RGBA PNG with `Emulation.setDefaultBackgroundColorOverride` alpha 0, then FFmpeg overlays it on the cut footage. This avoids re-encoding the entire frame in Chrome and keeps safe-zone QA faithful to non-transparent overlay pixels regardless of source footage colour.
3. **Caption timeline = cut timeline.** SRT/TXT, burned overlay and final MP4 all share the silence-cut time base; no mapping step that could drift.
4. **No new runtime dependencies beyond M1:** Pillow and psutil were already pinned; `zkr/render/` has its own pinned `puppeteer-core@25.15.0` local install (no global npm).
5. **Isolation:** default workspace `~/Documents/ZKR Studio Projects`, with explicit guard refusing `My Videos` and the research clone. Acceptance test uses a temporary workspace.

## Consequences

- Positive: each stage is independently testable and inspectable; manual caption correction is first-class and undoable; QA validates rendered truth; no paid API or agent involvement.
- Negative: no desktop UI or source-footage preview player yet (M3); Chrome PNG-alpha capture remains CPU-bound under background load (~4.9 fps at 1080×1920 under 96% system load), so final acceptance render takes longer when the machine is busy.
- Follow-ups: M3 desktop UI, M4 CLI/API/MCP unification and locking across agents, M5 style kit expansion.
