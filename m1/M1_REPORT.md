# ZKR Studio — M1 Feasibility Spike Report

| Field | Value |
| --- | --- |
| Date | 2026-12-29 |
| Milestone | M1 — 5-day feasibility spike (research report §14) |
| Repository | `C:\Users\admin\Documents\ZKR-Studio` (local commits only; nothing pushed/published) |
| Target machine | HP EliteBook 845 G8 · Windows 11 Pro 26200 · Ryzen 5 PRO 5650U (6C/12T) · 15.3 GB RAM · ~62.8 GB free at M1 end |
| Recommendation | **GO (conditional)** for M2 core pipeline MVP |

---

## 1. Decision: GO (conditional)

The offline MVP is technically feasible on this machine. All M1 exit criteria from `ZKR_STUDIO_RESEARCH.md` §14.2 are met with measured evidence:

- [x] One-command reproducible isolated environment (`uv sync --locked` + local `npm ci`), no global installs, no changes to existing Python environments.
- [x] Licence-clean speech and video fixtures with SHA256, source URLs and attribution.
- [x] Full offline end-to-end chain (30 s 1080×1920 fixture): probe → silence cut → transcription → captions/SRT → Chrome-rendered frames → audio cleanup/loudness → muxed H.264/AAC MP4 → QA. **All 6 automated assertions pass.**
- [x] Measured ASR wall time, accuracy, RAM and disk across 4 model/engine configurations (36 exact runs + 2 qualitative Darija runs, 0 errors).
- [x] Measured Chrome frame capture throughput, RAM and perceptual determinism.
- [x] Measured FFmpeg loudness (`-14.0 LUFS`, `-2.9 dBTP`) and x264 encode times/sizes.
- [x] Five ADRs written; licence registry seeded and verified; automated test suite **13/13 passed**; clean-room scan passed.
- [x] `My Videos`, profile repository, XAMPP and unrelated projects untouched.

**Conditions for M2 entry** (see §9): Darija accuracy is still unmeasured, Chrome throughput varies under CPU contention, and `whisper.cpp` word timestamps are not yet validated. M2 must treat manual caption editing as first-class, re-benchmark on an idle machine, and validate `-wt` before using whisper.cpp as a word-timed fallback.

---

## 2. Deliverables vs research report §14.1

| # | Research task | M1 evidence |
| --- | --- | --- |
| 1 | Runtime compatibility report + `ADR-001` | `m1/results/runtime_report.json` / `.md`, `pyproject.toml`, `uv.lock`, `docs/decisions/ADR-001-runtime-and-dependency-policy.md` |
| 2 | Licence-clean fixtures + manifest | `m1/fixtures/fixture_manifest.json`, `m1/fixtures/speech/` (10 WAVs), `m1/fixtures/video/` (2 MP4s), `m1/scripts/build_fixtures.py` |
| 3 | ASR bake-off + `ADR-002` | `m1/results/asr/asr_bench.json` / `.md`, `docs/decisions/ADR-002-transcription-engine-and-default-models.md` |
| 4 | Chrome frame-capture benchmark + `ADR-003` | `m1/results/frame_bench.json`, `m1/bench-render/`, `m1/assets/fonts/`, `docs/decisions/ADR-003-renderer-path.md` |
| 5 | Audio loudness + FFmpeg encode verification | `m1/results/audio_bench.json`, `m1/results/audio/` |
| 6 | Hardware resource budget + `ADR-004` | `m1/results/chain/chain_summary.json`, `m1/models/download_manifest.json`, `docs/decisions/ADR-004-storage-cache-and-resource-budgets.md` |
| 7 | Desktop shell decision + `ADR-005` | `m1/results/runtime_report.json`, `docs/decisions/ADR-005-desktop-shell-decision.md` |
| 8 | Licence registry + licence-clean fonts | `m1/licences/registry.json`, `m1/assets/fonts/fonts_manifest.json` + OFL-1.1 texts |
| 9 | Go/No-Go + automated reproducible tests | This report, `m1/scripts/spike_chain.py`, `m1/tests/test_m1.py` (13 passed) |

---

## 3. Runtime compatibility (ADR-001)

