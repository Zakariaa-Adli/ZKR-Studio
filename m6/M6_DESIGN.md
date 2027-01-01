# ZKR Studio — M6 Audio Intelligence Design

| Field | Value |
| --- | --- |
| Architecture | `docs/decisions/ADR-010-m6-audio-intelligence.md` |
| UI system | `DESIGN.md` (dark obsidian; M6 adds focused Denoise, TTS and Voice Profiles workspaces) |
| Service contract | M4 `zkr/capabilities.py` + `zkr/services.py` |

## 1. Denoise service (`zkr/m6/denoise.py`)

- Input validation: existing WAV/MP4 audio, sample rate, channels, duration ≤ 600 s for M6, size cap.
- Presets: `light` (FFmpeg `afftdn=nf=-20` or DeepFilterNet `-a 15`), `balanced` (`afftdn=nf=-25` / `-a 35`), `strong` (`afftdn=nf=-30` / `-a 100`). Default engine `ffmpeg` (deterministic, zero model); `deepfilter` opt-in when binary present.
- Original audio preserved (`audio/original.wav` copy reference, never overwritten). Processed output `audio/denoised.wav`; optional loudness makeup to within ±1 LUFS of input and true peak ≤ -1 dBTP (default on) to avoid unexpected volume drops (DeepFilterNet removed ~11–13 LUFS in spike tests).
- Progress and cancel via M4 job manager + `JobManager` cancellation flag; structured errors; preview original vs processed via local audio endpoint.

## 2. TTS service (`zkr/m6/tts.py`)

Provider-independent interface: `available()`, `voices()`, `synthesize(text, language, voice, speed, pronunciation_dict) -> wav_path`.
- Arabic MSA: `TinyVocaArabicProvider` — direct module loading of Apache-2.0 `arabic_frontend.py` + `catt_tashkeel` ONNX diacritizer (bypasses PyTorch `__init__`), ONNX Runtime CPU inference, 24 kHz WAV; custom pronunciation dictionary applied before phonemization.
- English/French: `SherpaKokoroProvider` — `OfflineTtsKokoroModelConfig` with Kokoro int8 multi-lang v1.1, `lexicon-us-en.txt`, CC0 French lexicon converted to `word || phonemes` format; speed and voice id support; 24 kHz WAV.
- Regenerate selected segments; insert generated audio into `audio/tts/<segment>.wav` with timeline metadata (`start`, `end`, `language`, `voice`, `provider`, `ai_generated: true`, `consent_profile_id` optional); never silently replaces recorded voice.
- Darija: no native voice; MSA voice best-effort with dictionary; clearly labelled limitation.

## 3. Voice profiles (`zkr/m6/voice_profiles.py`)

Stored under `<workspace>/voice-profiles/<id>.json` (outside project source folders, never in git). Fields: `id`, `name`, `created_at`, `consent_confirmed` (boolean required true), `consent_statement`, `purpose`, `provider`, `model`, `licence`, `provenance`, `storage_bytes`, `ai_generated_policy`.
- Operations: `profile_create` (requires explicit `consent_confirmed: true` and non-empty statement), `profile_list`, `profile_rename`, `profile_delete` (removes metadata + any local sample directory), `profile_get`.
- No MCP tool exposes raw voice samples; only metadata and consent-managed local paths within the profile root.
- No cloning synthesis bundled; generation via an authorised owner-supplied engine is a future opt-in adapter.

## 4. Capability contract additions (M4 parity)

Read: `denoise_presets`, `tts_voices`, `voice_profiles_list`.
Write: `denoise_apply` (job), `tts_generate` (job), `tts_insert`, `voice_profile_create`, `voice_profile_rename`, `voice_profile_delete`.

## 5. Security and consent

No imported video/audio is ever cloned automatically. Consent is recorded in the profile document and in project provenance. Generated speech is tagged `ai_generated: true`. All paths resolved inside declared roots; symlink escape rejected; no shell interpolation; single active heavy job per project. Fish Audio remains strictly optional external, never bundled or required.
