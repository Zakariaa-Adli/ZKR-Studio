# ADR-004 — Storage, cache and hardware resource budgets

| Field | Value |
| --- | --- |
| Status | Accepted (M1) |
| Date | 2026-12-29 |
| Evidence | `m1/results/runtime_report.json`, `m1/results/frame_bench.json`, `m1/models/download_manifest.json` (when present), `m1/results/chain/chain_summary.json` |

## Context

HP EliteBook 845 G8: Ryzen 5 PRO 5650U (6C/12T), 15.3 GB usable RAM, integrated Radeon iGPU (no CUDA), C: drive with **65.4 GB free at M1 start** (79.4 GB at M0 research; other system activity reduced it). Heavy stages (ASR, Chrome capture, x264 encode) must never run concurrently in MVP.

## Measured sizes (M1)

| Artefact | Measured size |
| --- | --- |
| `faster-whisper-base` model directory | 141 MB (upstream) |
| `faster-whisper-small` model directory | 463.7 MB (upstream) |
| `ggml-base-q5_1.bin` / `ggml-small-q5_1.bin` | 56.9 MB / 181.3 MB |
| `whisper-bin-x64.zip` (CPU binary) | 8.7 MB |
| OFL fonts (2 files + 2 licence texts) | ~1.1 MB |
| Chrome frame JPEG @ 360×640 / 720×1280 / 1080×1920 | 9.7 KB / 23.0 KB / 36.1 KB avg |
| Peak RSS, Chrome capture (Node + Chrome tree) | 535.4–569.0 MB |
| Peak RSS, full offline 30 s chain (all stages serialized) | 879.7 MB |
| FFmpeg/ASS lite 10 s 1080×1920 veryfast CRF23 output | 6.87 MB (2.42 s, 541.8 MB RSS) |
| FFmpeg audio cleanup / loudnorm pass1 / pass2 (30 s) | 1.17 s / 4.65 s / 3.88 s; peak RSS ≤ 100.6 MB |
| FFmpeg draft encode 720×1280 veryfast CRF23 (30 s) | 10.13 s, 784.1 MB RSS, 5.27 MB |
| FFmpeg final encode 1080×1920 medium CRF18 (30 s) | 49.97 s, 1761.7 MB RSS, 35.29 MB |

## Derived budgets (measured + extrapolated)

| Clip length | Frames @30fps | Frame cache (final JPEG) | Draft cache (720×1280) | Final MP4 (CRF18, high-entropy synthetic source) |
| --- | --- | --- | --- | --- |
| 60 s | 1,800 | ~63.5 MB | ~40 MB | ~70 MB |
| 180 s (3 min) | 5,400 | ~190 MB | ~121 MB | ~210 MB |

Encode time scales ~1.67× realtime at final quality on this CPU; Chrome capture adds ~2.36 min per 60 s, giving ~4.0 min total per 60 s before ASR — comfortably under the 8 min MVP target.

## Decision

1. **One heavy stage at a time** — ASR model released before Chrome capture; Chrome closed before final encode; strict cancellation and cleanup on failure.
2. **Managed cache root** (`<workspace>/cache/`) with content-hash frame keys `(timelineHash, frameIndex, resolution, rendererVersion)`; auto-purge frames older than 7 days or when project cache exceeds 1 GB, with user-visible storage status.
3. **Disk preflight**: require ≥ 5 GB free on the workspace drive before final render; fail fast with a structured error and cleanup advice.
4. **Model acquisition consent**: show model name, exact size (up to 464 MB for small), licence and SHA256 before download; store models outside project folders in a shared model cache with `download_manifest.json`.
5. **RAM ceiling per stage (MVP guardrails)**: ASR ≤ 2.5 GB, Chrome capture ≤ 1.5 GB, FFmpeg encode ≤ 2.0 GB (measured 1.76 GB for medium CRF18 1080×1920); total peak target < 4 GB (hard MVP acceptance ceiling 6 GB).
6. **Resolution ladder** per ADR-003: proxy 360×640 → draft 720×1280 → final 1080×1920; discard proxy/draft frames after approval to bound disk usage.
7. **No ProRes/CapCut intermediate in MVP** (ProRes 4444 overlays are large and slow); deferred to M7 with explicit disk warning.

## Consequences

- Positive: a 3 min project plus base ASR models uses well under 1.5 GB of the 65.4 GB free; CPU-only operation remains responsive.
- Negative: strict serialization increases wall-clock time versus parallel pipelines, but avoids OOM on 15.3 GB RAM.
- Risk: future models (e.g. larger multilingual ASR or local TTS) can exceed these budgets; each must pass a benchmark before adoption.
