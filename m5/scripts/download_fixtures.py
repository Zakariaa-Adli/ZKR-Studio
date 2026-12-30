#!/usr/bin/env python3
"""ZKR Studio M5: explicit acquisition of public-domain portrait fixtures and YuNet model."""
from __future__ import annotations

import hashlib
import json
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
    out = ROOT / "m5" / "fixtures" / "fixture_manifest.json"
    out.write_text(json.dumps({"files": manifest}, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"files": len(manifest), "bytes": sum(f["size_bytes"] for f in manifest)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
