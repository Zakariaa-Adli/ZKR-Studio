#!/usr/bin/env python3
"""M6 small feasibility spike acquisition: DeepFilterNet binary (25.7 MB) + Arabic Piper ONNX (60.6 MB)."""
from __future__ import annotations

import hashlib, json, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HEADERS = {"User-Agent": "zkr-studio-m6/0.1"}
FILES = [
    {"dest": "m1/models/denoise/deep-filter.exe",
     "url": "https://github.com/Rikorose/DeepFilterNet/releases/download/v0.5.6/deep-filter-0.5.6-x86_64-pc-windows-msvc.exe",
     "licence": "Apache-2.0 OR MIT (DeepFilterNet)", "source": "Rikorose/DeepFilterNet v0.5.6"},
    {"dest": "m1/models/tts/ar_emirati_female.onnx",
     "url": "https://huggingface.co/vadimbelsky/arabic-emirati-female-piper/resolve/main/arabic-emirati-female-model.onnx",
     "licence": "MIT (model card)", "source": "vadimbelsky/arabic-emirati-female-piper"},
    {"dest": "m1/models/tts/ar_emirati_female.onnx.json",
     "url": "https://huggingface.co/vadimbelsky/arabic-emirati-female-piper/resolve/main/arabic-emirati-female-model.onnx.json",
     "licence": "MIT (model card)", "source": "vadimbelsky/arabic-emirati-female-piper"},
]


def main() -> int:
    manifest = []
    for item in FILES:
        dst = ROOT / item["dest"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.exists():
            req = urllib.request.Request(item["url"], headers=HEADERS)
            with urllib.request.urlopen(req, timeout=180) as r, dst.open("wb") as f:
                f.write(r.read())
        manifest.append({**item, "size_bytes": dst.stat().st_size,
                         "sha256": hashlib.sha256(dst.read_bytes()).hexdigest()})
    out = ROOT / "m6" / "results" / "spike_manifest.json"
    out.write_text(json.dumps({"files": manifest}, indent=2) + "\n", encoding="utf-8")
    print(json.dumps([{"dest": f["dest"], "mb": round(f["size_bytes"]/1048576, 1)} for f in manifest], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
