#!/usr/bin/env python3
"""ZKR Studio M1: explicit, checksummed ASR model and binary acquisition.

All destinations are inside m1/models/ (gitignored). No system Python or global packages touched.
"""
from __future__ import annotations

import hashlib
import json
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "m1" / "models"
FW = MODELS / "faster-whisper"
CPP = MODELS / "whisper.cpp"
FILES = [
    # whisper.cpp CPU x64 Windows binary (MIT)
    {
        "dest": CPP / "whisper-bin-x64.zip", "extract_to": CPP,
        "url": "https://github.com/ggml-org/whisper.cpp/releases/download/b5907/whisper-bin-x64.zip",
        "licence": "MIT", "source": "ggml-org/whisper.cpp release b5907", "kind": "binary",
    },
    {
        "dest": CPP / "ggml-base-q5_1.bin",
        "url": "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base-q5_1.bin",
        "licence": "MIT (repo/model card); Whisper architecture weights by OpenAI (MIT)",
        "source": "ggerganov/whisper.cpp", "kind": "model",
    },
    {
        "dest": CPP / "ggml-small-q5_1.bin",
        "url": "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small-q5_1.bin",
        "licence": "MIT (repo/model card); Whisper architecture weights by OpenAI (MIT)",
        "source": "ggerganov/whisper.cpp", "kind": "model",
    },
]
for name in ("base", "small"):
    target = FW / f"faster-whisper-{name}"
    for fname in ("config.json", "model.bin", "tokenizer.json", "vocabulary.txt"):
        FILES.append({
            "dest": target / fname,
            "url": f"https://huggingface.co/Systran/faster-whisper-{name}/resolve/main/{fname}",
            "licence": "MIT (repo/model card); Whisper architecture weights by OpenAI (MIT)",
            "source": f"Systran/faster-whisper-{name}", "kind": "model",
        })


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    MODELS.mkdir(parents=True, exist_ok=True)
    manifest = []
    for item in FILES:
        dest: Path = item["dest"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists() or dest.stat().st_size == 0:
            print(f"downloading {dest.name} ...", flush=True)
            req = urllib.request.Request(item["url"], headers={"User-Agent": "zkr-studio-m1/0.1"})
            with urllib.request.urlopen(req, timeout=300) as resp, dest.open("wb") as out:
                while True:
                    chunk = resp.read(1 << 20)
                    if not chunk:
                        break
                    out.write(chunk)
        manifest.append({
            "file": str(dest.relative_to(ROOT)).replace("\\", "/"),
            "size_bytes": dest.stat().st_size,
            "sha256": sha256(dest),
            "url": item["url"], "licence": item["licence"],
            "source": item["source"], "kind": item["kind"],
        })
    zip_path = CPP / "whisper-bin-x64.zip"
    if not (CPP / "Release" / "whisper-cli.exe").exists():
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(CPP)
    (MODELS / "download_manifest.json").write_text(
        json.dumps({"policy": "Explicit consent-only acquisition; all inside m1/models/", "files": manifest},
                   indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"files": len(manifest), "total_mb": round(sum(f["size_bytes"] for f in manifest) / 1024**2, 1)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
