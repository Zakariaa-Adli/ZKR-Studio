#!/usr/bin/env python3
"""Isolated faster-whisper worker so each ASR benchmark run gets clean RSS accounting."""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

os.environ.update({"HTTP_PROXY": "http://127.0.0.1:9", "HTTPS_PROXY": "http://127.0.0.1:9",
                   "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"})
sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

from faster_whisper import WhisperModel  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-dir", required=True)
    ap.add_argument("--wav", required=True)
    ap.add_argument("--lang", required=True)
    a = ap.parse_args()
    t0 = time.perf_counter()
    model = WhisperModel(a.model_dir, device="cpu", compute_type="int8", cpu_threads=6, local_files_only=True)
    load_s = round(time.perf_counter() - t0, 3)
    segments, info = model.transcribe(a.wav, language=a.lang, beam_size=5, vad_filter=False, word_timestamps=True)
    chunks, words = [], 0
    for seg in segments:
        chunks.append(seg.text.strip())
        words += len(seg.words or [])
    print(json.dumps({"text": " ".join(chunks), "model_load_s": load_s,
                      "inference_s": round(time.perf_counter() - t0, 3),
                      "detected_language": info.language, "word_timestamps": words}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
