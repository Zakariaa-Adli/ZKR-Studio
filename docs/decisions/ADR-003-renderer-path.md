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

| Tier | Resolution | Best measured (300 frames) | Worst measured under CPU contention* | Predicted 60 s capture (best → worst) |
| --- | --- | --- | --- | --- |
| Proxy | 360×640 | 23.40 fps (1.28 min) | 11.39 fps (2.63 min) | 1.28 → 2.63 min |
| Draft | 720×1280 | 19.72 fps (1.52 min) | 7.82 fps (3.84 min) | 1.52 → 3.84 min |
| Final | 1080×1920 | 12.69 fps (2.36 min) | 5.98 fps (5.02 min) | 2.36 → 5.02 min |

\* An unrelated Remotion render in `My Videos` was active on the same CPU during later benchmark runs (verified via process command line; left untouched). Even under contention, 60 s final capture stays under the 8 min budget, though encode adds ~1.7 min. Re-run `frame_bench.py` on an idle machine for a clean baseline before M2.

Measured peak RSS of the whole Node+Chrome process tree: **535–569 MB**. Determinism: **3/3 re-rendered frames perceptually identical** at final resolution (`mean_abs_diff ≤ 0.0001`, `0` pixels with >30 total RGB delta); 2/3 were byte-identical SHA256, the third differed only by JPEG DCT rounding (<1 LSB) caused by prior paint state — so determinism is verified perceptually, not by raw JPEG hash. FFmpeg/ASS lite 10 s 1080×1920: **2.29–14.03 s** (same contention variance), but limited typography/motion and a separate caption layout engine.

Implementation rules:
- Single source of truth: timeline JSON + `frame(t)`; no wall-clock CSS animations, no timers.
- Local OFL fonts loaded from content-hashed files, verified SHA256 (`m1/assets/fonts/fonts_manifest.json`): IBM Plex Sans Arabic Regular + Inter Variable, fetched from upstream `google/fonts` with OFL-1.1 licence texts.
- Capture via CDP `Page.captureScreenshot` (JPEG quality 85), 1 browser instance, 1 active page on this 15.3 GB machine; worker pool capped at 1–2 tabs in M2.
- Frame cache keyed by `(timelineHash, frameIndex, resolution, rendererVersion)`.

## Consequences

- Positive: 2.36–5.02 min capture for 60 s final stays under the 8 min budget even with an unrelated render competing for CPU (encode adds ~1–2 min). Arabic RTL shaping visually verified on a rendered frame. Perceptually deterministic output enables golden-frame regression tests.
- Negative: requires Chrome (or compatible CDP browser) at runtime; browser capture is ~10× slower than ASS but provides the ZKR visual system.
- Fallback: if Chrome is unavailable or capture fails on a future machine, FFmpeg/ASS lite path keeps the MVP functional (declared separately in M2).
