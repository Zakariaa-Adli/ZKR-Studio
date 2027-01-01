# ADR-010 — M6 audio intelligence (denoise, local TTS, responsible voice profiles)

| Field | Value |
| --- | --- |
| Status | Accepted (M6) |
| Date | 2027-01-01 |
| Baseline | `m5/creative-video-intelligence` (PR #6 open); M1–M5 verified, 52/52 tests |
| Policy | Offline-first, no mandatory paid API, no automatic processing without consent, no GPL/AGPL linked or bundled, original code only |

## Context

ZKR Studio M2–M5 provides FFmpeg-based audio mastering (`afftdn` + two-pass `loudnorm`), offline ASR, five original style presets, YuNet reframing and deterministic motion. M6 adds optional denoising, multilingual local TTS and responsible local voice-profile management, without destabilising the deterministic engine or 16 GB CPU-first target.

## Decision

### 1. Optional denoising (`zkr/m6/denoise.py`)
- **Deterministic default:** FFmpeg `afftdn` presets (`light`, `balanced`, `strong`) with high-pass and mild compressor, available even when no model is installed.
- **Optional neural engine:** DeepFilterNet v0.5.6 standalone Windows binary (**25.7 MB**, code/model dual Apache-2.0/MIT), presets via `--atten-lim-db` 15/35/100. Never runs automatically; original audio preserved alongside processed output; loudness makeup keeps output within ±1 LUFS of input and true peak ≤ -1 dBTP; progress/cancellation via M4 job manager.
- Rejected: PyTorch `deepfilternet` Python package (pulls torch ~hundreds of MB), RNNoise C library (requires native compile/GPL-adjacent tooling).

### 2. Local TTS provider-independent interface (`zkr/m6/tts.py`)
| Provider | Language | Model / code | Licence | Size | Measured CPU RTF |
| --- | --- | --- | --- | --- | --- |
| `TinyVocaArabicProvider` | Arabic MSA | Tiny-Voca Arabic ONNX + CATT diacritizer (Apache-2.0; no PyTorch) | Apache-2.0 | 20.4 + 88.5 MB | **0.02** (0.42 s phonemize) |
| `SherpaKokoroProvider` | English, French | `sherpa-onnx==2.0.4` (Apache-2.0) + Kokoro int8 multi-lang v1.1 (Apache-2.0) + `lexicon-us-en.txt` (Apache-2.0) + `fr.tsv.gz` lexicon (CC0, Common Voice CC0 source) | Apache-2.0 / CC0 | 140.3 + 1.3 MB | **2.74–2.89** |
| `FishAudioOptionalProvider` | Optional external | Not bundled | Fish Audio Community/Research | — | Not used in core |

- **Darija:** no native Darija voice with a verified licence and CPU-feasible size was found; the Arabic MSA voice is used as best-effort only, with custom pronunciation dictionary support. Native Darija TTS is **not claimed**.
- Mixed-language text: Arabic provider drops non-Arabic tokens; UI warns and users can split segments by language or add dictionary entries.
- Speed control (`speed`), voice selection, audio preview, regeneration, insertion into project audio timeline, metadata marking generated speech as AI-generated.

### 3. Responsible voice cloning / voice profiles (`zkr/m6/voice_profiles.py`)
- Local profile registry with **explicit written consent confirmation** (own voice / explicit authorisation), purpose, creation date, provider/model, licence/provenance, storage size; rename/delete; no upload without explicit user action; no silent cloning from imported media; no public-figure impersonation support.
- **No bundled cloning synthesis model:** XTTS-v2 (~3–5 GB + PyTorch), Chatterbox (~3 GB + PyTorch), F5-TTS (non-commercial weights), Fish Speech (Fish Audio Community/Research) are rejected on CPU/RAM or licence grounds. A provider hook allows an owner-supplied, authorised local engine later; profiles and consent controls work now and are real backend operations. Generated speech is clearly labelled AI-generated and never presented as authentic speech.

### 4. Integration
- New capabilities in `zkr/capabilities.py` and `zkr/services.py` with identical CLI / FastAPI / MCP schemas, read/write permission classification, project locking and job ownership; no unrestricted voice-sample or profile access over MCP.
- Focused Denoise, TTS and Voice Profiles workspaces in the M3 dark obsidian UI.

## Consequences
- Positive: real offline denoise, real Arabic/English/French local TTS with verified permissive licences (~275 MB total models), honest consent profile framework, no GPL or paid dependencies.
- Negative: Kokoro RTF ~2.8 on this contended CPU (English/French generation of 10 s ≈ 28 s); no native Darija voice; no bundled cloning synthesis.
- Follow-ups: M7 packaging and optional owner-supplied cloning provider.
