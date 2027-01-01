"""Optional, consent-gated local denoising with deterministic FFmpeg fallback (ADR-010)."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import time
import wave
from pathlib import Path

from ..audio import measure_loudness
from ..project import append_provenance, read_json, write_json

ROOT = Path(__file__).resolve().parents[2]
DF_BIN = ROOT / "m1" / "models" / "denoise" / "deep-filter.exe"

PRESETS = {
    "light": {"ffmpeg_nf": -20, "df_atten": 15, "label": "Light"},
    "balanced": {"ffmpeg_nf": -25, "df_atten": 35, "label": "Balanced"},
    "strong": {"ffmpeg_nf": -30, "df_atten": 100, "label": "Strong"},
}
MAX_DURATION_S = 600


def _checked(cmd: list[str]) -> subprocess.CompletedProcess:
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"Denoise command failed: {' '.join(cmd[:6])}\n{r.stderr[-600:]}")
    return r


def analyse_audio(path: Path) -> dict:
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(p)
    r = _checked(["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", str(p)])
    info = json.loads(r.stdout)
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    if not a:
        raise ValueError("File has no audio stream")
    loud = measure_loudness(p)
    return {"duration_s": round(float(info["format"]["duration"]), 3),
            "sample_rate": int(a.get("sample_rate", 0)), "channels": int(a.get("channels", 0)),
            "codec": a.get("codec_name"), "loudness": loud,
            "clipping": loud["true_peak_dbfs"] > -0.05}


def denoise(pdir: Path, source: Path | None = None, preset: str = "balanced",
            engine: str = "ffmpeg", makeup: bool = True, progress=None) -> dict:
    """Process a copy of source; original is never overwritten."""
    pdir = Path(pdir)
    if preset not in PRESETS:
        raise ValueError(f"Unknown denoise preset: {preset}; choose {list(PRESETS)}")
    if engine not in ("ffmpeg", "deepfilter"):
        raise ValueError("engine must be ffmpeg or deepfilter")
    if engine == "deepfilter" and not DF_BIN.is_file():
        raise FileNotFoundError(f"DeepFilterNet binary not installed: {DF_BIN}")
    src = Path(source or (pdir / "analysis" / "cut_audio.wav"))
    before = analyse_audio(src)
    if before["duration_s"] > MAX_DURATION_S:
        raise ValueError(f"Audio exceeds {MAX_DURATION_S} s M6 limit")

    # Preserve an untouched reference copy for A/B preview
    original = pdir / "audio" / "original.wav"
    if not original.exists():
        shutil.copyfile(src, original)

    if progress:
        progress("analysing", 10)
    out = pdir / "audio" / "denoised.wav"
    t0 = time.perf_counter()
    tmp = pdir / "audio" / ("denoise_df.wav" if engine == "deepfilter" else "denoised_tmp.wav")
    if engine == "deepfilter":
        df_dir = pdir / "cache" / "deepfilter_out"
        df_dir.mkdir(parents=True, exist_ok=True)
        _checked([str(DF_BIN), "-a", str(PRESETS[preset]["df_atten"]), "-o", str(df_dir), str(src)])
        produced = sorted(df_dir.glob("*.wav"))
        if not produced:
            raise RuntimeError("DeepFilterNet produced no audio")
        shutil.copyfile(produced[0], tmp)
    else:
        nf = PRESETS[preset]["ffmpeg_nf"]
        _checked(["ffmpeg", "-v", "error", "-y", "-i", str(src),
                  "-af", f"highpass=f=80,afftdn=nf={nf}", "-ar", "48000", "-ac", "2",
                  "-c:a", "pcm_s16le", str(tmp)])
    if progress:
        progress("normalising", 70)
    # Optional loudness makeup: match input loudness within ~1 LUFS without clipping
    after_tmp = measure_loudness(tmp)
    gain_db = max(-12.0, min(12.0, before["loudness"]["integrated_lufs"] - after_tmp["integrated_lufs"])) if makeup else 0.0
    peak_with_gain = after_tmp["true_peak_dbfs"] + gain_db
    if peak_with_gain > -1.0:
        gain_db = min(gain_db, -1.0 - after_tmp["true_peak_dbfs"])
    filt = f"volume={gain_db:.2f}dB,alimiter=limit=0.89:level=false" if abs(gain_db) > 0.05 else "anull"
    _checked(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), "-af", filt,
              "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(out)])
    elapsed = round(time.perf_counter() - t0, 3)
    after = analyse_audio(out)
    doc = {"schemaVersion": 1, "preset": preset, "engine": engine, "makeup_db": round(gain_db, 2),
           "source": str(src), "original_copy": str(original.name), "output": str(out.name),
           "before": before, "after": after, "elapsed_s": elapsed,
           "rtf": round(elapsed / max(0.01, before["duration_s"]), 3),
           "ok": not after["clipping"] and abs(after["loudness"]["integrated_lufs"] - before["loudness"]["integrated_lufs"]) <= 1.5}
    write_json(pdir / "audio" / "denoise_report.json", doc)
    append_provenance(pdir, {"stage": "audio.denoise", "result": "ok" if doc["ok"] else "warn",
                             "inputs": {"preset": preset, "engine": engine, "makeup": makeup},
                             "outputs": ["audio/denoised.wav", "audio/denoise_report.json"]})
    if progress:
        progress("done", 100)
    return doc
