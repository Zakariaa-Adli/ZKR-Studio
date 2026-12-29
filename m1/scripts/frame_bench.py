#!/usr/bin/env python3
"""ZKR Studio M1: run Chrome frame-capture benchmark + FFmpeg/ASS lite comparison."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from proc_monitor import run_measured  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "m1" / "bench-render" / "frame_bench.js"
FRAMES_OUT = ROOT / "m1" / "results" / "frames"
VIDEO = ROOT / "m1" / "fixtures" / "video" / "synthetic_9x16_30s.mp4"
FONTS = ROOT / "m1" / "assets" / "fonts"
OUT = ROOT / "m1" / "results" / "audio"

ASS = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: ZKR,IBM Plex Sans Arabic,58,&H00FCFAF8,&H00FCFAF8,&H00221610,&H96221610,0,0,0,0,100,100,0,0,1,2,0,2,64,64,360,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:00:03.30,ZKR,,0,0,0,,مرحباً بكم في استوديو ZKR — تجربة الترجمة العربية
Dialogue: 0,0:00:03.30,0:00:06.60,ZKR,,0,0,0,,هذا نص تجريبي لقياس سرعة التقاط الإطارات على المعالج
Dialogue: 0,0:00:06.60,0:00:10.00,ZKR,,0,0,0,,Caption mix: ZKR Studio CPU-first · 1080×1920 · 30 fps
"""


def main() -> int:
    FRAMES_OUT.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    results_path = ROOT / "m1" / "results" / "frame_bench.json"
    if "--ass-only" in sys.argv and results_path.exists():
        data = json.loads(results_path.read_text(encoding="utf-8"))
    else:
        r = run_measured(["node", str(JS), "--frames", "300", "--out", str(FRAMES_OUT)], timeout=1800)
        if r["returncode"] != 0:
            print(r["stderr"][-2000:])
            return r["returncode"]
        data = json.loads(r["stdout"])
        data["process"] = {"elapsed_s": r["elapsed_s"], "peak_rss_mb": r["peak_rss_mb"],
                           "disk_delta_mb": r["disk_delta_mb"]}

    # FFmpeg / ASS lite renderer comparison (10 s @ 1080x1920, 300 frames)
    ass = OUT / "lite_caption.ass"
    ass.write_text(ASS, encoding="utf-8")
    lite_out = OUT / "lite_1080x1920_10s.mp4"
    rl = run_measured([
        "ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=1080x1920:rate=30:duration=10", "-t", "10",
        "-vf", "ass=filename=m1/results/audio/lite_caption.ass:fontsdir=m1/assets/fonts",
        "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
        "m1/results/audio/lite_1080x1920_10s.mp4"
    ], timeout=600, cwd=ROOT)
    data["ffmpeg_ass_lite"] = {
        "returncode": rl["returncode"], "elapsed_s": rl["elapsed_s"],
        "peak_rss_mb": rl["peak_rss_mb"],
        "output_mb": round(lite_out.stat().st_size / 1024**2, 2) if lite_out.exists() else None,
        "predicted_60s_render_min": round(rl["elapsed_s"] * 6 / 60, 2),
    }
    # Perceptual determinism: JPEG DCT can vary by <1 LSB; require zero pixels with >30 total RGB delta
    from PIL import Image, ImageChops
    checks = {}
    for idx, info in data["determinism"]["final_profile_repeat"].items():
        first = FRAMES_OUT / f"final_1080x1920_f{idx}.jpg"
        repeat = Path(info["repeat_file"])
        a, b = Image.open(first).convert("RGB"), Image.open(repeat).convert("RGB")
        diff = ImageChops.difference(a, b)
        hist = diff.convert("L").histogram()
        mean_abs = sum(i * c for i, c in enumerate(hist)) / (a.width * a.height)
        pa, pb = a.load(), b.load()
        significant = 0
        for y in range(a.height):
            for x in range(a.width):
                if sum(abs(pa[x, y][k] - pb[x, y][k]) for k in range(3)) > 30:
                    significant += 1
        checks[idx] = {"mean_abs_diff": round(mean_abs, 4), "significant_pixels": significant,
                       "exact_sha_match": info["first_sha256"] == info["repeat_sha256"]}
    data["determinism"]["perceptual_checks"] = checks
    data["determinism"]["all_match"] = all(c["significant_pixels"] == 0 and c["mean_abs_diff"] <= 1.0
                                           for c in checks.values())
    data["assertions"] = {
        "all_profiles_captured": len(data["profiles"]) == 3,
        "deterministic_final_profile": bool(data["determinism"]["all_match"]),
        "ass_lite_ok": rl["returncode"] == 0,
    }
    (ROOT / "m1" / "results" / "frame_bench.json").write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"profiles": {k: {"fps": v["fps"], "predicted_60s_render_min": v["predicted_60s_render_min"]}
                                   for k, v in data["profiles"].items()},
                      "peak_rss_mb": data["process"]["peak_rss_mb"],
                      "determinism": data["determinism"],
                      "ass_lite": data["ffmpeg_ass_lite"],
                      "assertions": data["assertions"]}, indent=2, ensure_ascii=False))
    return 0 if all(data["assertions"].values()) else 2


if __name__ == "__main__":
    raise SystemExit(main())
