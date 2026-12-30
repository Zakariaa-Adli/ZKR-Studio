# ZKR Studio — M2 Core Pipeline Report

| Field | Value |
| --- | --- |
| Date | 2026-12-30 |
| Milestone | M2 — genuinely usable first vertical-video workflow (CLI + core library) |
| Branch | `m2/core-pipeline` (separate PR; not merged automatically) |
| Status | **Complete** with one environment-dependent caveat (idle benchmark blocked by unrelated user render) |
| Tests | **26/26 passing** (13 M1 regression + 13 M2) |

---

## 1. What M2 delivers

A layered, offline Python package `zkr/` plus a `zkr` CLI (`python -m zkr`) implementing the full first vertical-video workflow without an agent, API key or paid service:

| Requirement | Implementation |
| --- | --- |
| Project creation and management | `zkr.project`: versioned `project.json`, source SHA256, single-writer PID lock, append-only `provenance.jsonl`, snapshot undo history, workspace guard refusing `My Videos` |
| Video/audio import | `zkr project create --source` / `zkr import` |
| Media probing | `zkr.media.probe`: FFprobe JSON → `analysis/probe.json` |
| Timeline and editing foundations | `analysis/cut-plan.json`, `cache/footage_cut.mp4` (single-pass `select`), `cache/proxy.mp4`, cut-timeline canonical seconds |
| Silence detection and cutting | `zkr.media.plan_cut` (`silencedetect`, configurable threshold/duration), `extract_cut_audio` range concat |
| Offline ASR integration | `zkr.asr`: `FasterWhisperAdapter` (base int8, word timestamps, optional `initial_prompt`) and `WhisperCppAdapter` (segment-level fallback), strict offline env |
| Caption generation and manual editing | `zkr.captions`: word/segment chunking with Arabic↔Latin script-switch splitting, RTL detection, `edit/split/merge/shift/drop/keep/undo`, render invalidation |
| Arabic/Darija-aware workflow | RTL bidi caption rendering with OFL IBM Plex Sans Arabic, explicit language selection, honest Darija accuracy status, script switching |
| Caption styling and safe zones | `zkr.style`: ZKR dark tokens, 2 original styles, 4 safe-zone presets, alpha-aware overlay pixel QA |
| Preview and rendering | `zkr.render`: dark-canvas preview contact sheet; final = reframed cut footage + clipped transparent Chrome PNG overlay + mastered audio |
| SRT/TXT export | `zkr export srt` / `txt`, cut-timeline aligned |
| Final MP4 quality verification | `zkr.qa`: H.264, resolution, `yuv420p`, AAC 48 kHz, loudness, true peak, safe-zone, exports — 9 assertions |
| One-command workflow | `python -m zkr --json pipe --name ... --source ... --language ar` |

Architecture decision: `docs/decisions/ADR-006-m2-core-pipeline.md`.

---

## 2. GO condition resolution

| # | M1 condition | Resolution |
| --- | --- | --- |
| 1 | Idle-machine Chrome benchmark | **Still blocked** by an unrelated Remotion render in `My Videos` (13 processes, 96% avg CPU at M2 end). Re-ran under contention: 6.43 fps at 1080×1920 full-frame (4.67 min/60 s), 553.6 MB RSS, perceptually deterministic. M2's clipped-overlay renderer achieved **13.8 fps** on the 60 s acceptance output. |
| 2 | English short-clip ASR outlier | **Diagnosed**: rare Indic proper nouns in a 4.14 s FLEURS clip; all engines affected, small models halve CER. Mitigated by first-class manual editing + optional `initial_prompt`. Evidence: `m2/results/asr_outlier_analysis.md`. |
| 3 | whisper.cpp word timestamps | **Resolved by explicit restriction**: `-wt` is a probability threshold, `-owts` needs a macOS font; fallback declares `word_timestamps=False` and produces segment-level captions. Evidence: `m2/results/whisper_cpp_timestamp_probe.md`. |
| 4 | First-class manual caption editing | **Implemented** in `zkr.captions` and `zkr caption` CLI, with undo and provenance. |
| 5 | Full 60 s final acceptance render | **Passed**: see §3. |

