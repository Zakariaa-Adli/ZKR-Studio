"""Optional denoising tests: presets, original preservation, loudness, clipping."""
from __future__ import annotations

import json, subprocess, sys, wave
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from zkr.m6 import denoise  # noqa: E402
from zkr.project import create_project  # noqa: E402


def _noisy_clip(tmp_path) -> Path:
    src = ROOT / "m1" / "fixtures" / "speech" / "fleurs_ar_eg_01.wav"
    with wave.open(str(src), "rb") as w:
        sr = w.getframerate()
        data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    data = data[:sr * 3]
    rng = np.random.default_rng(7)
    noisy = np.clip(data + rng.normal(0, 0.04, len(data)).astype(np.float32), -0.98, 0.98)
    p = tmp_path / "noisy.wav"
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((noisy * 32767).astype(np.int16).tobytes())
    return p


@pytest.mark.parametrize("preset", ["light", "balanced", "strong"])
def test_ffmpeg_denoise_presets_and_original_preserved(tmp_path, preset):
    pdir = create_project("Denoise", workspace=tmp_path)
    src = _noisy_clip(tmp_path)
    original_hash = src.read_bytes()
    r = denoise.denoise(pdir, src, preset=preset, engine="ffmpeg", makeup=True)
    assert r["ok"] is True and r["preset"] == preset and r["engine"] == "ffmpeg"
    assert src.read_bytes() == original_hash
    assert (pdir / "audio" / "original.wav").is_file() and (pdir / "audio" / "denoised.wav").is_file()
    assert abs(r["after"]["duration_s"] - r["before"]["duration_s"]) < 0.05
    assert r["after"]["clipping"] is False
    assert r["after"]["loudness"]["true_peak_dbfs"] <= -0.95
    assert abs(r["after"]["loudness"]["integrated_lufs"] - r["before"]["loudness"]["integrated_lufs"]) <= 1.5
    assert (pdir / "audio" / "denoise_report.json").is_file()


def test_deepfilter_optional_engine_and_validation(tmp_path):
    pdir = create_project("DF", workspace=tmp_path)
    src = _noisy_clip(tmp_path)
    assert denoise.analyse_audio(src)["sample_rate"] == 16000
    with pytest.raises(ValueError):
        denoise.denoise(pdir, src, preset="invalid")
    with pytest.raises(ValueError):
        denoise.denoise(pdir, src, engine="invalid")
    if denoise.DF_BIN.is_file():
        r = denoise.denoise(pdir, src, preset="balanced", engine="deepfilter", makeup=True)
        assert r["ok"] is True and r["engine"] == "deepfilter" and not r["after"]["clipping"]
        assert abs(r["after"]["duration_s"] - r["before"]["duration_s"]) < 0.1
