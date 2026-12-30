"""Offline audio cleanup, two-pass loudness master and ebur128 verification."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from .contracts import SCHEMA_VERSION, validate_audio_report
from .project import append_provenance, read_json, write_json


def _checked(cmd: list[str]) -> subprocess.CompletedProcess:
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"Audio command failed: {' '.join(cmd[:6])} ...\n{r.stderr[-800:]}")
    return r


def measure_loudness(path: Path) -> dict:
    r = _checked(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
                  "-filter_complex", "ebur128=peak=true", "-f", "null", "-"])
    tail = r.stderr[r.stderr.rfind("Summary:"):] if "Summary:" in r.stderr else r.stderr[-2000:]
    i = re.search(r"I:\s*(-?[\d.]+)\s*LUFS", tail)
    p = re.search(r"Peak:\s*(-?[\d.]+)\s*dBFS", tail)
    l = re.search(r"LRA:\s*([\d.]+)\s*LU", tail)
    if not i or not p:
        raise RuntimeError("ebur128 measurement missing integrated loudness or true peak")
    return {"integrated_lufs": float(i.group(1)), "true_peak_dbfs": float(p.group(1)),
            "lra_lu": float(l.group(1)) if l else None}


def master_audio(pdir: Path, input_wav: Path | None = None, target_lufs: float = -14.0,
                 true_peak: float = -1.0, denoise: bool = True) -> dict:
    pdir = Path(pdir)
    src = Path(input_wav or (pdir / "analysis" / "cut_audio.wav"))
    if not src.is_file():
        raise FileNotFoundError(src)
    clean = pdir / "audio" / "clean.wav"
    chain = "highpass=f=80,acompressor=threshold=-18dB:ratio=3:attack=8:release=120"
    if denoise:
        chain += ",afftdn"
    _checked(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-af", chain,
              "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(clean)])

    m1 = _checked(["ffmpeg", "-hide_banner", "-nostats", "-i", str(clean),
                   "-af", f"loudnorm=I={target_lufs}:TP={true_peak}:LRA=11:print_format=json",
                   "-f", "null", "-"])
    matches = re.findall(r"\{\s*\"input_i\".*?\}", m1.stderr, flags=re.S)
    if not matches:
        raise RuntimeError("loudnorm pass 1 did not emit measurement JSON")
    m = json.loads(matches[-1])
    af = (f"loudnorm=I={target_lufs}:TP={true_peak}:LRA=11:measured_I={m['input_i']}:"
          f"measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:"
          f"measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    master = pdir / "audio" / "master.wav"
    _checked(["ffmpeg", "-v", "error", "-y", "-i", str(clean), "-af", af,
              "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(master)])
    measured = measure_loudness(master)
    doc = {
        "schemaVersion": SCHEMA_VERSION, "target_lufs": target_lufs, "target_true_peak_dbfs": true_peak,
        "denoise": denoise, "input_wav": str(src), **measured,
        "ok": abs(measured["integrated_lufs"] - target_lufs) <= 1.0
              and measured["true_peak_dbfs"] <= true_peak + 0.05,
    }
    validate_audio_report(doc)
    write_json(pdir / "audio" / "report.json", doc)
    append_provenance(pdir, {"stage": "audio.master", "result": "ok" if doc["ok"] else "warn",
                             "inputs": {"input_wav": src.name},
                             "outputs": ["audio/master.wav", "audio/report.json"]})
    return doc
