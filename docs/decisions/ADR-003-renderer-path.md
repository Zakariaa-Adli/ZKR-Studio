# ADR-003 — Renderer path and resolution ladder

| Field | Value |
| --- | --- |
| Status | Accepted (M1) |
| Date | 2026-12-29 |
| Evidence | `m1/results/frame_bench.json`, `m1/results/frames/*.jpg` |

## Context

ZKR Studio needs deterministic, RTL-correct Arabic captions on a CPU-only laptop. Two candidate paths from the research report: (1) Chrome headless compositor evaluating a pure `frame(t)` function, (2) FFmpeg + ASS lite renderer. The ≤8-minute target for a 60 s 1080×1920 final render had to be verified, along with output determinism and peak RAM.

## Decision

**Adopt the Chrome compositor as primary renderer** with a proxy → draft → final ladder; keep the FFmpeg/ASS lite renderer as an optional fast path/fallback.

| Tier | Resolution | Measured capture rate (300 frames) | Predicted 60 s capture |
| --- | --- | --- | --- |
| Proxy | 360×640 | 23.40 fps | 1.28 min |
| Draft | 720×1280 | 19.72 fps | 1.52 min |
| Final | 1080×1920 | 12.69 fps | 2.36 min |

Measured peak RSS of the whole Node+Chrome process tree: **536.8 MB**; determinism check: **3/3 re-rendered frames byte-identical (SHA256)** at final resolution. FFmpeg/ASS lite 10 s 1080×1920: **2.42 s** (predicted 0.24 min for 60 s), but limited typography/motion and a separate caption layout engine.

Implementation rules:
- Single source of truth: timeline JSON + `frame(t)`; no wall-clock CSS animations, no timers.
- Local OFL fonts loaded from content-hashed files, verified SHA256 (`m1/assets/fonts/fonts_manifest.json`): IBM Plex Sans Arabic Regular + Inter Variable, fetched from upstream `google/fonts` with OFL-1.1 licence texts.
- Capture via CDP `Page.captureScreenshot` (JPEG quality 85), 1 browser instance, 1 active page on this 15.3 GB machine; worker pool capped at 1–2 tabs in M2.
- Frame cache keyed by `(timelineHash, frameIndex, resolution, rendererVersion)`.

## Consequences

- Positive: 2.36 min capture for 60 s final leaves comfortable headroom under the 8 min budget (encode adds ~1–2 min). Arabic RTL shaping visually verified on a rendered frame. Deterministic output enables golden-frame regression tests.
- Negative: requires Chrome (or compatible CDP browser) at runtime; browser capture is ~10× slower than ASS but provides the ZKR visual system.
- Fallback: if Chrome is unavailable or capture fails on a future machine, FFmpeg/ASS lite path keeps the MVP functional (declared separately in M2).
