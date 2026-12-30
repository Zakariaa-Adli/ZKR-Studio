# ADR-009 — M5 creative engine (style kit, face-aware reframe, lightweight motion)

| Field | Value |
| --- | --- |
| Status | Accepted (M5) |
| Date | 2026-12-30 |
| Baseline | M4 (`m4/cross-agent-bridge`, PR #5 open); M1–M3 merged into `origin/main` |

## Context

M0–M4 provide a verified offline video pipeline, dark desktop UI and unified 34-capability service layer. M5 must add distinctive creative capability without rewriting the deterministic engine, adding paid APIs, unlicensed assets or heavy ML stacks.

## Decision

1. **Face detection:** OpenCV `opencv-python-headless==5.1.0.95` (Apache-2.0) + YuNet ONNX `face_detection_yunet_2023mar.onnx` (**232,589 bytes**, MIT, © Shiqi Yu) via `cv2.FaceDetectorYN`. Measured on real public-domain portraits on the target CPU: confidence 0.911–0.937, ≈7–37 fps at ≤640px detection size, peak process RSS ≈99 MB (under unrelated background CPU contention). No MediaPipe/PyTorch/transformers; no large model download.
2. **Adaptive sampling & smoothing:** detect on sampled frames (default every 0.5 s, max input dimension 640), interpolate/EMA-smooth center path, clamp pan/zoom delta, clamp crop inside source bounds. Face detection is **optional**: no face or low confidence falls back deterministically to centre crop with a warning. Multi-face: largest face by default or user-selected index. All decisions persisted in `edit/reframe.json` and reproducible.
3. **Original style kit:** five distinct presets (Clean Editorial, Cinematic Minimal, Bold Social, Documentary, Kinetic Emphasis) defined declaratively with typography, colors, background/outline, safe-zone position, line wrapping and RTL rules. Custom preset CRUD (`design/presets.json`) with schema validation: create, update, duplicate, reset. Only upstream OFL-1.1 fonts with bundled licence texts (existing IBM Plex Sans Arabic + Inter; added Aref Ruqaa, Cairo, Amiri, Instrument Serif, Space Grotesk). No TikTok-style templates, no unlicensed assets.
4. **Lightweight motion:** pure deterministic easing functions in the existing Chrome `frame(t)` compositor (entrance/exit, word emphasis, title, lower third, progress, subtle accent) with a `reduced_motion` flag that removes movement (opacity/instant only). No new animation library, no wall-clock CSS animation; preview and final render share the same timeline evaluation.
5. **Remotion excluded:** two-tier custom licence (not open source; company licence for larger for-profit orgs), React/TS build stack and ~500 MB install; incompatible with the lightweight deterministic `frame(t)` architecture and licence policy (`ZKR_STUDIO_RESEARCH.md` §7.3).
6. **M4 service integration:** new capabilities in `zkr/capabilities.py` and `zkr/services.py` with identical CLI/API/MCP schemas and appropriate permissions; no unrestricted file paths or shell tools.

## Consequences

- Positive: real face-aware reframing on CPU with a 232 KB offline model; original multilingual style system; deterministic motion consistent across preview/export; ~100 MB peak RAM for detection.
- Negative: sampled detection can miss very fast subject motion; low-light/profile faces may trigger fallback; added 45.6 MB OpenCV wheel and 8 additional OFL font files (all recorded in the licence registry).
- Follow-ups: M6 optional denoise/TTS, M7 packaging.
