#!/usr/bin/env python3
"""ZKR Studio M1: audio cleanup, loudness master and FFmpeg x264 encoding verification."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from proc_monitor import run_measured  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
AUDIO = ROOT / "m1" / "fixtures" / "video" / "audio_30s.wav"
VIDEO = ROOT / "m1" / "fixtures" / "video" / "synthetic_9x16_30s.mp4"
OUT = ROOT / "m1" / "results" / "audio"
OUT.mkdir(parents=True, exist_ok=True)


def parse_loudnorm_json(stderr: str) -> dict:
    matches = re.findall(r"\{\s*\"input_i\".*?\}", stderr, flags=re.S)
    if not matches:
        raise RuntimeError(f"Could not parse loudnorm measurement: {stderr[-800:]}")
    return json.loads(matches[-1])


def ebur128(path: Path) -> dict:
    r = run_measured(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
                      "-filter_complex", "ebur128=peak=true", "-f", "null", "-"])
    text = r["stderr"]
    tail = text[text.rfind("Summary:"):] if "Summary:" in text else text[-2000:]
    im = re.search(r"I:\s*(-?[\d.]+)\s*LUFS", tail)
    pm = re.search(r"Peak:\s*(-?[\d.]+)\s*dBFS", tail)
    lm = re.search(r"LRA:\s*([\d.]+)\s*LU", tail)
    return {"integrated_lufs": float(im.group(1)) if im else None,
            "true_peak_dbfs": float(pm.group(1)) if pm else None,
            "lra_lu": float(lm.group(1)) if lm else None}


def main() -> int:
    result: dict = {"stages": {}, "assertions": {}}

    # 1. Audio cleanup chain
    clean = OUT / "clean.wav"
    r = run_measured(["ffmpeg", "-v", "error", "-y", "-i", str(AUDIO),
                      "-af", "highpass=f=80,acompressor=threshold=-18dB:ratio=3:attack=8:release=120,afftdn",
                      "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(clean)])
    result["stages"]["cleanup"] = {k: r[k] for k in ("returncode", "elapsed_s", "peak_rss_mb", "disk_delta_mb")}
    assert r["returncode"] == 0, r["stderr"]

    # 2. Two-pass loudnorm to -14 LUFS / -1.0 dBTP
    measure = run_measured(["ffmpeg", "-hide_banner", "-nostats", "-i", str(clean),
                            "-af", "loudnorm=I=-14:TP=-1.0:LRA=11:print_format=json", "-f", "null", "-"])
    m = parse_loudnorm_json(measure["stderr"])
    result["stages"]["loudnorm_pass1_measure"] = {k: measure[k] for k in ("returncode", "elapsed_s", "peak_rss_mb")}
    result["stages"]["loudnorm_pass1_measure"]["json"] = m

    master = OUT / "master.wav"
    af = (f"loudnorm=I=-14:TP=-1.0:LRA=11:measured_I={m['input_i']}:"
          f"measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:"
          f"measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true:print_format=summary")
    r = run_measured(["ffmpeg", "-v", "error", "-y", "-i", str(clean), "-af", af,
                      "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(master)])
    result["stages"]["loudnorm_pass2"] = {k: r[k] for k in ("returncode", "elapsed_s", "peak_rss_mb", "disk_delta_mb")}
    assert r["returncode"] == 0, r["stderr"]
    result["master_ebur128"] = ebur128(master)

    # 3. Hot-input loudnorm robustness check (+6 dB)
    hot = OUT / "hot.wav"
    subprocess_ok = run_measured(["ffmpeg", "-v", "error", "-y", "-i", str(clean), "-af", "volume=6dB",
                                  "-c:a", "pcm_s16le", str(hot)])
    master_hot = OUT / "master_hot.wav"
    hm = parse_loudnorm_json(run_measured(["ffmpeg", "-hide_banner", "-nostats", "-i", str(hot),
                                           "-af", "loudnorm=I=-14:TP=-1.0:LRA=11:print_format=json",
                                           "-f", "null", "-"])["stderr"])
    af_hot = (f"loudnorm=I=-14:TP=-1.0:LRA=11:measured_I={hm['input_i']}:"
              f"measured_TP={hm['input_tp']}:measured_LRA={hm['input_lra']}:"
              f"measured_thresh={hm['input_thresh']}:offset={hm['target_offset']}:linear=true")
    rh = run_measured(["ffmpeg", "-v", "error", "-y", "-i", str(hot), "-af", af_hot,
                       "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(master_hot)])
    result["stages"]["hot_input_check"] = {"returncode": rh["returncode"], "elapsed_s": rh["elapsed_s"]}
    result["master_hot_ebur128"] = ebur128(master_hot)

    # 4. Encode benchmarks: draft 720x1280 veryfast CRF23, final 1080x1920 medium CRF18
    for label, vf, preset, crf in (
        ("draft_720x1280_veryfast_crf23", "scale=720:1280", "veryfast", "23"),
        ("final_1080x1920_medium_crf18", "scale=1080:1920", "medium", "18"),
    ):
        dst = OUT / f"{label}.mp4"
        r = run_measured(["ffmpeg", "-v", "error", "-y", "-i", str(VIDEO), "-i", str(master),
                          "-vf", vf, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "libx264",
                          "-preset", preset, "-crf", crf, "-pix_fmt", "yuv420p",
                          "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                          "-movflags", "+faststart", "-shortest", str(dst)])
        result["stages"]["encode_" + label] = {
            "returncode": r["returncode"], "elapsed_s": r["elapsed_s"],
            "peak_rss_mb": r["peak_rss_mb"], "disk_delta_mb": r["disk_delta_mb"],
            "output_mb": round(dst.stat().st_size / 1024**2, 2) if dst.exists() else None,
        }
        assert r["returncode"] == 0, r["stderr"]

    # 5. Assertions
    i = result["master_ebur128"]["integrated_lufs"]
    tp = result["master_ebur128"]["true_peak_dbfs"]
    result["assertions"]["loudness_within_1_lufs"] = i is not None and abs(i - (-14.0)) <= 1.0
    result["assertions"]["true_peak_le_minus_1"] = tp is not None and tp <= -1.0
    hi = result["master_hot_ebur128"]["integrated_lufs"]
    result["assertions"]["hot_input_normalised"] = hi is not None and abs(hi - (-14.0)) <= 1.0
    result["assertions"]["all_ffmpeg_commands_ok"] = all(
        v["returncode"] == 0 for v in result["stages"].values() if isinstance(v, dict) and "returncode" in v
    )

    (ROOT / "m1" / "results" / "audio_bench.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"master": result["master_ebur128"], "hot": result["master_hot_ebur128"],
                      "assertions": result["assertions"],
                      "encode_final_s": result["stages"]["encode_final_1080x1920_medium_crf18"]["elapsed_s"]}, indent=2))
    return 0 if all(result["assertions"].values()) else 2


if __name__ == "__main__":
    raise SystemExit(main())
