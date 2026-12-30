"""Offline ASR adapter contract tests on licence-clean M1 fixtures."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from zkr.asr import FasterWhisperAdapter, WhisperCppAdapter, get_transcriber  # noqa: E402

FIXTURE = ROOT / "m1" / "fixtures" / "speech" / "fleurs_en_us_00.wav"
MODELS = ROOT / "m1" / "models"


@pytest.mark.skipif(not FIXTURE.exists(), reason="M1 fixtures not built")
@pytest.mark.skipif(not (MODELS / "faster-whisper" / "faster-whisper-base" / "model.bin").exists(),
                    reason="M1 models not downloaded")
def test_faster_whisper_adapter_word_timestamps():
    adapter = FasterWhisperAdapter("base")
    assert adapter.word_timestamps is True
    res = adapter.transcribe(FIXTURE, "en")
    assert res["segments"] and res["words"]
    assert all(0 <= w["start"] <= w["end"] for w in res["words"])
    assert "satellite" in " ".join(s["text"] for s in res["segments"]).lower()


@pytest.mark.skipif(not FIXTURE.exists(), reason="M1 fixtures not built")
@pytest.mark.skipif(not (MODELS / "whisper.cpp" / "Release" / "whisper-cli.exe").exists(),
                    reason="whisper.cpp binary not downloaded")
def test_whisper_cpp_adapter_segment_level():
    adapter = WhisperCppAdapter("ggml-base-q5_1.bin")
    assert adapter.word_timestamps is False
    res = adapter.transcribe(FIXTURE, "en")
    assert res["segments"] and not res["words"]
    assert "satellite" in " ".join(s["text"] for s in res["segments"]).lower()


def test_unknown_engine_rejected():
    with pytest.raises(ValueError):
        get_transcriber("unknown-engine")
