"""Final MP4 quality verification: stream specs, loudness, safe zones and exports."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from .audio import measure_loudness
from .contracts import SCHEMA_VERSION, validate_qa
from .project import append_provenance, read_json, set_status, write_json
from .style import safe_zone_check_overlay


def _ffprobe(path: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", str(path)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {r.stderr[-600:]}")
    return json.loads(r.stdout)


def verify_final(pdir: Path, target_lufs: float = -14.0) -> dict:
    pdir = Path(pdir)
    final = pdir / "exports" / "final.mp4"
    if not final.is_file():
        raise FileNotFoundError(final)
    info = _ffprobe(final)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    au = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    loud = measure_loudness(final)
    # Check rendered truth: non-transparent overlay pixels from the exact compositor frames
    frames = sorted((pdir / "render" / "frames").glob("*.png"))
    manifest_path = pdir / "render" / "manifest.json"
    if frames and manifest_path.is_file():
        manifest = read_json(manifest_path)
        preset = read_json(pdir / "edit" / "captions.json")["safe_zone"]
        safe = safe_zone_check_overlay(frames[min(15, len(frames) - 1)], preset,
                                       int(manifest["overlay_y"]),
                                       int(manifest["width"]), int(manifest["height"]))
    else:
        safe = {"preset": "unknown", "counts": {}, "pass": False}
    expected_res = (1080, 1920)
    if manifest_path.is_file():
        m = read_json(manifest_path)
        expected_res = (int(m["width"]), int(m["height"]))
    assertions = {
        "video_h264": bool(v and v["codec_name"] == "h264"),
        "resolution_matches_render": bool(v and (v.get("width"), v.get("height")) == expected_res),
        "pix_fmt_yuv420p": bool(v and v.get("pix_fmt") == "yuv420p"),
        "audio_aac_48k": bool(au and au["codec_name"] == "aac" and au.get("sample_rate") == "48000"),
        "loudness_within_1_lufs": abs(loud["integrated_lufs"] - target_lufs) <= 1.0,
        "true_peak_ok": loud["true_peak_dbfs"] <= -0.95,
        "safe_zone_ok": bool(safe["pass"]),
        "srt_exists": (pdir / "exports" / "subtitles.srt").is_file(),
        "txt_exists": (pdir / "exports" / "transcript.txt").is_file(),
    }
    doc = {
        "schemaVersion": SCHEMA_VERSION, "ok": all(assertions.values()), "assertions": assertions,
        "duration_s": float(info["format"]["duration"]),
        "video": {"codec": v["codec_name"], "width": v["width"], "height": v["height"],
                  "pix_fmt": v.get("pix_fmt"), "r_frame_rate": v.get("r_frame_rate")} if v else None,
        "audio": {"codec": au["codec_name"], "sample_rate": au.get("sample_rate"),
                  "channels": au.get("channels")} if au else None,
        "loudness": loud, "safe_zone": safe,
    }
    validate_qa(doc)
    write_json(pdir / "exports" / "qa.json", doc)
    append_provenance(pdir, {"stage": "qa", "result": "ok" if doc["ok"] else "fail",
                             "inputs": {"final": "exports/final.mp4"}, "outputs": ["exports/qa.json"]})
    if doc["ok"]:
        set_status(pdir, "qa_passed")
    return doc