- **Python:** default system 3.15.0 and uv-managed 3.14.7 untouched. Project-local `.venv` uses **managed CPython 3.12.14** via `uv sync --locked` (`requires-python = "==3.12.*"`). 35 packages installed, all pinned in `uv.lock`.
- **Node:** v24.21.0 / npm 11.19.0; `puppeteer-core@25.15.0` installed locally in `m1/bench-render/node_modules` (`package-lock.json`).
- **FFmpeg/FFprobe:** 9.1-full_build (Gyan), GPL-configured; all 9 required filters and all 3 required encoders verified present. External process only; not redistributed.
- **Chrome:** 159.0.8154.113; WebView2 runtime present; Rust/cargo absent.
- **Two critical dependency findings caught by the spike:**
  1. `faster-whisper==1.1.0` imports `requests` without resolving it under `uv` → pinned `requests==2.32.5`.
  2. `av==19.1.0` removed `metadata_errors` used by `faster-whisper`, while `av==14.4.0` has no cp312 Windows wheel (source build blocked by Application Control policy) → pinned **`av==16.1.0`** with cp312 win_amd64 wheel; verified real Arabic transcription.

---

## 4. Licence-clean fixtures

Provenance recorded in `m1/fixtures/fixture_manifest.json` with SHA256 for every file.

| Source | Licence | Used for |
| --- | --- | --- |
| `google/fleurs` validation (ar_eg, fr_fr, en_us) | CC-BY-4.0 | 9 real human speech clips, 4.14–10.92 s, exact transcripts |
| `anasmoutaoikil/Moroccan-Darija-ASR-Wikipedia` (`ary_wiki_0010.ogg`, first 25 s) | CC-BY-SA-4.0 | 1 real human Darija clip, qualitative only (no verbatim transcript) |
| FFmpeg `testsrc2` + `anullsrc` + FLEURS speech | Generated locally | `synthetic_9x16_30s.mp4` (1080×1920) and `synthetic_16x9_60s.mp4` (1280×720), with exact 2.0 s silence windows at 4–6 s, 10–12 s, … |

No reference-repo source, copy, fonts, SFX, images or templates were used. Fonts for the render benchmark were fetched directly from upstream `google/fonts` OFL directory with OFL-1.1 licence texts shipped (`m1/assets/fonts/`).

---

## 5. ASR engine bake-off (ADR-002)

Full table: `m1/results/asr/asr_bench.md`. Offline enforced (`HF_HUB_OFFLINE=1`, invalid proxy, local model paths). 36 successful exact runs + 2 qualitative Darija runs, 0 errors.

| Engine / model | Model size | ar CER / RTF / RSS | fr CER / RTF / RSS | en CER / RTF / RSS |
| --- | --- | --- | --- | --- |
| faster-whisper int8 · base | 141 MB | 0.000 / 0.30 / 298 MB | 0.115 / 0.35 / 308 MB | 0.170 / 0.41 / 304 MB |
| faster-whisper int8 · small | 464 MB | 0.000 / 0.82 / 670 MB | 0.053 / 0.94 / 666 MB | 0.071 / 1.12 / 684 MB |
| whisper.cpp q5_1 · base | 57 MB | 0.000 / 0.37 / 215 MB | 0.118 / 0.39 / 215 MB | 0.157 / 0.43 / 214 MB |
| whisper.cpp q5_1 · small | 181 MB | 0.000 / 1.12 / 484 MB | 0.073 / 1.22 / 482 MB | 0.077 / 1.35 / 481 MB |

**Decision:** `faster-whisper-base` int8 is the MVP default (word timestamps, ~0.3–0.4× realtime, ~300 MB RSS, 141 MB model); `faster-whisper-small` is an opt-in quality upgrade; `whisper.cpp base-q5_1` is the native-binary fallback (word-timestamp support to be validated in M2). Darija produced coherent Arabic script on real human speech, but **no exact transcript exists — Darija accuracy is unmeasured**.

---

## 6. Chrome frame-capture benchmark (ADR-003)

300 frames (10 s @ 30 fps) per resolution, local OFL fonts, pure `frame(t)` scene, CDP JPEG quality 85.

| Tier | Best measured | Worst measured (under CPU contention*) | 60 s prediction |
| --- | --- | --- | --- |
| Proxy 360×640 | 23.40 fps (1.28 min) | 11.39 fps (2.63 min) | 1.28–2.63 min |
| Draft 720×1280 | 19.72 fps (1.52 min) | 7.82 fps (3.84 min) | 1.52–3.84 min |
| Final 1080×1920 | 12.69 fps (2.36 min) | 5.98 fps (5.02 min) | 2.36–5.02 min |

\* An unrelated Remotion render in `My Videos` was active on this CPU during later runs (process command line verified; left untouched). Even worst-case capture remains within the ≤8 min MVP target; encode adds ~1.7 min/60 s.

