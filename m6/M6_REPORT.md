# ZKR Studio — M6 Audio Intelligence Report

| Field | Value |
| --- | --- |
| Date | 2027-01-01 |
| Branch | `m6/audio-intelligence` (based on `m5/creative-video-intelligence`, PR #6 open) |
| Architecture | `docs/decisions/ADR-010-m6-audio-intelligence.md`, `m6/M6_DESIGN.md`, `m6/M6_BENCHMARK_PLAN.md` |
| Tests | **67/67 passed** (M1 13 + M2 13 + M3 4 + M4 11 + M5 11 + M6 15) |

## 1. Research and licence audit (before implementation)

- **Denoise:** DeepFilterNet v0.5.6 standalone Windows binary `deep-filter.exe` (**25.7 MB**, code/model dual Apache-2.0 OR MIT), presets via `--atten-lim-db` 15/35/100. PyTorch `deepfilternet` and native RNNoise builds rejected (hundreds of MB or native toolchain). Deterministic FFmpeg `afftdn` fallback ships with zero model download.
- **TTS:** `sherpa-onnx==2.0.4` (Apache-2.0) + `onnx==1.20.1` (MIT) for ONNX runtime; `kokoro-int8-multi-lang-v1_1` (Apache-2.0, 140.3 MB) for English/French with US-English lexicon (Apache-2.0, 6.1 MB) and CC0 French lexicon `smile-forge/kokoro-lexicons-fr-de` (1.3 MB); `Messam174/tiny-voca-arabic-TTS-saudi` ONNX + CATT diacritizer + Apache-2.0 frontend (109.0 MB) for Arabic MSA. No PyTorch is required; `piper-tts` (GPL-3.0-or-later), `OHF-Voice/piper1-gpl`, `espeakng`/`phonemizer` (GPL) and `kokoro-onnx` (GPL deps) were excluded.
- **Voice cloning:** XTTS-v2, Chatterbox, F5-TTS and Fish Speech rejected on CPU/RAM (3–5 GB + PyTorch) or non-permissive weights. No cloning synthesis model is bundled. Fish Audio remains strictly optional external.
- **Darija:** no native Moroccan Darija voice with a verified licence and feasible CPU footprint was found; Arabic MSA is used as best-effort only with a custom pronunciation dictionary. Native Darija TTS is **not claimed**.
- **Dataset provenance:** Kokoro and Tiny-Voca model cards are Apache-2.0; training dataset provenance is unspecified in their releases and is recorded honestly in `m1/licences/registry.json` (now 42 entries).

## 2. Implemented features

| Capability | Implementation |
| --- | --- |
| Optional denoise | `zkr/m6/denoise.py`: `light`/`balanced`/`strong` presets, deterministic FFmpeg engine or opt-in DeepFilterNet binary, original preserved as `audio/original.wav`, processed copy `audio/denoised.wav`, optional loudness makeup capped to keep true peak ≤ -1 dBTP, `audio/denoise_report.json` + provenance |
| Local multilingual TTS | `zkr/m6/tts.py`: provider-independent interface (`available`, `voices`, `synthesize`), Tiny-Voca Arabic (direct module loading bypasses PyTorch-only `__init__`), Kokoro English/French via sherpa-onnx, custom `design/pronunciation.json`, speed/voice controls, AI-generated metadata and timeline insertion |
| Responsible voice profiles | `zkr/m6/voice_profiles.py`: local consent-gated registry (`<workspace>/voice-profiles/`), explicit `consent_confirmed=true` + statement + purpose, impersonation blocklist, rename/delete with sample cleanup, no upload, no automatic cloning from imported media |
| Desktop UI | Focused Denoise, TTS and Voice Profiles workspaces in the M3 dark obsidian RTL shell; original/processed A/B audio preview, generated segment list/playback, consent checkbox and profile deletion |
| M4 service parity | Capability manifest extended **46 → 57** (19 read / 38 write); CLI (`zkr --json capabilities`), FastAPI (`/api/audio/*`, `/api/projects/{id}/denoise-report|tts/*|audio/*`, `/api/voice-profiles*`) and MCP stdio share identical schemas; raw voice samples and profile mutations are never exposed over read-only MCP |

## 3. Benchmark results (`m6/results/benchmark.json`)

Reproduced on HP EliteBook 845 G8 with 5 s deterministic noisy speech (`m6/results/spike_noisy_5s.wav`, seed 42), under ~96% unrelated CPU load:

| Stage | Wall time | Peak RSS |
| --- | --- | --- |
| probe / plan_cut / extract_audio / audio_master | 0.60 / 0.58 / 0.55 / 1.43 s | ≤ 99 MB |
| denoise FFmpeg light / balanced / strong | 1.59 / 1.55 / 1.52 s (RTF 0.10) | ≤ 68 MB |
| denoise DeepFilterNet balanced | 2.97 s (RTF 0.38) | 85.8 MB |
| TTS Arabic (first CATT load + ONNX) | 2.31 s | 202.6 MB |
| TTS English / French (first Kokoro load) | 11.85 / 9.85 s | 522.6 / 462.6 MB |
| voice profile create/rename/delete | 0.013 s | 196.4 MB |

- Denoise preserves exact duration and produces no clipping; loudness deviation ≤ 0.8 LUFS after makeup; FFmpeg denoise WAV SHA256 is **identical on repeated runs**.
- Generated speech RMS: Arabic 0.0886, English 0.0432, French 0.0420 (24 kHz mono), all tagged `ai_generated: true`.
- Total model + binary disk: **304.4 MB** (25.7 MB DeepFilterNet + 169.7 MB Kokoro + 109.0 MB Tiny-Voca/CATT).
- Total benchmark time 34.82 s, peak stage RSS 522.6 MB (one process holds CATT + Tiny-Voca + Kokoro + lexicon; well within 15.3 GB RAM).

## 4. Verified visual evidence

- `m6/results/screenshots/08-denoise-rtl.png` — Denoise workspace, preset/engine/makeup controls, before→after LUFS, true peak, RTF, original vs processed A/B players.
- `m6/results/screenshots/09-tts-rtl.png` — TTS workspace, Arabic text, language/voice/speed, generated AI-generated segment and timeline insertion.
- `m6/results/screenshots/10-profiles-rtl.png` — Voice Profiles workspace, explicit consent checkbox, created local profile and delete action.
- Real Chrome interaction test (`m6/tests/test_m6_ui_browser.py`) verifies all three workspaces end-to-end with zero console/HTTP errors, RTL layout, no horizontal overflow and no unnamed buttons.

## 5. Environmental issue (documented, not worked around by weakening security)

Windows **Smart App Control** (On/enforcement) continues to block the unsigned `.venv\Scripts\python.exe` (CodeIntegrity 3118/3077). No system security setting was changed. The verified non-invasive command uses the pinned managed CPython 3.12 interpreter with the project's site-packages on `PYTHONPATH` (exact commands in `m5/M5_REPORT.md` §5):

```powershell
& $py -m pytest -q m1\tests m2\tests m3\tests m4\tests m5\tests m6\tests
```

## 6. Known limitations

- No native Darija TTS; `ary` uses the Arabic MSA voice as best-effort with dictionary overrides and a visible UI warning.
- Kokoro French lexicon covers Common Voice vocabulary; unknown words are skipped by sherpa-onnx with an OOV warning. `design/pronunciation.json` can supply missing words.
- Mixed Arabic/Latin text: the Arabic front end reads Arabic phonemes only; split by language or add dictionary entries for brand names.
- Denoise makeup is capped at ±12 dB and can leave up to ~1 LUFS deviation on heavy DeepFilterNet attenuation; true peak remains ≤ -1 dBTP.
- No cloning synthesis model is bundled; consent profiles are real local backend state ready for an owner-supplied authorised engine later.
- PR #6 (M5) was open at M6 start; merge #6 before #7.
- Idle-machine frame benchmark remains blocked by the unrelated Remotion render in `My Videos` (~96% CPU); all M6 numbers include that contention.

## 7. Next milestone

M7: packaging/installer, final end-to-end acceptance and optional owner-supplied voice-cloning adapter.
