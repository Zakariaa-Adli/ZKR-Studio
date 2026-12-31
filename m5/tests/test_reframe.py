"""Face-aware reframing tests on real public-domain portraits and fallbacks."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from zkr.m5 import reframe  # noqa: E402
from zkr.project import create_project  # noqa: E402

ADA = ROOT / "m5" / "fixtures" / "ada_lovelace.jpg"
CURIE = ROOT / "m5" / "fixtures" / "marie_curie.jpg"


@pytest.mark.skipif(not ADA.is_file(), reason="run m5/scripts/download_fixtures.py")
def test_real_face_detection_and_multi_face():
    img = cv2.imread(str(ADA))
    faces, ms = reframe.detect_faces(img)
    assert len(faces) >= 1 and faces[0]["score"] >= 0.6
    assert ms > 0 and faces[0]["w"] > 100
    # Two faces side-by-side composite
    h, w = img.shape[:2]
    small = cv2.resize(img, (w // 4, h // 4))
    composite = np.hstack([small, small])
    faces2, _ = reframe.detect_faces(composite)
    assert len(faces2) >= 2


def test_no_face_and_low_confidence_fallback():
    blank = np.zeros((480, 320, 3), np.uint8)
    blank[:] = (15, 10, 7)
    faces, _ = reframe.detect_faces(blank)
    assert faces == []
    if ADA.is_file():
        faces_high, _ = reframe.detect_faces(cv2.imread(str(ADA)), score_threshold=0.999)
        assert faces_high == []


def test_crop_bounds_smoothing_and_determinism(tmp_path):
    src = tmp_path / "clip.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30:duration=3",
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(src),
    ], check=True)
    pdir = create_project("Reframe", workspace=tmp_path, source=src)
    a = reframe.plan_reframe(pdir, enabled=True, sample_interval_s=0.5, smoothing=0.6, framing_bias=0.3)
    h1 = hashlib.sha256((pdir / "edit" / "reframe.json").read_bytes()).hexdigest()
    b = reframe.plan_reframe(pdir, enabled=True, sample_interval_s=0.5, smoothing=0.6, framing_bias=0.3)
    h2 = hashlib.sha256((pdir / "edit" / "reframe.json").read_bytes()).hexdigest()
    assert h1 == h2 and a == b
    assert a["method"] == "center-fallback" and any(w["code"] == "no_face" for w in a["warnings"])
    kfs = a["keyframes"]
    assert len(kfs) >= 5 and kfs[0]["w"] / kfs[0]["h"] == pytest.approx(9 / 16, abs=0.02)
    for k in kfs:
        assert 0 <= k["x"] <= 1280 - k["w"] and 0 <= k["y"] <= 720 - k["h"]
    # Smoothing: no jump larger than clamp
    max_step = max(20.0, 1280 * 0.15)
    for p, q in zip(kfs, kfs[1:]):
        assert abs(q["x"] - p["x"]) <= max_step + 0.1
    x, y = reframe.crop_expressions(a)
    assert isinstance(x, str) and isinstance(y, str)
    # Manual override at first keyframe
    t0 = str(kfs[0]["t"])
    c = reframe.plan_reframe(pdir, enabled=True, sample_interval_s=0.5,
                             manual_overrides={t0: {"x": 0.0, "y": 0.0}})
    assert c["keyframes"][0]["x"] == 0.0 and c["keyframes"][0]["manual"] is True