- Peak RSS (Node + Chrome tree): **535–569 MB**.
- Determinism: **3/3 sample frames perceptually identical** (0 pixels >30 RGB delta, mean abs diff ≤0.0001). 2/3 byte-identical SHA256; one differed only by JPEG DCT rounding (<1 LSB) from prior paint state — determinism is therefore checked perceptually in the automated test, not by raw JPEG hash.
- FFmpeg/ASS lite comparison: 2.29–14.03 s/10 s (same contention variance); faster but weaker typography/motion. Kept as documented fallback.

---

## 7. Audio loudness and FFmpeg encoding verification

| Check | Result |
| --- | --- |
| Cleanup chain (`highpass=80,acompressor,afftdn`, 30 s) | 1.17 s, 23.6 MB RSS |
| Two-pass `loudnorm -14 LUFS / -1.0 dBTP` | pass1 4.65 s, pass2 3.88 s; master **-14.8 LUFS / -1.0 dBTP** |
| +6 dB hot-input robustness | **-13.6 LUFS / -2.0 dBTP** (within ±1 LUFS) |
| Draft encode 720×1280 veryfast CRF23 (30 s) | 10.13 s, 784.1 MB RSS, 5.27 MB |
| Final encode 1080×1920 medium CRF18 (30 s) | 49.97 s, 1761.7 MB RSS, 35.29 MB |
| Required filters/encoders | `afftdn`, `ebur128`, `loudnorm`, `sidechaincompress`, `silencedetect`, `ass`, `subtitles`, `zscale`, `tonemap`, `libx264`, `aac`, `prores_ks` — all present |

---

## 8. Offline end-to-end chain (§14.2 exit criterion)

`m1/scripts/spike_chain.py --asr faster-whisper --model faster-whisper-base` on `synthetic_9x16_30s.mp4`, with network disabled via invalid proxy + `HF_HUB_OFFLINE=1`, no agent, no API key, no paid service:

| Stage | Measured |
| --- | --- |
| probe + silence cut plan | detected 5 exact 2 s silence windows; 14.435 s kept audio |
| extract + ASR (base int8, `ar`) | `faster-whisper-base`, exact model load + inference measured in `chain_summary.json`; Arabic segment transcript and `subtitles.srt` written |
| audio cleanup + loudnorm | -14.0 LUFS / -2.9 dBTP |
| Chrome render (1080×1920, 30 fps) | timeline-driven frames from actual ASR output |
| encode/mux | 1080×1920 H.264 `yuv420p`, AAC 48 kHz stereo, `+faststart` |
| safe-zone QA (bottom 20%, sides 8% from 25% height) | 0 danger-zone non-background pixels (pass) |

- **All 6 chain assertions pass** (`offline_run`, `mp4_verified`, `silence_cut_found`, `loudness_ok`, `safe_zone_ok`, `srt_written`).
- Total measured pipeline time: **56.2–107.9 s** across runs (CPU contention variance); peak stage RSS **879.7 MB**.
- Visual verification: rendered Arabic RTL caption frame inspected; correct shaping, legibility and safe-zone placement.

---

## 9. Hardware resource budget (ADR-004)

| Resource | Measured / budget |
| --- | --- |
| Models (downloaded with SHA256 manifest) | **851.7 MB total** (fw base 141 MB, fw small 464 MB, cpp base 57 MB, cpp small 181 MB, binary 8.7 MB) — MVP needs only 141 MB |
| Frame cache (final JPEG 36.1 KB avg) | 60 s ≈ 63.5 MB; 180 s ≈ 190 MB |
| Peak RSS | Chrome capture 535–569 MB; FFmpeg final encode 1762 MB; full serialized chain 880 MB; guardrail <4 GB, hard ceiling 6 GB |
| Disk | **62.8 GB free** at M1 end (started 79.4 GB at M0; unrelated system activity + ~1.4 GB M1 downloads/outputs). Preflight threshold: refuse final render below 5 GB free |
| Wall clock (60 s final, excl. ASR) | ~4.0–6.7 min under contention (capture 2.36–5.02 min + encode ~1.67 min) |

Policy: one heavy stage at a time, content-hash frame cache, proxy/draft purge after approval, models in a shared consent-managed cache, explicit consent screen showing name/size/licence/SHA256.

---

## 10. Desktop shell decision (ADR-005)

Evidence: Chrome 159 present, WebView2 runtime present, Rust/cargo absent, FastAPI/uvicorn/pywebview extras resolved in `uv.lock`.

