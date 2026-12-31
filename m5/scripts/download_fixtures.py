#!/usr/bin/env python3
"""ZKR Studio M5: explicit acquisition of public-domain portrait fixtures and YuNet model."""
from __future__ import annotations

import hashlib
import json
import subprocess
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HEADERS = {"User-Agent": "zkr-studio-m5/0.1 (offline research)"}

FILES = [
    {"path": "m5/fixtures/ada_lovelace.jpg",
     "url": "https://upload.wikimedia.org/wikipedia/commons/a/a4/Ada_Lovelace_portrait.jpg",
     "licence": "Public domain", "source": "Wikimedia Commons: Ada_Lovelace_portrait.jpg"},
    {"path": "m5/fixtures/marie_curie.jpg",
     "url": "https://upload.wikimedia.org/wikipedia/commons/7/7e/Marie_Curie_c1920.jpg",
     "licence": "Public domain", "source": "Wikimedia Commons: Marie_Curie_c1920.jpg"},
    {"path": "m1/models/yunet/face_detection_yunet_2023mar.onnx",
     "url": "https://huggingface.co/opencv/opencv_zoo/resolve/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx",
     "licence": "MIT (Copyright 2020 Shiqi Yu)", "source": "opencv/opencv_zoo"},
]


def main() -> int:
    manifest = []
    for item in FILES:
        dst = ROOT / item["path"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.exists():
            req = urllib.request.Request(item["url"], headers=HEADERS)
            with urllib.request.urlopen(req, timeout=90) as r, dst.open("wb") as f:
                f.write(r.read())
        manifest.append({**item, "size_bytes": dst.stat().st_size,
                         "sha256": hashlib.sha256(dst.read_bytes()).hexdigest()})
    # Build a 3 s 1280x720 talking-head-style clip with real portrait + audio track
    clip = ROOT / "m5" / "fixtures" / "portrait_clip.mp4"
    if not clip.exists():
        subprocess.run([
            "ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", "30", "-t", "3",
            "-i", str(ROOT / "m5" / "fixtures" / "ada_lovelace.jpg"),
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=16000:duration=3",
            "-vf", "scale=1280:-2,crop=1280:720:0:400",
            "-map", "0:v:0", "-map", "1:a:0", "-c:v", "libx264", "-preset", "ultrafast",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-shortest", str(clip),
        ], check=True)
    out = ROOT / "m5" / "fixtures" / "fixture_manifest.json"
    out.write_text(json.dumps({"files": manifest}, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"files": len(manifest), "bytes": sum(f["size_bytes"] for f in manifest)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
