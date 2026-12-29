"""Integration tests for preview, final compositing, safe-zone QA and style contracts."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from zkr.audio import master_audio  # noqa: E402
from zkr.captions import build_captions, export_srt, export_txt  # noqa: E402
from zkr.media import extract_cut_audio, plan_cut, probe  # noqa: E402
from zkr.project import create_project, write_json  # noqa: E402
from zkr.qa import verify_final  # noqa: E402
from zkr.render import render_final, render_preview  # noqa: E402
from zkr.style import SAFE_ZONES, STYLES, safe_zone_check, safe_zone_check_overlay  # noqa: E402


def _tiny_project(tmp_path):
    src = tmp_path / "tiny.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=16000:duration=2",
        "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono:d=0.5",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=16000:duration=2",
        "-filter_complex", "[0:a][1:a][2:a]concat=n=3:v=0:a=1[a]",
        "-f", "lavfi", "-i", "testsrc2=size=360x640:rate=30:duration=4.5",
        "-map", "3:v:0", "-map", "[a]", "-c:v", "libx264", "-preset", "ultrafast",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-shortest", str(src),
    ], check=True)
    pdir = create_project("Render QA", workspace=tmp_path, source=src, language="ar")
    probe(pdir)
    plan_cut(pdir)
    wav = extract_cut_audio(pdir)
    master_audio(pdir, wav)
    tr = {"schemaVersion": 1, "engine": "test", "model": "test", "language": "ar",
          "detected_language": "ar", "word_timestamps": True, "duration_s": 4.0,
          "segments": [{"start": 0.0, "end": 4.0, "text": "مرحباً بكم في استوديو ZKR"}],
          "words": [{"start": 0.0, "end": 0.8, "word": "مرحباً"},
                    {"start": 0.9, "end": 1.6, "word": "بكم"},
                    {"start": 1.7, "end": 2.3, "word": "في"},
                    {"start": 2.4, "end": 3.2, "word": "استوديو"},
                    {"start": 3.3, "end": 4.0, "word": "ZKR"}]}
    write_json(pdir / "analysis" / "transcript.json", tr)
    build_captions(pdir)
    export_srt(pdir)
    export_txt(pdir)
    return pdir


def test_preview_final_and_qa(tmp_path):
    pdir = _tiny_project(tmp_path)
    assert STYLES["zkr-bold-ar"]["licences"]
    assert "reels" in SAFE_ZONES
    prev = render_preview(pdir, 360, 640, samples=4)
    assert prev["sample_count"] == 4 and Path(prev["contact_sheet"]).is_file()
    man = render_final(pdir, 360, 640, fps=30, preset="ultrafast", crf=26)
    assert Path(pdir / man["output"]).is_file()
    qa_doc = verify_final(pdir)
    assert qa_doc["ok"] is True, qa_doc["assertions"]
    assert qa_doc["safe_zone"]["pass"] is True


def test_safe_zone_pixel_helpers(tmp_path):
    from PIL import Image
    im = Image.new("RGBA", (360, 415), (0, 0, 0, 0))
    # Draw one opaque pixel inside bottom danger zone of a 360x640 frame at overlay_y=225
    im.putpixel((10, 400), (255, 255, 255, 255))  # global y=625 >= 512 (bottom 20%)
    p = tmp_path / "overlay.png"
    im.save(p)
    res = safe_zone_check_overlay(p, "reels", 225, 360, 640)
    assert res["pass"] is False and res["counts"]["bottom"] >= 1
