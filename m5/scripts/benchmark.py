#!/usr/bin/env python3
"""M5 end-to-end creative benchmark on the target machine (ADR-009, M5_BENCHMARK_PLAN)."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "m1" / "scripts"))

import os
import psutil
from proc_monitor import Monitor  # noqa: E402
from zkr import render, services  # noqa: E402
from zkr.m5 import styles  # noqa: E402
from zkr.project import create_project  # noqa: E402

OUT = ROOT / "m5" / "results"
OUT.mkdir(parents=True, exist_ok=True)


def stage(name: str, fn, report: dict):
    import shutil, time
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
    w = Path(tempfile.mkdtemp(prefix="zkr-m5-bench-"))
    src = ROOT / "m5" / "fixtures" / "portrait_clip.mp4"
    pdir = create_project("M5 Benchmark", workspace=w, source=src, language="ar")

    def call(cap, args):
        return services.invoke(cap, {"project_id": pdir.name, **args}, workspace=w)["result"]

    report: dict = {"machine": "HP EliteBook 845 G8 / Ryzen 5 PRO 5650U / 15.3 GB RAM", "stages": {}}
    stage("probe", lambda: call("probe", {}), report)
    stage("plan_cut", lambda: call("plan_cut", {}), report)
    stage("extract_audio", lambda: call("extract_audio", {}), report)
    stage("audio_master", lambda: call("audio_master", {}), report)
    call("caption_add", {"s": 0.0, "e": 2.5, "text": "مرحباً بكم في استوديو ZKR"})
    stage("reframe_plan_1", lambda: call("reframe_plan", {"enabled": True, "sample_interval_s": 0.5}), report)
    h1 = hashlib.sha256((pdir / "edit" / "reframe.json").read_bytes()).hexdigest()
    stage("reframe_plan_2", lambda: call("reframe_plan", {"enabled": True, "sample_interval_s": 0.5}), report)
    h2 = hashlib.sha256((pdir / "edit" / "reframe.json").read_bytes()).hexdigest()
    rf = call("reframe_get", {})["reframe"]
    call("style_apply", {"style": "bold-social", "safe_zone": "reels"})
    call("motion_set", {"preset": "editorial-rise", "reduced_motion": False})
    stage("render_final_1080x1920", lambda: call("render_final", {"width": 1080, "height": 1920,
                                                                  "fps": 30, "preset": "veryfast", "crf": 23}), report)
    stage("export_subtitles", lambda: call("export_subtitles", {}), report)
    stage("qa_run", lambda: call("qa_run", {}), report)
    qa_doc = call("qa_get", {})["qa"]

    # Before/after reframe comparison: center 9:16 crop of source vs final rendered frame
    center = pdir / "cache" / "before_center.jpg"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "0.5", "-i", str(src),
                    "-vf", "crop=405:720:438:0,scale=360:640", "-frames:v", "1", str(center)], check=True)
    after = pdir / "exports" / "qa_after_frame.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "0.5", "-i", str(pdir / "exports" / "final.mp4"),
                    "-frames:v", "1", str(after)], check=True)
    before_im = Image.open(center).convert("RGB").resize((360, 640))
    after_im = Image.open(after).convert("RGB").resize((360, 640))
    combo = Image.new("RGB", (740, 680), (7, 10, 15))
    combo.paste(before_im, (0, 40)); combo.paste(after_im, (380, 40))
    d = ImageDraw.Draw(combo)
    d.text((12, 12), "BEFORE: center crop", fill=(148, 163, 184))
    d.text((392, 12), "AFTER: YuNet face-aware + ZKR caption", fill=(56, 189, 248))
    combo.save(OUT / "reframe_before_after.jpg", quality=88)

    # Style showcase: render same caption in all five original styles via compositor
    strips = []
    for sid in styles.STYLE_PRESETS:
        cfg = styles.resolve_style(sid)
        scene = pdir / "render" / f"showcase_{sid}.html"
        scene.write_text(
            __import__("zkr.style", fromlist=["scene_html"]).scene_html(
                [{"s": 0.0, "e": 2.0, "text": "مرحباً بكم في استوديو ZKR", "rtl": True}],
                sid, "reels", style_config=cfg,
                motion_config={"reduced_motion": True, "entrance_ms": 0, "exit_ms": 0}),
            encoding="utf-8")
        outdir = pdir / "render" / ("showcase_" + sid)
        outdir.mkdir(exist_ok=True)
        subprocess.run(["node", str(render.COMPOSITOR), "--scene", str(scene),
                        "--fonts", str(styles.FONTS_DIR), "--out", str(outdir),
                        "--width", "360", "--height", "640", "--fps", "1", "--duration", "1",
                        "--times", "0.5"], check=True, capture_output=True)
        strips.append(Image.open(sorted(outdir.glob("*.jpg"))[0]).convert("RGB"))
    sheet = Image.new("RGB", (360 * len(strips), 640), (7, 10, 15))
    for i, im in enumerate(strips):
        sheet.paste(im, (360 * i, 0))
    sheet.save(OUT / "style_showcase.jpg", quality=88)

    report["reframe"] = {"method": rf["method"], "detected": rf["detected_samples"],
                         "samples": rf["sample_count"], "confidence_mean": rf["confidence_mean"],
                         "warnings": len(rf["warnings"]), "deterministic_hash": h1 == h2}
    report["qa"] = {"ok": qa_doc["ok"], "assertions": qa_doc["assertions"],
                    "loudness": qa_doc["loudness"], "duration_s": qa_doc["duration_s"]}
    report["outputs"] = {"before_after": "m5/results/reframe_before_after.jpg",
                         "style_showcase": "m5/results/style_showcase.jpg"}
    report["total_elapsed_s"] = round(sum(v["elapsed_s"] for v in report["stages"].values()), 2)
    report["peak_stage_rss_mb"] = max(v["peak_rss_mb"] for v in report["stages"].values())
    (OUT / "benchmark.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"reframe": report["reframe"], "qa_ok": report["qa"]["ok"],
                      "total_elapsed_s": report["total_elapsed_s"],
                      "peak_stage_rss_mb": report["peak_stage_rss_mb"]}, indent=2))
    return 0 if report["qa"]["ok"] and report["reframe"]["deterministic_hash"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
