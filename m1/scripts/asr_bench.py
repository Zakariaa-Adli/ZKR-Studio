#!/usr/bin/env python3
"""ZKR Studio M1: ASR engine bake-off (offline inference, measurable CPU/RAM/speed/accuracy)."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from metrics import wer_cer  # noqa: E402
from proc_monitor import run_measured  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "m1" / "fixtures" / "fixture_manifest.json"
MODELS = ROOT / "m1" / "models"
RESULTS = ROOT / "m1" / "results"
OUT = RESULTS / "asr"
OUT.mkdir(parents=True, exist_ok=True)

OFFLINE_ENV = dict(os.environ)
OFFLINE_ENV.update({"HTTP_PROXY": "http://127.0.0.1:9", "HTTPS_PROXY": "http://127.0.0.1:9",
                    "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "PYTHONIOENCODING": "utf-8"})
os.environ.update({"HTTP_PROXY": "http://127.0.0.1:9", "HTTPS_PROXY": "http://127.0.0.1:9",
                   "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"})


def transcribe_faster_whisper(model_dir: Path, wav: Path, lang: str) -> tuple[str, dict]:
    worker = Path(__file__).resolve().parent / "asr_fw_worker.py"
    r = run_measured([sys.executable, str(worker), "--model-dir", str(model_dir),
                      "--wav", str(wav), "--lang", lang if lang != "ary" else "ar"],
                     timeout=1800, env=OFFLINE_ENV)
    if r["returncode"] != 0:
        raise RuntimeError(f"faster-whisper worker failed: {r['stderr'][-600:]}")
    meta = json.loads(r["stdout"].strip().splitlines()[-1])
    meta["peak_rss_mb"] = r["peak_rss_mb"]
    meta["disk_delta_mb"] = r["disk_delta_mb"]
    return meta["text"], meta


def transcribe_whisper_cpp(bin_path: Path, model_path: Path, wav: Path, lang: str) -> tuple[str, dict]:
    import time
    t0 = time.perf_counter()
    cmd = [str(bin_path), "-m", str(model_path), "-f", str(wav), "-l", lang if lang != "ary" else "ar",
           "-t", "6", "--no-timestamps", "--no-prints"]
    p = run_measured(cmd, timeout=1800, env=OFFLINE_ENV)
    elapsed = round(time.perf_counter() - t0, 3)
    if p["returncode"] != 0:
        raise RuntimeError(f"whisper.cpp failed: {p['stderr'][-600:]}")
    text = " ".join(line.strip() for line in p["stdout"].splitlines() if line.strip()
                    and not line.startswith("whisper_") and not line.startswith("ggml_"))
    return text, {"inference_s": elapsed, "peak_rss_mb": p["peak_rss_mb"],
                  "disk_delta_mb": p["disk_delta_mb"]}


def main() -> int:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    fixtures = [e for e in manifest["speech"] if e["transcript_kind"] == "exact"]
    darija = [e for e in manifest["speech"] if e["transcript_kind"] != "exact"]
    results: dict = {"environment": {"offline_env": True, "cpu_threads": 6}, "runs": [], "qualitative": []}

    fw_models = sorted(p.name for p in (MODELS / "faster-whisper").glob("*")
                       if p.is_dir() and all((p / f).exists() for f in ("model.bin", "config.json", "tokenizer.json"))) \
        if (MODELS / "faster-whisper").exists() else []
    cpp_bin = MODELS / "whisper.cpp" / "Release" / "whisper-cli.exe"
    cpp_models = sorted(p.name for p in (MODELS / "whisper.cpp").glob("ggml-*.bin")) if (MODELS / "whisper.cpp").exists() else []
    results["models"] = {"faster_whisper": fw_models, "whisper_cpp": cpp_models if cpp_bin.exists() else []}

    for name in fw_models:
        mdir = MODELS / "faster-whisper" / name
        size_mb = round(sum(f.stat().st_size for f in mdir.rglob("*") if f.is_file()) / 1024**2, 1)
        for fx in fixtures:
            wav = ROOT / fx["path"]
            try:
                text, meta = transcribe_faster_whisper(mdir, wav, fx["language"])
                results["runs"].append({
                    "engine": "faster-whisper-1.1.0(int8)", "model": name, "model_size_mb": size_mb,
                    "fixture": fx["id"], "language": fx["language"], "duration_s": fx["duration_s"],
                    "hypothesis": text, "scores": wer_cer(fx["transcript"], text, fx["language"]), **meta,
                })
            except Exception as exc:  # noqa: BLE001
                results["runs"].append({"engine": "faster-whisper-1.1.0(int8)", "model": name,
                                        "fixture": fx["id"], "error": str(exc)})

    if cpp_bin.exists():
        for model in cpp_models:
            mpath = MODELS / "whisper.cpp" / model
            size_mb = round(mpath.stat().st_size / 1024**2, 1)
            for fx in fixtures + darija:
                wav = ROOT / fx["path"]
                try:
                    text, meta = transcribe_whisper_cpp(cpp_bin, mpath, wav, fx["language"])
                    entry = {
                        "engine": "whisper.cpp(b5907-cpu-x64)", "model": model, "model_size_mb": size_mb,
                        "fixture": fx["id"], "language": fx["language"], "duration_s": fx["duration_s"],
                        "hypothesis": text, "scores": wer_cer(fx["transcript"], text, fx["language"]), **meta,
                    }
                    if fx["transcript_kind"] != "exact":
                        results["qualitative"].append(entry)
                    else:
                        results["runs"].append(entry)
                except Exception as exc:  # noqa: BLE001
                    results["runs"].append({"engine": "whisper.cpp", "model": model,
                                            "fixture": fx["id"], "error": str(exc)})

    (OUT / "asr_bench.json").write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    summary = []
    for r in results["runs"]:
        if "error" in r:
            summary.append(f"| {r['engine']} | {r['model']} | {r['fixture']} | ERROR: {r['error'][:80]} |")
        else:
            s = r["scores"]
            summary.append(
                f"| {r['engine']} | {r['model']} | {r['fixture']} | {r['duration_s']} s | "
                f"{r['inference_s']} s ({r['inference_s']/r['duration_s']:.2f}x) | "
                f"{r.get('peak_rss_mb', 'n/a')} | {s['wer'] if s['wer'] is not None else 'n/a'} | "
                f"{s['cer'] if s['cer'] is not None else 'n/a'} |"
            )
    md = ["# M1 ASR Engine Bake-off", "",
          "Offline inference: `HF_HUB_OFFLINE=1`, invalid HTTP/HTTPS proxy, local model paths only.",
          "WER/CER computed on exact FLEURS reference transcripts (normalised); Darija has no exact transcript and is reported qualitatively only.",
          "", "| Engine | Model | Fixture | Audio | Inference | Peak RSS MB | WER | CER |",
          "| --- | --- | --- | --- | --- | --- | --- | --- |", *summary, ""]
    (OUT / "asr_bench.md").write_text("\n".join(md), encoding="utf-8")
    print(json.dumps({"runs": len(results["runs"]), "qualitative": len(results["qualitative"]),
                      "errors": sum(1 for r in results["runs"] if "error" in r)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
