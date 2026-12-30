"""CLI surface tests: JSON output, manual caption editing, preview and QA exit codes."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def _cli(*args):
    return subprocess.run([sys.executable, "-m", "zkr", "--json", *map(str, args)],
                          cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")


def test_cli_project_and_pipeline(tmp_path):
    src = tmp_path / "clip.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=16000:duration=2",
        "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono:d=0.5",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=16000:duration=2",
        "-filter_complex", "[0:a][1:a][2:a]concat=n=3:v=0:a=1[a]",
        "-f", "lavfi", "-i", "testsrc2=size=360x640:rate=30:duration=4.5",
        "-map", "3:v:0", "-map", "[a]", "-c:v", "libx264", "-preset", "ultrafast",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-shortest", str(src),
    ], check=True)

    r = _cli("project", "create", "CLI Test", "--workspace", tmp_path, "--source", src, "--language", "ar")
    assert r.returncode == 0, r.stderr
    pdir = json.loads(r.stdout)["path"]

    for args in (("probe", pdir), ("plan-cut", pdir), ("extract-audio", pdir),
                 ("proxy", pdir), ("asr", pdir, "--engine", "faster-whisper", "--model", "base"),
                 ("captions", pdir)):
        r = _cli(*args)
        assert r.returncode == 0, f"{args}: {r.stderr}"

    r = _cli("caption", "list", pdir)
    cards = json.loads(r.stdout)["cards"]
    assert cards
    cid = cards[0]["id"]
    r = _cli("caption", "edit", pdir, cid, "نص معدّل من سطر الأوامر")
    assert r.returncode == 0
    assert json.loads(r.stdout)["edited"] is True
    r = _cli("caption", "undo", pdir)
    assert json.loads(r.stdout)["undone"] is True

    for args in (("audio", pdir), ("render", "preview", pdir, "--samples", "3"),
                 ("export", pdir, "srt"), ("export", pdir, "txt")):
        r = _cli(*args)
        assert r.returncode == 0, f"{args}: {r.stderr}"

    r = _cli("style", "--info")
    assert r.returncode == 0 and "zkr-bold-ar" in json.loads(r.stdout)["styles"]

    # QA on nonexistent final must fail with dependency/code, not crash
    r = _cli("qa", pdir)
    assert r.returncode in (2, 3)
