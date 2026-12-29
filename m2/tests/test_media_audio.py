"""Integration tests for probe, silence cut, audio extraction, proxy and loudness master."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from zkr.audio import master_audio  # noqa: E402
from zkr.media import cut_video, extract_cut_audio, make_proxy, plan_cut, probe  # noqa: E402
from zkr.project import create_project  # noqa: E402


@pytest.fixture
def clip(tmp_path):
    src = tmp_path / "fixture.mp4"
    # 2 s tone + 1 s exact silence + 2 s tone + 1 s exact silence = 6 s
    subprocess.run([
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=16000:duration=2",
        "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono:d=1",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=16000:duration=2",
        "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono:d=1",
        "-filter_complex", "[0:a][1:a][2:a][3:a]concat=n=4:v=0:a=1[a]",
        "-f", "lavfi", "-i", "testsrc2=size=360x640:rate=30:duration=6",
        "-map", "4:v:0", "-map", "[a]", "-c:v", "libx264", "-preset", "ultrafast",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-shortest", str(src),
    ], check=True)
    return src


def test_probe_cut_extract_master(tmp_path, clip):
    pdir = create_project("Media Test", workspace=tmp_path, source=clip)
    pr = probe(pdir)
    assert abs(pr["duration_s"] - 6.0) < 0.15
    plan = plan_cut(pdir)
    assert len(plan["silences"]) >= 2
    assert 3.5 <= plan["kept_total_s"] <= 4.6
    wav = extract_cut_audio(pdir)
    assert wav.is_file() and wav.stat().st_size > 10000
    report = master_audio(pdir, wav)
    assert report["ok"] is True
    assert abs(report["integrated_lufs"] + 14.0) <= 1.0
    assert report["true_peak_dbfs"] <= -0.95
    cv = cut_video(pdir)
    assert cv.is_file()
    proxy = make_proxy(pdir, 180, 320)
    assert proxy.is_file()
    entries = [json.loads(line) for line in (pdir / "provenance.jsonl").read_text(encoding="utf-8").splitlines()]
    assert any(e["stage"] == "audio.master" for e in entries)
