#!/usr/bin/env python3
"""M6 feasibility spike: DeepFilterNet denoise + sherpa-onnx Piper Arabic TTS on target CPU."""
from __future__ import annotations

import json, os, subprocess, sys, time, wave
from pathlib import Path

import numpy as np
import psutil

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "m1" / "scripts"))
from proc_monitor import Monitor  # noqa: E402
from zkr.audio import measure_loudness  # noqa: E402

OUT = ROOT / "m6" / "results"
OUT.mkdir(parents=True, exist_ok=True)
DF = ROOT / "m1" / "models" / "denoise" / "deep-filter.exe"
ONNX = ROOT / "m1" / "models" / "tts" / "ar_emirati_female.onnx"
META = ROOT / "m1" / "models" / "tts" / "ar_emirati_female.onnx.json"


def peak_rss_mb():
    return round(psutil.Process(os.getpid()).memory_info().rss / 1024**2, 1)


def build_noisy_fixture() -> Path:
    # 5 s FLEURS Arabic speech mixed with white noise at ~-12 dB SNR
    src = ROOT / "m1" / "fixtures" / "speech" / "fleurs_ar_eg_01.wav"
    with wave.open(str(src), "rb") as w:
        sr = w.getframerate(); data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    data = data[:sr * 5]
    rng = np.random.default_rng(42)
    noise = rng.normal(0, 0.045, len(data)).astype(np.float32)
    noisy = np.clip(data + noise, -0.98, 0.98)
    dst = OUT / "spike_noisy_5s.wav"
    with wave.open(str(dst), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((noisy * 32767).astype(np.int16).tobytes())
    return dst


def benchmark_denoise(noisy: Path) -> dict:
    results = {"input_loudness": measure_loudness(noisy), "presets": {}}
    for name, atten in (("light", 15), ("balanced", 35), ("strong", 100)):
        outdir = OUT / ("spike_df_" + name)
        outdir.mkdir(exist_ok=True)
        d0 = time.perf_counter()
        r = subprocess.run([str(DF), "-a", str(atten), "-o", str(outdir), str(noisy)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        elapsed = round(time.perf_counter() - d0, 3)
        if r.returncode != 0:
            results["presets"][name] = {"error": r.stderr[-300:]}
            continue
        produced = sorted(outdir.glob("*.wav"))
        if not produced:
            results["presets"][name] = {"error": "no wav output", "stdout": r.stdout[-300:]}
            continue
        with wave.open(str(produced[0]), "rb") as w:
            sr, ch, n = w.getframerate(), w.getnchannels(), w.getnframes()
        loud = measure_loudness(produced[0])
        results["presets"][name] = {"atten_lim_db": atten, "elapsed_s": elapsed,
                                    "rtf": round(elapsed / 5.0, 3),
                                    "sample_rate": sr, "channels": ch,
                                    "duration_s": round(n / sr, 3), "loudness": loud,
                                    "clipped": loud["true_peak_dbfs"] > -0.05}
    return results


def ensure_sherpa_model(meta: dict) -> Path:
    """Add sample_rate metadata expected by sherpa-onnx VITS (Piper stores it in .onnx.json)."""
    import onnx
    target = ONNX.with_name("ar_emirati_female_sherpa.onnx")
    if not target.exists():
        m = onnx.load(str(ONNX))
        for key, value in (("sample_rate", str(int(meta["audio"]["sample_rate"]))),
                           ("n_speakers", str(int(meta.get("num_speakers", 1)))),
                           ("language", str((meta.get("language") or {}).get("code", "ar"))),
                           ("comment", "piper")):
            prop = m.metadata_props.add()
            prop.key = key
            prop.value = value
        onnx.save(m, str(target))
    return target


def benchmark_tts() -> dict:
    import sherpa_onnx as so
    meta = json.loads(META.read_text(encoding="utf-8"))
    model_path = ensure_sherpa_model(meta)
    # Derive tokens.txt from Piper phoneme_id_map (sorted by ID)
    pm = meta["phoneme_id_map"]
    tokens = OUT / "spike_ar_tokens.txt"
    lines, seen = [], set()
    for phon, ids in pm.items():
        if len(phon) != 1:
            continue
        for idx in ids:
            if (phon, idx) not in seen:
                seen.add((phon, idx))
                lines.append(f"{phon} {idx}")
    tokens.write_text("\n".join(lines) + "\n", encoding="utf-8")
    t0 = time.perf_counter()
    tts = so.OfflineTts(so.OfflineTtsConfig(
        model=so.OfflineTtsModelConfig(
            vits=so.OfflineTtsVitsModelConfig(model=str(model_path), tokens=str(tokens), lexicon=""),
            provider="cpu", num_threads=4),
        max_num_sentences=1))
    load_s = round(time.perf_counter() - t0, 3)
    text = "مرحباً بكم في استوديو ZKR"
    t1 = time.perf_counter()
    audio = tts.generate(text, sid=0, speed=1.0)
    gen_s = round(time.perf_counter() - t1, 3)
    samples = np.asarray(audio.samples, dtype=np.float32)
    sr = int(audio.sample_rate)
    rms = float(np.sqrt(np.mean(samples ** 2))) if len(samples) else 0.0
    dst = OUT / "spike_tts_ar.wav"
    with wave.open(str(dst), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((np.clip(samples, -0.98, 0.98) * 32767).astype(np.int16).tobytes())
    return {"model_load_s": load_s, "generate_s": gen_s, "sample_rate": sr,
            "samples": len(samples), "duration_s": round(len(samples) / sr, 3),
            "rtf": round(gen_s / max(0.01, len(samples) / sr), 3),
            "rms": round(rms, 5), "non_silent": rms > 0.001,
            "loudness": measure_loudness(dst), "output": str(dst)}


def main() -> int:
    noisy = build_noisy_fixture()
    report = {"denoise": benchmark_denoise(noisy), "tts": benchmark_tts(),
              "process_peak_rss_mb": peak_rss_mb()}
    (OUT / "spike_benchmark.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
