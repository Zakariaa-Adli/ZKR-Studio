# M1 ASR Engine Bake-off

Offline inference: `HF_HUB_OFFLINE=1`, invalid HTTP/HTTPS proxy, local model paths only.
WER/CER computed on exact FLEURS reference transcripts (normalised); Darija has no exact transcript and is reported qualitatively only.

| Engine | Model | Fixture | Audio | Inference | Peak RSS MB | WER | CER |
| --- | --- | --- | --- | --- | --- | --- | --- |
| faster-whisper-1.1.0(int8) | faster-whisper-base | fleurs_ar_eg_00.wav | 10.92 s | 2.857 s (0.26x) | 297.5 | 0.0 | 0.0 |
| faster-whisper-1.1.0(int8) | faster-whisper-base | fleurs_ar_eg_01.wav | 8.04 s | 2.607 s (0.32x) | 296.8 | 0.0 | 0.0 |
| faster-whisper-1.1.0(int8) | faster-whisper-base | fleurs_ar_eg_02.wav | 8.18 s | 2.521 s (0.31x) | 299.4 | 0.0 | 0.0 |
| faster-whisper-1.1.0(int8) | faster-whisper-base | fleurs_fr_fr_00.wav | 6.0 s | 2.52 s (0.42x) | 322.7 | 0.375 | 0.2069 |
| faster-whisper-1.1.0(int8) | faster-whisper-base | fleurs_fr_fr_01.wav | 7.86 s | 2.69 s (0.34x) | 299.5 | 0.3043 | 0.122 |
| faster-whisper-1.1.0(int8) | faster-whisper-base | fleurs_fr_fr_02.wav | 8.52 s | 2.459 s (0.29x) | 302.2 | 0.1111 | 0.0154 |
| faster-whisper-1.1.0(int8) | faster-whisper-base | fleurs_en_us_00.wav | 6.54 s | 2.402 s (0.37x) | 310.3 | 0.0 | 0.0 |
| faster-whisper-1.1.0(int8) | faster-whisper-base | fleurs_en_us_01.wav | 7.92 s | 2.403 s (0.30x) | 307.7 | 0.0952 | 0.0093 |
| faster-whisper-1.1.0(int8) | faster-whisper-base | fleurs_en_us_02.wav | 4.14 s | 2.281 s (0.55x) | 294.5 | 0.8 | 0.5 |
| faster-whisper-1.1.0(int8) | faster-whisper-small | fleurs_ar_eg_00.wav | 10.92 s | 7.609 s (0.70x) | 669.1 | 0.0 | 0.0 |
| faster-whisper-1.1.0(int8) | faster-whisper-small | fleurs_ar_eg_01.wav | 8.04 s | 7.254 s (0.90x) | 684.4 | 0.0 | 0.0 |
| faster-whisper-1.1.0(int8) | faster-whisper-small | fleurs_ar_eg_02.wav | 8.18 s | 7.1 s (0.87x) | 655.6 | 0.0 | 0.0 |
| faster-whisper-1.1.0(int8) | faster-whisper-small | fleurs_fr_fr_00.wav | 6.0 s | 6.917 s (1.15x) | 666.2 | 0.1667 | 0.0776 |
| faster-whisper-1.1.0(int8) | faster-whisper-small | fleurs_fr_fr_01.wav | 7.86 s | 7.092 s (0.90x) | 671.3 | 0.2174 | 0.0813 |
| faster-whisper-1.1.0(int8) | faster-whisper-small | fleurs_fr_fr_02.wav | 8.52 s | 6.561 s (0.77x) | 661.7 | 0.0 | 0.0 |
| faster-whisper-1.1.0(int8) | faster-whisper-small | fleurs_en_us_00.wav | 6.54 s | 6.61 s (1.01x) | 697.2 | 0.0 | 0.0 |
| faster-whisper-1.1.0(int8) | faster-whisper-small | fleurs_en_us_01.wav | 7.92 s | 6.564 s (0.83x) | 687.2 | 0.0952 | 0.0093 |
| faster-whisper-1.1.0(int8) | faster-whisper-small | fleurs_en_us_02.wav | 4.14 s | 6.329 s (1.53x) | 668.5 | 0.6 | 0.2037 |
| whisper.cpp(b5907-cpu-x64) | ggml-base-q5_1.bin | fleurs_ar_eg_00.wav | 10.92 s | 3.435 s (0.31x) | 215.9 | 0.0 | 0.0 |
| whisper.cpp(b5907-cpu-x64) | ggml-base-q5_1.bin | fleurs_ar_eg_01.wav | 8.04 s | 3.199 s (0.40x) | 213.4 | 0.0 | 0.0 |
| whisper.cpp(b5907-cpu-x64) | ggml-base-q5_1.bin | fleurs_ar_eg_02.wav | 8.18 s | 3.176 s (0.39x) | 216.5 | 0.0 | 0.0 |
| whisper.cpp(b5907-cpu-x64) | ggml-base-q5_1.bin | fleurs_fr_fr_00.wav | 6.0 s | 3.0 s (0.50x) | 214.4 | 0.3333 | 0.2414 |
| whisper.cpp(b5907-cpu-x64) | ggml-base-q5_1.bin | fleurs_fr_fr_01.wav | 7.86 s | 2.993 s (0.38x) | 214.3 | 0.2174 | 0.0813 |
| whisper.cpp(b5907-cpu-x64) | ggml-base-q5_1.bin | fleurs_fr_fr_02.wav | 8.52 s | 2.495 s (0.29x) | 216.6 | 0.2222 | 0.0308 |
| whisper.cpp(b5907-cpu-x64) | ggml-base-q5_1.bin | fleurs_en_us_00.wav | 6.54 s | 2.479 s (0.38x) | 214.2 | 0.0 | 0.0 |
| whisper.cpp(b5907-cpu-x64) | ggml-base-q5_1.bin | fleurs_en_us_01.wav | 7.92 s | 2.633 s (0.33x) | 214.5 | 0.0952 | 0.0093 |
| whisper.cpp(b5907-cpu-x64) | ggml-base-q5_1.bin | fleurs_en_us_02.wav | 4.14 s | 2.369 s (0.57x) | 213.5 | 0.8 | 0.463 |
| whisper.cpp(b5907-cpu-x64) | ggml-small-q5_1.bin | fleurs_ar_eg_00.wav | 10.92 s | 10.323 s (0.95x) | 486.0 | 0.0 | 0.0 |
| whisper.cpp(b5907-cpu-x64) | ggml-small-q5_1.bin | fleurs_ar_eg_01.wav | 8.04 s | 9.712 s (1.21x) | 482.3 | 0.0 | 0.0 |
| whisper.cpp(b5907-cpu-x64) | ggml-small-q5_1.bin | fleurs_ar_eg_02.wav | 8.18 s | 9.957 s (1.22x) | 483.9 | 0.0 | 0.0 |
| whisper.cpp(b5907-cpu-x64) | ggml-small-q5_1.bin | fleurs_fr_fr_00.wav | 6.0 s | 9.094 s (1.52x) | 482.6 | 0.3333 | 0.1207 |
| whisper.cpp(b5907-cpu-x64) | ggml-small-q5_1.bin | fleurs_fr_fr_01.wav | 7.86 s | 9.469 s (1.20x) | 481.6 | 0.2609 | 0.0976 |
| whisper.cpp(b5907-cpu-x64) | ggml-small-q5_1.bin | fleurs_fr_fr_02.wav | 8.52 s | 7.913 s (0.93x) | 480.4 | 0.0 | 0.0 |
| whisper.cpp(b5907-cpu-x64) | ggml-small-q5_1.bin | fleurs_en_us_00.wav | 6.54 s | 7.703 s (1.18x) | 482.6 | 0.0 | 0.0 |
| whisper.cpp(b5907-cpu-x64) | ggml-small-q5_1.bin | fleurs_en_us_01.wav | 7.92 s | 8.16 s (1.03x) | 480.4 | 0.0952 | 0.0093 |
| whisper.cpp(b5907-cpu-x64) | ggml-small-q5_1.bin | fleurs_en_us_02.wav | 4.14 s | 7.58 s (1.83x) | 480.5 | 0.4 | 0.2222 |
