# M5 Benchmark Plan — HP EliteBook 845 G8

| Field | Value |
| --- | --- |
| Target | Ryzen 5 PRO 5650U (6C/12T), 15.3 GB RAM, 256 GB SSD, Windows 11 |
| Reproduce | `.venv\Scripts\python.exe m5\scripts\benchmark.py` |

## Measured research baseline (2026-12-30)

YuNet ONNX `face_detection_yunet_2023mar.onnx` (232,589 bytes, MIT) via OpenCV 5.1.0 headless:
| Fixture | Detection size | Mean latency | FPS | Score | Box (orig px) |
| --- | --- | --- | --- | --- | --- |
| Ada Lovelace portrait (2439×3504, PD) | 445×640 | 27.7 ms | 36.2 | 0.927 | [1091, 651, 357, 506] |
| Marie Curie portrait (1460×1984, PD) | 471×640 | 137.1 ms* | 7.3* | 0.937 | [422, 482, 547, 722] |
| Blank synthetic (320×480) | 320×480 | — | — | none | no false positive |

\* High variance from unrelated Remotion render in `My Videos` (~96% CPU); process peak RSS **99.4 MB**.

## Budgets to verify in M5 implementation

| Metric | Budget | Rationale |
| --- | --- | --- |
| Detection latency per sample (≤640px) | ≤ 200 ms (contended), ≤ 80 ms (idle) | research 27.7–137 ms |
| 30 s clip reframe plan (0.5 s sampling, 61 samples) | ≤ 12 s wall clock | 61 × ≤200 ms |
| Reframe stage peak RSS | ≤ 300 MB | research 99 MB + frame buffers |
| Crop path determinism | identical SHA256 on re-run | pure function of source hash + params |
| Preview contact sheet render | ≤ 5 s | clipped PNG compositor |
| Final 1080×1920 export (60 s) | ≤ 8 min wall clock | M1/M2 budget, incl. crop filter + motion |
| Audio/video sync | duration delta ≤ 1 frame (33 ms) | cut timeline canonical |
| No-face / low-confidence fallback | 100% centre crop + warning | deterministic requirement |

## Test media (licence-clean, offline cached)

- `m5/fixtures/ada_lovelace.jpg` — Wikimedia Commons public domain, `Ada_Lovelace_portrait.jpg`, SHA256 `29fc073c…`
- `m5/fixtures/marie_curie.jpg` — Wikimedia Commons public domain, `Marie_Curie_c1920.jpg`, SHA256 `772527e1…`
- Synthetic non-face FFmpeg `testsrc2` and two-portrait composite for multi-face detection.

## Outputs

`m5/results/benchmark.json`, `m5/results/reframe_before_after.jpg`, `m5/results/style_showcase.jpg`, `m5/results/screenshots/*.png`, `m5/M5_REPORT.md`.