**Additional M2 defect found and fixed:** `m1/scripts/build_fixtures.py` concatenated silence before speech in the synthetic video fixtures. Fixed concat order, regenerated both video fixtures and manifest SHA256, refreshed M1 offline chain evidence (6/6 assertions pass), and improved `zkr.captions` to raise an actionable error when ASR returns no segments. Fixture speech WAVs were unchanged, so M1 ASR bake-off numbers remain valid.

---

## 3. 60-second final acceptance (`m2/results/acceptance_60s.json`)

Input: `m1/fixtures/video/synthetic_16x9_60s.mp4` (60.0 s, 1280×720, FLEURS Arabic speech + exact 2 s silences), `--language ar`, output 1080×1920 @30 fps, offline, no agent/API key.

| Stage | Measured |
| --- | --- |
| Probe | 60.0 s, 1280×720 + AAC |
| Silence cut plan | 11 silences (10 × 2 s exact + 0.0–1.0 s quiet lead-in); 28.87 s kept speech |
| ASR (`faster-whisper-base` int8) | 2 segments / 12 words, offline |
| Captions | 2 Arabic RTL cards + `subtitles.srt` + `transcript.txt` |
| Audio master | **-14.0 LUFS / -3.0 dBTP**, `ok: true` |
| Chrome clipped-PNG capture | 867 frames, **62.817 s (13.8 fps)** at 1080×1920 |
| Final MP4 | 1080×1920 H.264 `yuv420p`, AAC 48 kHz stereo, 4.06 MB, 28.87 s |
| QA | **9/9 assertions pass**: video_h264, resolution_matches_render, pix_fmt_yuv420p, audio_aac_48k, loudness_within_1_lufs, true_peak_ok, safe_zone_ok (0 pixels in bottom/left/right danger zones), srt_exists, txt_exists |

Visual verification: `m2/results/acceptance_frame.jpg` — 16:9 source pillarboxed on obsidian 9:16 canvas with clean Arabic RTL caption in the safe zone.

---

## 4. Test results

```powershell
cd C:\Users\admin\Documents\ZKR-Studio
.\.venv\Scripts\python.exe -m pytest -q m1\tests m2\tests
```

**26 passed** (M1: 13, M2: 13). M2 tests cover contracts/workspace/lock/undo, probe/cut/audio master, offline ASR adapters (real fixtures), caption chunking/manual edits/undo/exports, preview/final compositing, safe-zone pixel checks, CLI JSON surface and exit codes.

---

## 5. Limitations and remaining risks

- **No desktop UI yet** (M3). M2 is a CLI + Python package; caption editing is via `zkr caption` commands and JSON contracts.
- **Darija accuracy remains unmeasured** (no labelled Darija transcript set); manual correction is first-class.
- **Idle-machine frame benchmark still blocked** by the user's unrelated Remotion render; all M2 measurements include that CPU contention (conservative).
- **16:9 → 9:16 uses obsidian pillarbox, not face-aware crop** (M5).
- **Compositor currently renders captions over source footage**, without animated transitions, hook cards, B-roll or cut-out effects (M5).
- **zkr/render/node_modules is local** (pinned `puppeteer-core@25.15.0`); `npm ci` required on a clean clone.
- **Licence registry** unchanged from M1; no new third-party runtime dependencies introduced.

---

## 6. Recommended next steps

1. Owner review/merge order: PR #1 (M0/M1) → PR #2 (README) → PR #3 (M2).
2. Pause unrelated background renders once and run `m1/scripts/frame_bench.py` to record an idle baseline (GO condition 1 closure).
3. M3: dark desktop UI (ADR-005) over the local API with stage gates, caption editor RTL support and model manager.
4. M4: unify CLI / local API / MCP agent bridge with per-project locking across agents.
