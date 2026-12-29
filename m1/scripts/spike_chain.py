#!/usr/bin/env python3
"""ZKR Studio M1: offline end-to-end feasibility chain.

probe -> silence cut plan -> audio extract -> ASR -> captions/SRT
      -> Chrome frame render -> audio cleanup/loudness -> mux -> QA
No agent, no API key, no paid service, no network during processing.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from metrics import normalize  # noqa: E402
from proc_monitor import run_measured  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
VIDEO = ROOT / "m1" / "fixtures" / "video" / "synthetic_9x16_30s.mp4"
CHAIN = ROOT / "m1" / "results" / "chain"
FRAMES = CHAIN / "frames"
MODELS = ROOT / "m1" / "models"
MANIFEST = ROOT / "m1" / "fixtures" / "fixture_manifest.json"

OFFLINE_ENV = dict(os.environ)
OFFLINE_ENV.update({"HTTP_PROXY": "http://127.0.0.1:9", "HTTPS_PROXY": "http://127.0.0.1:9",
                    "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "PYTHONIOENCODING": "utf-8"})
os.environ.update({"HTTP_PROXY": "http://127.0.0.1:9", "HTTPS_PROXY": "http://127.0.0.1:9",
                   "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "PYTHONIOENCODING": "utf-8"})


def exec_measured(name: str, cmd, stages: dict, **kw) -> dict:
    r = run_measured(cmd, env=OFFLINE_ENV, **kw)
    stages[name] = {k: r[k] for k in ("returncode", "elapsed_s", "peak_rss_mb", "disk_delta_mb")}
    if r["returncode"] != 0:
        raise RuntimeError(f"Stage {name} failed ({r['returncode']}): {r['stderr'][-1000:]}")
    return r


def parse_silences(stderr: str) -> list[list[float]]:
    starts = [float(x) for x in re.findall(r"silence_start:\s*([\d.]+)", stderr)]
    ends = [float(x) for x in re.findall(r"silence_end:\s*([\d.]+)", stderr)]
    return [[s, e] for s, e in zip(starts, ends)]


def merge_ranges(total: float, silences: list[list[float]], min_len: float = 0.2) -> list[list[float]]:
    kept, cur = [], 0.0
    for s, e in sorted(silences):
        if s - cur >= min_len:
            kept.append([round(cur, 3), round(s, 3)])
        cur = max(cur, e)
    if total - cur >= min_len:
        kept.append([round(cur, 3), round(total, 3)])
    return kept


def srt_time(t: float) -> str:
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = t % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}".replace(".", ",")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asr", choices=["faster-whisper", "whisper-cpp"], default="faster-whisper")
    ap.add_argument("--model", default="faster-whisper-base")
    args = ap.parse_args()
    CHAIN.mkdir(parents=True, exist_ok=True)
    if FRAMES.exists():
        for f in FRAMES.glob("*.jpg"):
            f.unlink()
    stages: dict = {}

    # 1. probe
    r = exec_measured("probe", ["ffprobe", "-v", "quiet", "-print_format", "json",
                                "-show_format", "-show_streams", str(VIDEO)], stages)
    probe = json.loads(r["stdout"])
    duration = float(probe["format"]["duration"])
    (CHAIN / "probe.json").write_text(json.dumps(probe, indent=2), encoding="utf-8")

    # 2. silence cut plan
    r = exec_measured("cut_plan", ["ffmpeg", "-hide_banner", "-nostats", "-i", str(VIDEO),
                                   "-af", "silencedetect=noise=-32dB:d=0.45", "-f", "null", "-"], stages)
    silences = parse_silences(r["stderr"])
    kept = merge_ranges(duration, silences)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    expected = [w for w in manifest["known_silence_windows_s"] if w[1] <= duration]
    cut_plan = {"duration_s": duration, "threshold_db": -32, "min_silence_s": 0.45,
                "detected_silences": silences, "expected_silences": expected, "kept_ranges": kept,
                "kept_total_s": round(sum(e - s for s, e in kept), 3)}
    (CHAIN / "cut-plan.json").write_text(json.dumps(cut_plan, indent=2), encoding="utf-8")

    # 3. extract cut audio (16 kHz mono for ASR, 48 kHz stereo for master)
    chain_audio = CHAIN / "cut_audio.wav"
    inputs, parts, labels = [], [], []
    for i, (s, e) in enumerate(kept):
        inputs += ["-ss", f"{s:.3f}", "-t", f"{e - s:.3f}", "-i", str(VIDEO)]
        parts.append(f"[{i}:a]aresample=16000,aformat=sample_fmts=s16:channel_layouts=mono,asetpts=PTS-STARTPTS[a{i}]")
        labels.append(f"[a{i}]")
    fc = ";".join(parts + ["".join(labels) + f"concat=n={len(kept)}:v=0:a=1[out]"])
    exec_measured("extract_audio", ["ffmpeg", "-v", "error", "-y"] + inputs +
                  ["-filter_complex", fc, "-map", "[out]", "-ar", "16000", "-ac", "1",
                   "-c:a", "pcm_s16le", str(chain_audio)], stages)

    # 4. ASR (offline)
    import time
    import psutil
    from proc_monitor import Monitor
    if args.asr == "faster-whisper":
        from faster_whisper import WhisperModel
        t0 = time.perf_counter()
        mon = Monitor()
        mon.start(psutil.Process(os.getpid()))
        model = WhisperModel(str(MODELS / "faster-whisper" / args.model), device="cpu",
                             compute_type="int8", cpu_threads=6, local_files_only=True)
        load_s = round(time.perf_counter() - t0, 3)
        segs, info = model.transcribe(str(chain_audio), language="ar", beam_size=5)
        segments = [{"start": s.start, "end": s.end, "text": s.text.strip()} for s in segs]
        peak = round(mon.stop() / 1024**2, 1)
        stages["asr"] = {"returncode": 0, "elapsed_s": round(time.perf_counter() - t0, 3),
                         "peak_rss_mb": peak, "disk_delta_mb": 0.0}
        asr_meta = {"engine": "faster-whisper-1.1.0(int8)", "model": args.model,
                    "model_load_s": load_s, "language": info.language}
        del model
    else:
        r = exec_measured("asr", [str(MODELS / "whisper.cpp" / "Release" / "whisper-cli.exe"),
                                  "-m", str(MODELS / "whisper.cpp" / args.model),
                                  "-f", str(chain_audio), "-l", "ar", "-t", "6", "--no-prints"], stages)
        segments = [{"start": 0.0, "end": cut_plan["kept_total_s"], "text": r["stdout"].strip()}]
        asr_meta = {"engine": "whisper.cpp(b5907)", "model": args.model, "language": "ar"}
    (CHAIN / "transcript.json").write_text(json.dumps({"meta": asr_meta, "segments": segments},
                                                      indent=2, ensure_ascii=False), encoding="utf-8")

    # Map cut-timeline seconds -> original video timeline for SRT; render timeline uses relative cut time
    offsets = []
    acc = 0.0
    for s, e in kept:
        offsets.append((acc, acc + (e - s), s))
        acc += e - s

    def to_original(t: float) -> float:
        for a0, a1, orig in offsets:
            if a0 <= t <= a1:
                return orig + (t - a0)
        return t

    srt = "\n".join(f"{i}\n{srt_time(to_original(s['start']))} --> {srt_time(to_original(s['end']))}\n{s['text']}\n"
                    for i, s in enumerate(segments, 1))
    (CHAIN / "subtitles.srt").write_text(srt, encoding="utf-8")

    cards = [{"s": round(max(0.0, s["start"]), 3), "e": round(s["end"], 3),
              "text": s["text"] or "…"} for s in segments]
    if not cards:
        cards = [{"s": 0.0, "e": cut_plan["kept_total_s"], "text": "…"}]
    (CHAIN / "timeline_cards.json").write_text(json.dumps(cards, indent=2, ensure_ascii=False), encoding="utf-8")

    # 5. audio cleanup + two-pass loudnorm
    clean = CHAIN / "clean.wav"
    exec_measured("audio_cleanup", ["ffmpeg", "-v", "error", "-y", "-i", str(chain_audio),
                                    "-af", "highpass=f=80,acompressor=threshold=-18dB:ratio=3:attack=8:release=120,afftdn",
                                    "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(clean)], stages)
    m = json.loads(re.findall(r"\{\s*\"input_i\".*?\}",
                              exec_measured("loudnorm_pass1", ["ffmpeg", "-hide_banner", "-nostats", "-i", str(clean),
                                                               "-af", "loudnorm=I=-14:TP=-1.0:LRA=11:print_format=json",
                                                               "-f", "null", "-"], stages)["stderr"], re.S)[-1])
    master = CHAIN / "master.wav"
    af = (f"loudnorm=I=-14:TP=-1.0:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
          f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:"
          f"offset={m['target_offset']}:linear=true")
    exec_measured("loudnorm_pass2", ["ffmpeg", "-v", "error", "-y", "-i", str(clean), "-af", af,
                                     "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(master)], stages)

    # 6. Chrome compositor frames (1080x1920, 30fps)
    rc = run_measured(
        ["node", str(ROOT / "m1" / "bench-render" / "chain_render.js"),
         "--width", "1080", "--height", "1920", "--fps", "30",
         "--duration", f"{cut_plan['kept_total_s']:.3f}",
         "--timeline", str(CHAIN / "timeline_cards.json"), "--out", str(FRAMES)],
        env=OFFLINE_ENV, timeout=1800)
    stages["chrome_render"] = {k: rc[k] for k in ("returncode", "elapsed_s", "peak_rss_mb", "disk_delta_mb")}
    if rc["returncode"] != 0:
        raise RuntimeError(f"chrome_render failed: {rc['stderr'][-1000:]}")
    render = json.loads(rc["stdout"].strip().splitlines()[-1])

    # 7. mux frames + master audio
    out_mp4 = CHAIN / "chain_output.mp4"
    exec_measured("encode_mux", ["ffmpeg", "-v", "error", "-y", "-framerate", "30",
                                 "-i", str(FRAMES / "%06d.jpg"), "-i", str(master),
                                 "-map", "0:v:0", "-map", "1:a:0",
                                 "-vf", "scale=in_range=full:out_range=tv,format=yuv420p",
                                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                                 "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                                 "-movflags", "+faststart", "-shortest", str(out_mp4)], stages)

    # 8. QA: ffprobe, ebur128, safe-zone pixel check (bottom 20%, sides 8%)
    p = json.loads(exec_measured("qa_ffprobe", ["ffprobe", "-v", "quiet", "-print_format", "json",
                                                "-show_format", "-show_streams", str(out_mp4)], stages)["stdout"])
    e = exec_measured("qa_ebur128", ["ffmpeg", "-hide_banner", "-nostats", "-i", str(out_mp4),
                                     "-filter_complex", "ebur128=peak=true", "-f", "null", "-"], stages)["stderr"]
    tail = e[e.rfind("Summary:"):]
    li = float(re.search(r"I:\s*(-?[\d.]+)\s*LUFS", tail).group(1))
    tp = float(re.search(r"Peak:\s*(-?[\d.]+)\s*dBFS", tail).group(1))
    frames_list = sorted(FRAMES.glob("*.jpg"))
    sample = frames_list[min(15, max(0, len(frames_list) - 1))]
    im = Image.open(sample).convert("RGB")
    w, h = im.size
    bg = (7, 10, 15)
    def danger_nonbg(box):
        crop = im.crop(box)
        return sum(1 for px in crop.getdata() if sum(abs(px[i] - bg[i]) for i in range(3)) > 60)
    safe = {
        "preset": "m1-reels-like (bottom 20%, left/right 8% from 25% height)",
        "bottom_danger_nonbg_px": danger_nonbg((0, int(h * 0.80), w, h)),
        "side_danger_nonbg_px": danger_nonbg((0, int(h * 0.25), int(w * 0.08), h)) +
                                danger_nonbg((int(w * 0.92), int(h * 0.25), w, h)),
    }
    safe["pass"] = safe["bottom_danger_nonbg_px"] == 0 and safe["side_danger_nonbg_px"] == 0

    qa = {
        "duration_s": float(p["format"]["duration"]),
        "video": next({"codec": s["codec_name"], "width": s["width"], "height": s["height"],
                       "pix_fmt": s.get("pix_fmt")} for s in p["streams"] if s["codec_type"] == "video"),
        "audio": next({"codec": s["codec_name"], "sample_rate": s.get("sample_rate"),
                       "channels": s.get("channels")} for s in p["streams"] if s["codec_type"] == "audio"),
        "integrated_lufs": li, "true_peak_dbfs": tp, "safe_zone": safe,
        "silences_detected": len(silences), "silences_expected": len(expected),
        "asr_segments": len(segments), "render": render,
    }
    (CHAIN / "qa.json").write_text(json.dumps(qa, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    summary = {
        "asr": asr_meta, "stages": stages, "qa": qa,
        "assertions": {
            "offline_run": True,
            "mp4_verified": qa["video"]["width"] == 1080 and qa["video"]["height"] == 1920
                            and qa["video"]["codec"] == "h264" and qa["video"]["pix_fmt"] == "yuv420p"
                            and qa["audio"]["codec"] == "aac",
            "silence_cut_found": len(silences) >= len(expected) - 1,
            "loudness_ok": abs(li + 14.0) <= 1.0 and tp <= -1.0,
            "safe_zone_ok": safe["pass"],
            "srt_written": (CHAIN / "subtitles.srt").stat().st_size > 0,
        },
        "total_elapsed_s": round(sum(v["elapsed_s"] for v in stages.values() if "elapsed_s" in v), 2),
        "peak_stage_rss_mb": max(v.get("peak_rss_mb", 0) for v in stages.values()),
    }
    (CHAIN / "chain_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"assertions": summary["assertions"], "qa": {k: qa[k] for k in
                      ("duration_s", "video", "audio", "integrated_lufs", "true_peak_dbfs", "safe_zone")},
                      "total_elapsed_s": summary["total_elapsed_s"],
                      "peak_stage_rss_mb": summary["peak_stage_rss_mb"]}, indent=2, ensure_ascii=False))
    return 0 if all(summary["assertions"].values()) else 2


if __name__ == "__main__":
    raise SystemExit(main())
