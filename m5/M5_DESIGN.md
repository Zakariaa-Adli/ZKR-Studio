# ZKR Studio — M5 Creative Video Intelligence Design

| Field | Value |
| --- | --- |
| Architecture | `docs/decisions/ADR-009-m5-creative-engine.md` |
| UI system | `DESIGN.md` (dark obsidian cutting room; M5 adds focused workspaces, no redesign) |
| Service contract | M4 `zkr/capabilities.py` v1.0.0 + `zkr/services.py` |

## 1. Original style kit

Five declarative presets in `zkr/m5/styles.py`, each with typography (Arabic/Latin family, weight, size scale, line-height, max line length), palette tokens, background/outline rules, safe-zone position, RTL behavior and motion defaults:

| Preset | Character | Arabic / Latin | Treatment |
| --- | --- | --- | --- |
| `clean-editorial` | Quiet precision | Cairo / Inter | Thin hairline rule, low-alpha obsidian band, left/leading aligned within safe zone |
| `cinematic-minimal` | Restrained film | Amiri / Instrument Serif | Serif display, generous tracking, subtle 1px outline, bottom-third placement |
| `bold-social` | High legibility | Cairo / Space Grotesk | Solid pill, tight leading, accent keyword emphasis, upper-safe placement |
| `documentary` | Editorial report | IBM Plex Sans Arabic / Inter | Left-aligned caption block with subtle timecode/lower-third bar |
| `kinetic-emphasis` | Measured motion | Aref Ruqaa / Space Grotesk | Word-level emphasis using ASR word timings; reduced-motion safe |

Custom presets: stored in `<project>/design/presets.json` with `schemaVersion`, base style, overrides (colors, font size scale, line spacing, alignment, margin/bottom within safe limits). Operations: `preset_create`, `preset_update`, `preset_duplicate`, `preset_reset`. All validated, undoable via provenance and exposed via M4 capabilities.

### Licensed typography (upstream OFL-1.1, texts bundled in `m1/assets/fonts/`)
IBM Plex Sans Arabic, Inter (M1 baseline) + Aref Ruqaa, Cairo, Amiri, Instrument Serif, Space Grotesk (M5 additions). Each font fetched directly from `google/fonts` `ofl/` with `OFL.txt` and SHA256 recorded in `m1/assets/fonts/fonts_manifest.json` and `m1/licences/registry.json`. Arabic script uses `dir="rtl"` and `unicode-bidi: plaintext`; French/English use `dir="ltr"`; mixed lines wrap with script-awareness (M2 `chunk_words`).

## 2. Face-aware reframing (`zkr/m5/reframe.py`)

- **Model:** YuNet ONNX 232,589 bytes (MIT) via `cv2.FaceDetectorYN`, CPU-only, offline in `m1/models/yunet/`.
- **Sampling:** `sample_interval_s` default 0.5 s (adaptive to 1.0 s when detection > 120 ms/sample); detection image downscaled to max dimension 640; score threshold 0.6; NMS 0.3; top-k 5000.
- **Track selection:** if multiple faces, choose largest area by default or `subject_index`; track continuity by nearest-center matching between samples.
- **Crop path:** compute 9:16 crop window around face center with `framing_bias` (default 0.30 → face in upper third), clamp to source bounds, EMA smoothing with `smoothing` parameter and max step clamp to avoid abrupt jumps and excessive zoom. Keyframes written to `<project>/edit/reframe.json` with `method`, `model`, `confidence`, `warnings`, `keyframes: [{t, x, y, w, h, face}]`.
- **Fallbacks:** no face or max confidence < 0.6 → deterministic centre crop + `low_confidence`/`no_face` warning; never mandatory for ordinary editing; manual override keyframes take precedence.
- **Rendering:** `zkr/render.prepare_footage` evaluates the crop path at frame time `t` via FFmpeg `crop` filter expressions generated from keyframes (or `scale+pad` centre fallback), preserving determinism and audio/video sync.

## 3. Lightweight motion (`zkr/m5/motion.py` + compositor JS)

Pure time functions shared by preview and export: `entrance(t, card)` (short ease-out opacity + ≤8px rise), `exit`, `word_emphasis` (active word highlight using word timestamps), `title_reveal`, `lower_third`, `progress_bar`, `accent_line`. `reduced_motion=true` disables all translation/scale (opacity only or instant). No wall-clock CSS animation, no external animation library. Motion spec stored in `<project>/design/motion.json`.

## 4. UI workspaces (integrated into M3 shell)

- **Style workspace:** preset gallery (list, no card trios), typography/color/alignment/size controls, live caption preview, save/duplicate/reset preset.
- **Reframe workspace:** detection status, subject selector, crop preview with face box overlay, crop path visualization, smoothing/bias controls, manual override, fallback warning, reset to centre.
- **Motion workspace:** effect selection, duration, reduced-motion toggle, preview.
All controls call M4 capability endpoints; no fake controls.

## 5. Capability contract additions (M4 parity)

Read: `styles_list`, `presets_list`, `reframe_get`, `motion_get`.
Write (opt-in): `style_apply`, `preset_create`, `preset_update`, `preset_duplicate`, `preset_reset`, `reframe_plan`, `reframe_override`, `motion_set`.
All use the same schemas across CLI, FastAPI and MCP stdio.
