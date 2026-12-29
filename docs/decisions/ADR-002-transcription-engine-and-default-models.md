# ADR-002 — Transcription engine and default models

| Field | Value |
| --- | --- |
| Status | Accepted (M1) |
| Date | 2026-12-29 |
| Evidence | `m1/results/asr/asr_bench.json`, `m1/results/asr/asr_bench.md`, `m1/models/download_manifest.json` |

## Context

MVP requires offline, CPU-only word-timed transcription in Arabic (MSA, Darija best-effort), French and English on the Ryzen 5 PRO 5650U (6C/12T, 15.3 GB RAM), with no mandatory paid API and no mandatory AI agent. Candidate engines: `faster-whisper==1.1.0` (CTranslate2 int8, MIT) vs `whisper.cpp` release `b5907` win-x64 CPU (MIT), each on base and small models.

## Method

- 9 exact-transcript human speech fixtures from FLEURS validation (3 × ar_eg, fr_fr, en_us, 4.14–10.92 s), plus one 25 s real Moroccan Darija recording (CC BY-SA 4.0, article text not verbatim → qualitative only).
- Offline enforcement: `HF_HUB_OFFLINE=1`, invalid HTTP/HTTPS proxy (`127.0.0.1:9`), local model paths only.
- Each `faster-whisper` run in an isolated subprocess with `cpu_threads=6`, `compute_type=int8`, `beam_size=5`, `word_timestamps=True`; `whisper.cpp` run with `-t 6`, `--no-timestamps`, `--no-prints`.
- WER/CER computed after Unicode/Arabic orthographic normalisation (`m1/scripts/metrics.py`).

## Measured results (36 exact runs + 2 qualitative, 0 errors)

| Engine | Model | Size | Language | Mean CER | Mean WER | Mean RTF (inference/audio) | Mean peak RSS |
| --- | --- | --- | --- | --- | --- | --- | --- |
| faster-whisper int8 | base | 141 MB | ar / fr / en | 0.000 / 0.115 / 0.170 | 0.000 / 0.264 / 0.298 | 0.30 / 0.35 / 0.41 | 298–308 MB |
| faster-whisper int8 | small | 464 MB | ar / fr / en | 0.000 / 0.053 / 0.071 | 0.000 / 0.128 / 0.232 | 0.82 / 0.94 / 1.12 | 666–684 MB |
| whisper.cpp q5_1 | base | 57 MB | ar / fr / en | 0.000 / 0.118 / 0.157 | 0.000 / 0.258 / 0.298 | 0.37 / 0.39 / 0.43 | 214–215 MB |
| whisper.cpp q5_1 | small | 181 MB | ar / fr / en | 0.000 / 0.073 / 0.077 | 0.000 / 0.198 / 0.165 | 1.12 / 1.22 / 1.35 | 481–484 MB |

Darija qualitative: both `whisper.cpp` models produced Arabic-script output containing meaningful Moroccan Arabic phrases on the 25 s human recording (RTF 0.23 base / 0.60 small); **no exact transcript exists, so Darija accuracy is not claimed**.

## Decision

1. **MVP default: `faster-whisper==1.1.0` with `Systran/faster-whisper-base` (int8, CPU, 6 threads).** Fastest base-grade engine (RTF 0.30–0.41 → ~20 s inference for 60 s audio), emits word-level timestamps needed for karaoke-style captions, ~300 MB RSS, 141 MB model, slightly better French than whisper.cpp base.
2. **Opt-in quality upgrade: `Systran/faster-whisper-small` (int8).** Roughly halves French/English CER at ~2.7× inference time and ~2.2× RAM (~670 MB). Selectable per project; explicit consent for the 464 MB download.
3. **Native fallback: `whisper.cpp` `b5907` + `ggml-base-q5_1.bin` (57 MB model, 215 MB RSS).** Smallest footprint; avoids the Python ML stack if future wheel issues arise. In M1 it was run without word timestamps; M2 must validate `-wt`/word-timestamp output before using it as a full fallback, otherwise fall back to segment-level captions with a visible accuracy note.
4. **Language policy:** explicit language selection (auto/`ar`/`fr`/`en`) with auto-detection only as a suggestion; do not silently apply `--language ar` to French/English code-switching.
5. **Dependency pins required by this engine:** `av==16.1.0` (see ADR-001) and `requests==2.32.5`.

## Limitations and unresolved risks

- FLEURS is clean, read-aloud broadcast-style speech; all four engines reached **CER 0.0 on Arabic**. Spontaneous speech, overlap, noise and dialectal code-switching were **not** measured — real-world Arabic/Darija CER will be higher.
- The 4.14 s `fleurs_en_us_02` clip had high WER across all engines (0.4–0.8), dominating the English average; short-clip and punctuation variation must be investigated with more clips in M2.
- Darija accuracy remains **unmeasured** (unresolved risk); manual caption editing must remain first-class in the UI.
- CPU contention from unrelated background renders affects RTF; measurements were taken while an unrelated Remotion render was active on the same machine, so they are conservative.
- Model weight licences: repository/model cards are MIT, but weight provenance is upstream OpenAI Whisper (MIT); re-verify before any public redistribution.
