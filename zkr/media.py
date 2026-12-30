"""FFmpeg/FFprobe media adapters: probe, silence cut planning, audio extraction and proxy."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from .contracts import SCHEMA_VERSION, validate_cut_plan, validate_probe, validate_source
from .project import append_provenance, read_json, set_status, write_json


def _run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")


def _checked(cmd: list[str]) -> subprocess.CompletedProcess:
    r = _run(cmd)
    if r.returncode != 0:
        raise RuntimeError(f"FFmpeg command failed: {' '.join(cmd[:6])} ...\n{r.stderr[-1000:]}")
    return r


def source_path(pdir: Path) -> Path:
    src = validate_source(read_json(Path(pdir) / "source.json"))
    return Path(src["path"])


def probe(pdir: Path) -> dict:
    pdir = Path(pdir)
    src = source_path(pdir)
    r = _checked(["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", str(src)])
    raw = json.loads(r.stdout)
    doc = {
        "schemaVersion": SCHEMA_VERSION,
        "duration_s": round(float(raw["format"]["duration"]), 3),
        "streams": [{
            "codec_type": s["codec_type"], "codec_name": s["codec_name"],
            "width": s.get("width"), "height": s.get("height"),
            "pix_fmt": s.get("pix_fmt"), "r_frame_rate": s.get("r_frame_rate"),
            "sample_rate": s.get("sample_rate"), "channels": s.get("channels"),
        } for s in raw["streams"] if s["codec_type"] in ("video", "audio", "subtitle")],
        "format_name": raw["format"].get("format_name"),
        "size_bytes": int(raw["format"].get("size", 0)),
    }
    validate_probe(doc)
    write_json(pdir / "analysis" / "probe.json", doc)
    append_provenance(pdir, {"stage": "probe", "result": "ok",
                             "inputs": {"source": src.name}, "outputs": ["analysis/probe.json"]})
    set_status(pdir, "probed")
    return doc


def parse_silences(stderr: str) -> list[list[float]]:
    starts = [float(x) for x in re.findall(r"silence_start:\s*([\d.]+)", stderr)]
    ends = [float(x) for x in re.findall(r"silence_end:\s*([\d.]+)", stderr)]
    return [[round(s, 3), round(e, 3)] for s, e in zip(starts, ends)]


def merge_kept(duration: float, silences: list[list[float]], min_len: float = 0.2) -> list[list[float]]:
    kept, cur = [], 0.0
    for s, e in sorted(silences):
        if s - cur >= min_len:
            kept.append([round(cur, 3), round(s, 3)])
        cur = max(cur, e)
    if duration - cur >= min_len:
        kept.append([round(cur, 3), round(duration, 3)])
    return kept


def plan_cut(pdir: Path, threshold_db: float = -32.0, min_silence_s: float = 0.45) -> dict:
    pdir = Path(pdir)
    pr = validate_probe(read_json(pdir / "analysis" / "probe.json"))
    src = source_path(pdir)
    r = _checked(["ffmpeg", "-hide_banner", "-nostats", "-i", str(src),
                  "-af", f"silencedetect=noise={threshold_db}dB:d={min_silence_s}", "-f", "null", "-"])
    silences = parse_silences(r.stderr)
    kept = merge_kept(pr["duration_s"], silences)
    doc = {
        "schemaVersion": SCHEMA_VERSION, "duration_s": pr["duration_s"],
        "threshold_db": threshold_db, "min_silence_s": min_silence_s,
        "silences": silences, "kept": kept,
        "kept_total_s": round(sum(e - s for s, e in kept), 3),
    }
    validate_cut_plan(doc)
    write_json(pdir / "analysis" / "cut-plan.json", doc)
    append_provenance(pdir, {"stage": "cut_plan", "result": "ok",
                             "inputs": {"threshold_db": threshold_db, "min_silence_s": min_silence_s},
                             "outputs": ["analysis/cut-plan.json"]})
    return doc


def extract_cut_audio(pdir: Path, sample_rate: int = 16000, channels: int = 1) -> Path:
    """Concatenate kept audio ranges into one WAV aligned with the cut timeline."""
    pdir = Path(pdir)
    plan = validate_cut_plan(read_json(pdir / "analysis" / "cut-plan.json"))
    src = source_path(pdir)
    kept = plan["kept"]
    dst = pdir / "analysis" / "cut_audio.wav"
    if len(kept) == 1:
        s, e = kept[0]
        _checked(["ffmpeg", "-v", "error", "-y", "-ss", f"{s:.3f}", "-t", f"{e - s:.3f}",
                  "-i", str(src), "-vn", "-ar", str(sample_rate), "-ac", str(channels),
                  "-c:a", "pcm_s16le", str(dst)])
    else:
        inputs, parts, labels = [], [], []
        for i, (s, e) in enumerate(kept):
            inputs += ["-ss", f"{s:.3f}", "-t", f"{e - s:.3f}", "-i", str(src)]
            parts.append(f"[{i}:a]aresample={sample_rate},"
                         f"aformat=sample_fmts=s16:channel_layouts={'mono' if channels == 1 else 'stereo'},"
                         f"asetpts=PTS-STARTPTS[a{i}]")
            labels.append(f"[a{i}]")
        chain = "".join(labels) + f"concat=n={len(kept)}:v=0:a=1[out]"
        _checked(["ffmpeg", "-v", "error", "-y"] + inputs +
                 ["-filter_complex", ";".join(parts + [chain]), "-map", "[out]",
                  "-ar", str(sample_rate), "-ac", str(channels), "-c:a", "pcm_s16le", str(dst)])
    append_provenance(pdir, {"stage": "audio.extract", "result": "ok",
                             "inputs": {"cut_plan": "analysis/cut-plan.json"},
                             "outputs": ["analysis/cut_audio.wav"]})
    return dst


def cut_video(pdir: Path, out_name: str = "cut_video.mp4") -> Path:
    """Single-pass video cut using FFmpeg select expression (timeline foundation)."""
    pdir = Path(pdir)
    plan = validate_cut_plan(read_json(pdir / "analysis" / "cut-plan.json"))
    src = source_path(pdir)
    expr = "+".join(f"between(t,{s:.3f},{e:.3f})" for s, e in plan["kept"])
    dst = pdir / "cache" / out_name
    _checked(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-an",
              "-vf", f"select='{expr}',setpts=N/(30*TB)", "-fps_mode", "vfr",
              "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
              "-pix_fmt", "yuv420p", str(dst)])
    append_provenance(pdir, {"stage": "video.cut", "result": "ok",
                             "inputs": {"cut_plan": "analysis/cut-plan.json"},
                             "outputs": [f"cache/{out_name}"]})
    return dst


def make_proxy(pdir: Path, width: int = 360, height: int = 640) -> Path:
    """Fast low-resolution proxy for preview (keeps aspect via scale+pad)."""
    pdir = Path(pdir)
    src = source_path(pdir)
    dst = pdir / "cache" / "proxy.mp4"
    vf = (f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
          f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=#070A0F,format=yuv420p")
    _checked(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-an", "-vf", vf,
              "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", str(dst)])
    append_provenance(pdir, {"stage": "proxy", "result": "ok",
                             "inputs": {"source": src.name}, "outputs": ["cache/proxy.mp4"]})
    return dst