**Decision:** MVP local web UI (dark ZKR theme, RTL/LTR) served by FastAPI/uvicorn bound to `127.0.0.1` with session token and CORS off, opened as a Chrome app window by a thin Python launcher. Keep frontend portable to `pywebview`/WebView2 later; defer Tauri (would require Rust toolchain installation with no MVP benefit).

---

## 11. Automated reproducible tests

```powershell
cd C:\Users\admin\Documents\ZKR-Studio
uv sync --locked
cd m1\bench-render; npm ci
cd ..\..
.\.venv\Scripts\python.exe m1\scripts\runtime_probe.py
.\.venv\Scripts\python.exe m1\scripts\download_models.py          # explicit consent; 851.7 MB
.\.venv\Scripts\python.exe m1\scripts\build_fixtures.py
.\.venv\Scripts\python.exe m1\scripts\audio_bench.py
.\.venv\Scripts\python.exe m1\scripts\frame_bench.py
.\.venv\Scripts\python.exe m1\scripts\asr_bench.py
.\.venv\Scripts\python.exe m1\scripts\spike_chain.py --asr faster-whisper --model faster-whisper-base
.\.venv\Scripts\python.exe -m pytest -q m1\tests\test_m1.py
```

**Result: 13 passed in 4.12s** (runtime, fixture hashes, audio loudness/encode, frame benchmark/determinism, ASR bake-off, offline chain, five ADRs, licence registry, clean-room scan).

---

## 12. Limitations and unresolved risks

1. **Darija accuracy unmeasured.** Real human Darija produced Arabic script, but no verbatim reference transcript was available; no CER/WER claim is made. M2 must evaluate with a labelled Darija set and keep manual caption editing first-class.
2. **Clean read-speech bias.** FLEURS is broadcast-style reading; CER 0.0 on Arabic does not predict spontaneous speech, noise, accent variety or code-switching accuracy.
3. **Short-clip ASR outlier.** `fleurs_en_us_02` (4.14 s) had high WER across every engine/test; needs investigation with more short clips in M2.
4. **CPU contention variance.** An unrelated Remotion render in `My Videos` ran concurrently during later benchmarks. Chrome capture varied 5.98–12.69 fps at 1080×1920 and ASS lite 2.29–14.03 s; re-run `frame_bench.py` on an idle machine for a clean baseline.
5. **JPEG determinism.** Byte-identical SHA256 is not guaranteed across paint histories; M2 golden-frame tests must use perceptual pixel diff (already implemented in M1).
6. **whisper.cpp word timestamps unvalidated.** M1 ran it with `--no-timestamps`; validate `-wt` before using it as a full word-timed fallback.
7. **Safe-zone scope.** M1 checked a reels-like subset (bottom 20%, sides 8% from 25% height); full TikTok/Reels/Shorts/YouTube overlay presets belong to M2.
8. **No full 60 s final render was executed end-to-end.** Projections for 60 s combine measured 30 s chain + measured Chrome/encode rates; M2 must run a full 60 s acceptance render.
9. **Licence caveat.** Model repository cards are MIT (weights upstream OpenAI Whisper MIT), but per-weight provenance should be re-verified before any public redistribution. `My Videos` brand tokens are the user's own brand guidelines; no assets were copied from it.
10. **Disk caches are gitignored** (`m1/models`, `m1/fixtures/downloads` ~590 MB, `.venv`, `node_modules`); `m1/fixtures/downloads/` can be deleted after fixture regeneration is no longer needed, but `download_models.py` cache is required for offline reruns.

---

## 13. Conditions for proceeding to M2

1. Re-run `frame_bench.py` when the machine is idle and record the clean baseline; confirm final capture ≥ 8 fps at 1080×1920 (≥ 4 min for 60 s).
2. Add a labelled Darija speech evaluation set (CC0/CC BY) before claiming Darija caption accuracy; ship manual correction as a core UI feature regardless.
3. Validate `whisper.cpp -wt` word timestamps or explicitly restrict the fallback to segment-level captions.
4. Keep all dependency pins (`av==16.1.0`, `requests==2.32.5`) and the licence registry in CI; add an import/decode smoke test.
5. M2 first deliverable: versioned project contracts + stage runner + CLI, then desktop UI (ADR-005) and compositor integration (ADR-003) with ASR adapter (ADR-002).

**Recommendation: GO (conditional) to M2. No product implementation was started during M1; no push, publish or deployment occurred.**
