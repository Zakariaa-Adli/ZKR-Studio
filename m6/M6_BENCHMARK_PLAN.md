# M6 Benchmark Plan — HP EliteBook 845 G8

| Field | Value |
| --- | --- |
| Target | Ryzen 5 PRO 5650U (6C/12T), 15.3 GB RAM, Windows 11, 256 GB SSD |
| Reproduce | `.venv\Scripts\python.exe m6\scripts\benchmark.py` |

## Feasibility spike results (2027-01-01, ~96% unrelated CPU load)

| Component | Model / binary | Licence | Size | Measured |
| --- | --- | --- | --- | --- |
| DeepFilterNet3 denoise | `deep-filter.exe` v0.5.6 | Apache-2.0 OR MIT | 25.7 MB | 5 s noisy speech: 1.20–1.39 s (RTF 0.24–0.28), no clipping, exact 5.0 s duration, 16 kHz preserved; loudness dropped -23.5 → -34.5/-36.3 LUFS (mitigated by optional makeup) |
| Arabic TTS | Tiny-Voca Arabic + CATT diacritizer ONNX | Apache-2.0 | 20.4 + 88.5 MB | phonemize 0.42 s; generate 0.04 s / 1.69 s audio (**RTF 0.02**), 24 kHz, RMS 0.0898 |
| English/French TTS | sherpa-onnx 2.0.4 + Kokoro int8 multi-lang v1.1 + CC0 fr lexicon | Apache-2.0 / CC0 | 140.3 + 1.3 MB (en lexicon 6.1 MB) | load 3.5 s; RTF 2.74 (en), 2.89 (fr), 24 kHz, RMS ~0.043 |
| Rejected | XTTS-v2, Chatterbox, F5-TTS, Fish Speech | non-permissive weights or 3–5 GB + PyTorch | — | Not downloaded; infeasible on CPU-first 16 GB / licence restrictions |

## Budgets to verify in M6 implementation

| Metric | Budget |
| --- | --- |
| Denoise RTF (FFmpeg / DeepFilterNet) | ≤ 0.3 / ≤ 0.35 |
| TTS RTF (Arabic / Kokoro en+fr) | ≤ 0.1 / ≤ 3.5 (contended) |
| Peak RAM (denoise / TTS stage) | ≤ 250 MB / ≤ 450 MB |
| Model + binary disk | ≤ 280 MB |
| Loudness deviation after denoise makeup | ≤ 1 LUFS, true peak ≤ -1 dBTP |
| Repeated-run determinism | identical WAV SHA256 for same inputs + seed/settings |

## Audio quality fixtures (licensed provenance)

- FLEURS ar_eg/fr_fr/en_us speech (CC-BY-4.0, from M1 fixtures).
- Synthetic white-noise mix at -12 dB SNR (deterministic seed 42).
- Silence, music (synthetic sine), short (2 s) and long (30 s) clips.
- No Darija native-speaker evaluation is claimed.
