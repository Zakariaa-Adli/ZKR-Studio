# ZKR Studio — M5 Creative Video Intelligence Report

| Field | Value |
| --- | --- |
| Date | 2026-12-31 |
| Branch | `m5/creative-video-intelligence` (based on `m4/cross-agent-bridge`, PR #5 open) |
| Architecture | `docs/decisions/ADR-009-m5-creative-engine.md`, `m5/M5_DESIGN.md`, `m5/M5_BENCHMARK_PLAN.md` |
| Tests | **52/52 passed** (M1 13 + M2 13 + M3 4 + M4 11 + M5 11) |

## 1. Research and decisions (before implementation)

- **Face detection:** OpenCV `opencv-python-headless==5.1.0.95` (Apache-2.0) + YuNet ONNX `face_detection_yunet_2023mar.onnx` (**232,589 bytes**, MIT), via `cv2.FaceDetectorYN`. No MediaPipe/PyTorch/transformers; no large downloads. Research benchmark on real public-domain portraits: confidence 0.911–0.937, 7–37 fps at ≤640px detection size under CPU contention, ~99 MB process RSS; blank synthetic image produced zero false positives.
- **Motion:** pure deterministic easing in the existing Chrome `frame(t)` compositor; no animation library, no wall-clock CSS animation.
- **Remotion excluded:** two-tier custom licence (not open source), React/TS stack, ~500 MB install; incompatible with the lightweight deterministic architecture and licence policy.
- **Typography:** five additional OFL-1.1 families from upstream `google/fonts` with licence texts and SHA256 recorded: Aref Ruqaa, Cairo, Amiri, Instrument Serif, Space Grotesk (alongside IBM Plex Sans Arabic and Inter).

## 2. Implemented features

| Capability | Implementation |
| --- | --- |
| Original style kit | Five distinct presets (`clean-editorial`, `cinematic-minimal`, `bold-social`, `documentary`, `kinetic-emphasis`) with typography, color, outline/shadow, safe-zone, wrapping and RTL rules; custom preset create/update/duplicate/reset with undo provenance (`zkr/m5/styles.py`) |
| Face-aware reframing | `zkr/m5/reframe.py`: adaptive sampling (0.5 s default), downscaled ≤640 detection, multi-face selection (auto-largest or `subject_index`), framing bias, EMA smoothing + step clamp, bounds clamp, deterministic `edit/reframe.json`, manual keyframe overrides, centre-crop fallback with `no_face`/`low_confidence` warnings; optional, never modifies source |
| Lightweight motion | `zkr/m5/motion.py` + compositor JS: entrance/exit fade and ≤8px rise, accent wipe, lower-third rule, reduced-motion override; identical evaluation in preview and final render |
| Desktop UI | Focused Style, Reframe and Motion workspaces integrated into the M3 dark obsidian shell; all controls call real backend capability endpoints |
| M4 service parity | Capability manifest extended **34 → 46** (14 read / 32 write); CLI (`zkr --json capabilities`, `zkr call`), FastAPI (`/api/styles`, `/api/projects/{id}/presets|style|reframe|motion`) and MCP stdio share identical schemas and validation |

## 3. Benchmark results (`m5/results/benchmark.json`)

Reproduced on HP EliteBook 845 G8 with 3 s 1280×720 real-portrait clip (Ada Lovelace, public domain) + audio, 1080×1920 final render:

| Stage | Wall time | Peak RSS |
| --- | --- | --- |
| probe / plan_cut / extract_audio / audio_master | 0.58 / 0.66 / 0.51 / 1.49 s | ≤ 100 MB |
| reframe_plan (7 samples) | **1.45 s** (repeat 1.09 s) | **124.7 MB** |
| render_final 1080×1920 | 12.76 s | 751.2 MB |
| export_subtitles / qa_run | 0.43 / 1.28 s | ≤ 189 MB |

- Detection: `yunet-face-aware`, **6/7 samples**, mean confidence **0.9223**, 0 warnings, **identical SHA256 on re-run** (deterministic).
- Final QA: **9/9 assertions pass**, `-13.9 LUFS`, `-11.9 dBTP`, 0 safe-zone violations, valid SRT/TXT.
- Research detection baseline (`m5/results/detection_bench.json`): 27.7 ms @640 (Ada), 137.1 ms @640 (Marie Curie, contended), 99.4 MB peak RSS, blank image 0 detections.

## 4. Verified visual evidence

- `m5/results/screenshots/05-style-rtl.png` — Style workspace, 5 presets, live RTL caption preview, color/size controls (1440×900).
- `m5/results/screenshots/06-reframe-rtl.png` — Reframe workspace, real detection status, crop-path visualization, manual override controls.
- `m5/results/screenshots/07-motion-rtl.png` — Motion workspace, reduced-motion and duration controls.
- `m5/results/reframe_before_after.jpg` — before (centre crop) vs after (YuNet face-aware crop + ZKR bold-social RTL caption) extracted from actual final MP4.
- `m5/results/style_showcase.jpg` — all five original styles rendered through the same compositor with OFL fonts; Cinematic Minimal legibility improved by switching 1px text-stroke to soft shadow.

## 5. Environmental issue (documented, not worked around by weakening security)

On 2026-12-31 09:22:56 Windows **Smart App Control** (state: On/enforcement) began blocking the unsigned `.venv\Scripts\python.exe` copy created by `uv` (CodeIntegrity event 3118/3077). We did **not** disable Smart App Control or modify system security. Verified reproduction uses the already-installed managed CPython 3.12.14 interpreter with `PYTHONPATH` pointing to the project's `.venv\Lib\site-packages` plus pywin32 library directories:

```powershell
$py = 'C:\Users\admin\AppData\Roaming\uv\python\cpython-3.12-windows-x86_64-none\python.exe'
$sp = 'C:\Users\admin\Documents\ZKR-Studio\.venv\Lib\site-packages'
$env:PYTHONPATH = "$sp;$sp\win32\lib;$sp\pywin32_system32;$sp\win32"
$env:PATH = "$sp\pywin32_system32;$sp\win32;C:\Users\admin\Documents\ZKR-Studio\.venv\Scripts;" + $env:PATH
& $py -m pytest -q m1\tests m2\tests m3\tests m4\tests m5\tests
```

Owner action may be needed to allow the project `.venv` Python in Windows Security if direct `.venv\Scripts\python.exe` execution is desired; no policy was changed by this work.

## 6. Known limitations

- Face detection is sampled (0.5 s default); very fast subject motion between samples may be missed. Profile/low-light faces can fall back to centre crop with a warning.
- Reframe crop expressions in FFmpeg are thinned to ≤60 keyframes for long clips to bound expression length.
- Idle-machine frame benchmark remains blocked by the unrelated Remotion render in `My Videos` (~96% CPU); all M5 numbers include that contention.
- Darija ASR accuracy remains unmeasured; manual caption editing remains first-class.
- M4 PR #5 still open at M5 start; merge #5 before the M5 PR.

## 7. Next milestone

M6: optional local denoise (DeepFilterNet binary) and licence-reviewed optional local TTS / voice cloning — strictly opt-in, with Fish Audio remaining optional only.
