#!/usr/bin/env python3
"""M6 end-to-end audio intelligence benchmark on the target machine (ADR-010, M6_BENCHMARK_PLAN)."""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
import time
import wave
from pathlib import Path

import numpy as np
import psutil

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "m1" / "scripts"))

import os
from proc_monitor import Monitor  # noqa: E402
from zkr import services  # noqa: E402
from zkr.m6 import denoise, tts, voice_profiles  # noqa: E402
from zkr.project import create_project  # noqa: E402

OUT = ROOT / "m6" / "results"
OUT.mkdir(parents=True, exist_ok=True)


def stage(name: str, fn, report: dict):
    mon = Monitor()
    proc = psutil.Process(os.getpid())
    mon.start(proc)
    d0 = shutil.disk_usage("C:\\").free
    t0 = time.perf_counter()
    result = fn()
    elapsed = round(time.perf_counter() - t0, 3)
    peak = round(mon.stop() / 1024**2, 1)
    report["stages"][name] = {"elapsed_s": elapsed, "peak_rss_mb": peak,
                              "disk_delta_mb": round((d0 - shutil.disk_usage("C:\\").free) / 1024**2, 2)}
    return result


def main() -> int:
    src = OUT / "spike_noisy_5s.wav"
    if not src.is_file():
        raise FileNotFoundError(f"Run m6/scripts/feasibility_spike.py first: {src}")
    w = Path(tempfile.mkdtemp(prefix="zkr-m6-bench-"))
    pdir = create_project("M6 Benchmark", workspace=w, source=src, language="ar")

    def call(cap, args=None):
        return services.invoke(cap, {"project_id": pdir.name, **(args or {})}, workspace=w)["result"]

    report: dict = {"machine": "HP EliteBook 845 G8 / Ryzen 5 PRO 5650U / 15.3 GB RAM", "stages": {}}
    for cap in ("probe", "plan_cut", "extract_audio", "audio_master"):
        stage(cap, lambda c=cap: call(c, {}), report)

    # Denoise: deterministic FFmpeg presets + optional DeepFilterNet
    results = {}
    for preset in ("light", "balanced", "strong"):
        results[f"ffmpeg_{preset}"] = stage(
            f"denoise_ffmpeg_{preset}",
            lambda p=preset: call("denoise_apply", {"preset": p, "engine": "ffmpeg", "makeup": True})["report"], report)
    if denoise.DF_BIN.is_file():
        results["deepfilter_balanced"] = stage(
            "denoise_deepfilter_balanced",
            lambda: call("denoise_apply", {"preset": "balanced", "engine": "deepfilter", "makeup": True})["report"],
            report)
        # Determinism: identical WAV bytes for same input + settings
        call("denoise_apply", {"preset": "balanced", "engine": "ffmpeg", "makeup": True})
        h1 = hashlib.sha256((pdir / "audio" / "denoised.wav").read_bytes()).hexdigest()
        call("denoise_apply", {"preset": "balanced", "engine": "ffmpeg", "makeup": True})
        h2 = hashlib.sha256((pdir / "audio" / "denoised.wav").read_bytes()).hexdigest()
        report["denoise_deterministic"] = h1 == h2
    else:
        report["denoise_deterministic"] = None

    # TTS: three languages + determinism + timeline insertion
    segs = {}
    for lang, text in (("ar", "مرحباً بكم في استوديو ZKR"),
                       ("en", "Hello, welcome to ZKR Studio."),
                       ("fr", "Bonjour, bienvenue dans le studio.")):
        segs[lang] = stage(f"tts_{lang}",
                           lambda l=lang, t=text: call("tts_generate", {"text": t, "language": l})["segment"], report)
    call("tts_insert", {"segment_id": segs["ar"]["id"], "start_s": 0.75})
    manifest = call("tts_segments_get", {})["segments"]
    assert len(manifest) == 3 and all(s["ai_generated"] for s in manifest)
    assert any(s["id"] == segs["ar"]["id"] and s["start_s"] == 0.75 for s in manifest)

    # Consent-gated voice profile lifecycle
    def profiles_cycle():
        cons = "I confirm this is my own voice and authorize local metadata storage."
        p = voice_profiles.create_profile("Benchmark Voice", True, cons, "Narration", workspace=w)
        assert voice_profiles.rename_profile(p["id"], "Renamed", w)["name"] == "Renamed"
        assert voice_profiles.delete_profile(p["id"], w) is True
        return True
    stage("voice_profiles_lifecycle", profiles_cycle, report)

    report["denoise"] = {k: {"rtf": v["rtf"], "elapsed_s": v["elapsed_s"], "ok": v["ok"],
                             "before_lufs": v["before"]["loudness"]["integrated_lufs"],
                             "after_lufs": v["after"]["loudness"]["integrated_lufs"],
                             "after_tp_dbfs": v["after"]["loudness"]["true_peak_dbfs"],
                             "clipping": v["after"]["clipping"], "makeup_db": v["makeup_db"]}
                         for k, v in results.items()}
    report["tts"] = {k: {"provider": v["provider"], "duration_s": v["duration_s"],
                         "rms": v["rms"], "sample_rate": v["sample_rate"], "ai_generated": v["ai_generated"]}
                     for k, v in segs.items()}
    report["models"] = {
        "denoise_bin_mb": round(denoise.DF_BIN.stat().st_size / 1048576, 1) if denoise.DF_BIN.is_file() else None,
        "model_dirs_mb": {d.name: round(sum(f.stat().st_size for f in d.rglob("*") if f.is_file()) / 1048576, 1)
                          for d in (ROOT / "m1" / "models" / "tts" / "kokoro",
                                    ROOT / "m1" / "models" / "tts" / "tiny_voca_ar") if d.exists()},
    }
    report["capabilities"] = len(services.HANDLERS)
    report["total_elapsed_s"] = round(sum(v["elapsed_s"] for v in report["stages"].values()), 2)
    report["peak_stage_rss_mb"] = max(v["peak_rss_mb"] for v in report["stages"].values())
    (OUT / "benchmark.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"total_elapsed_s": report["total_elapsed_s"],
                      "peak_stage_rss_mb": report["peak_stage_rss_mb"],
                      "denoise_deterministic": report["denoise_deterministic"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
