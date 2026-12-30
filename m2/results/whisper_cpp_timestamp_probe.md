# whisper.cpp word-timestamp capability probe

Binary: `m1/models/whisper.cpp/Release/whisper-cli.exe` (release `b5907`, win x64 CPU).
Model: `ggml-base-q5_1.bin`.
Fixture: `m1/fixtures/speech/fleurs_en_us_00.wav` (6.54 s).

## Flags inspected (`--help`)

- `-wt N, --word-thold N [0.01]` — word timestamp **probability threshold**, not an output toggle.
- `-nt, --no-timestamps` — suppress timestamps (default prints segment-level `[start --> end]` lines).
- `-owts, --output-words` — outputs a karaoke-generation script (`*.wts`) and requires a monospace font via `-fp` at a macOS path (`/System/Library/Fonts/Supplemental/Courier New Bold.ttf`); on Windows it wrote an empty 0-byte `.wts` file.
- `-dtw MODEL` — computes token-level timestamps using an additional DTW model (not downloaded in M1).

## Observed outputs

- Default and `-wt 0.01 -sow`: segment-level timestamps only, e.g. `[00:00:00.000 --> 00:00:04.310]`.
- `-owts`: 0-byte `.wts` output plus missing-font error; unusable on Windows without extra assets.

## Decision

`WhisperCppAdapter` declares `word_timestamps = False` and generates **segment-level captions** only. It is an explicit fallback, not a drop-in replacement for `faster-whisper` word-timed captions. Word-level fallback would require acquiring and licensing a DTW model in a later milestone.
