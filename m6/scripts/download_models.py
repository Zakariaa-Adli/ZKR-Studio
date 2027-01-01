#!/usr/bin/env python3
"""M6 explicit, checksummed model acquisition (all into m1/models/, gitignored)."""
from __future__ import annotations

import hashlib, json, tarfile, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HEADERS = {"User-Agent": "zkr-studio-m6/0.1"}

FILES = [
    ("m1/models/denoise/deep-filter.exe",
     "https://github.com/Rikorose/DeepFilterNet/releases/download/v0.5.6/deep-filter-0.5.6-x86_64-pc-windows-msvc.exe",
     "Apache-2.0 OR MIT", "Rikorose/DeepFilterNet v0.5.6"),
    ("m1/models/tts/kokoro/model.int8.onnx",
     "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/kokoro-int8-multi-lang-v1_1.tar.bz2",
     "Apache-2.0", "k2-fsa/sherpa-onnx kokoro-int8-multi-lang-v1_1 (extract model/voices/tokens/lexicon)"),
    ("m1/models/tts/kokoro/voices.bin", "", "Apache-2.0", "kokoro-int8-multi-lang-v1_1"),
    ("m1/models/tts/kokoro/tokens.txt", "", "Apache-2.0", "kokoro-int8-multi-lang-v1_1"),
    ("m1/models/tts/kokoro/lexicon-us-en.txt", "", "Apache-2.0", "kokoro-int8-multi-lang-v1_1"),
    ("m1/models/tts/kokoro/lexicon-fr.txt",
     "https://huggingface.co/smile-forge/kokoro-lexicons-fr-de/resolve/main/fr.tsv.gz",
     "CC0-1.0", "smile-forge/kokoro-lexicons-fr-de (convert TSV to word || phonemes)"),
    ("m1/models/tts/tiny_voca_ar/model.onnx",
     "https://huggingface.co/Messam174/tiny-voca-arabic-TTS-saudi/resolve/main/onnx/model.onnx",
     "Apache-2.0", "Messam174/tiny-voca-arabic-TTS-saudi"),
    ("m1/models/tts/tiny_voca_ar/model.json",
     "https://huggingface.co/Messam174/tiny-voca-arabic-TTS-saudi/resolve/main/onnx/model.json",
     "Apache-2.0", "Messam174/tiny-voca-arabic-TTS-saudi"),
    ("m1/models/tts/tiny_voca_ar/code/catt_tashkeel/onnx_models/ed_model/encoder.onnx",
     "https://huggingface.co/Messam174/tiny-voca-arabic-TTS-saudi/resolve/main/code/catt_tashkeel/onnx_models/ed_model/encoder.onnx",
     "Apache-2.0", "Messam174/tiny-voca-arabic-TTS-saudi (CATT)"),
    ("m1/models/tts/tiny_voca_ar/code/catt_tashkeel/onnx_models/ed_model/decoder.onnx",
     "https://huggingface.co/Messam174/tiny-voca-arabic-TTS-saudi/resolve/main/code/catt_tashkeel/onnx_models/ed_model/decoder.onnx",
     "Apache-2.0", "Messam174/tiny-voca-arabic-TTS-saudi (CATT)"),
]


def _fetch(url: str, dst: Path):
    dst.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=300) as r, dst.open("wb") as f:
        f.write(r.read())


def main() -> int:
    kokoro_tar = ROOT / "m6" / "results" / "spike_bundle" / "kokoro_int8_multi.tar.bz2"
    if not kokoro_tar.exists():
        _fetch(FILES[1][1], kokoro_tar)
    # Extract required Kokoro files
    kdir = ROOT / "m1" / "models" / "tts" / "kokoro"
    kdir.mkdir(parents=True, exist_ok=True)
    with tarfile.open(kokoro_tar, "r:bz2") as tf:
        for member in tf.getmembers():
            name = Path(member.name).name
            if name in ("model.int8.onnx", "voices.bin", "tokens.txt", "lexicon-us-en.txt") and member.isfile():
                target = kdir / name
                if not target.exists():
                    target.write_bytes(tf.extractfile(member).read())

    # Convert CC0 French lexicon TSV to sherpa-onnx "word || phonemes" format
    fr_tsv = ROOT / "m6" / "results" / "spike_bundle" / "fr.tsv.gz"
    if not fr_tsv.exists():
        _fetch(FILES[5][1], fr_tsv)
    import gzip
    fr_lex = kdir / "lexicon-fr.txt"
    if not fr_lex.exists():
        with gzip.open(fr_tsv, "rt", encoding="utf-8") as src, fr_lex.open("w", encoding="utf-8") as out:
            for line in src:
                word, phon = line.rstrip("\n").split("\t", 1)
                out.write(f"{word} || {phon}\n")

    # Tiny-Voca Apache-2.0 frontend code (direct module loading, no PyTorch)
    base = "https://huggingface.co/Messam174/tiny-voca-arabic-TTS-saudi/resolve/main/"
    for rel in ("code/tiny_voca/arabic_frontend.py", "code/tiny_voca/numbers.py",
                "code/catt_tashkeel/utils.py", "code/catt_tashkeel/tokenizer.py",
                "code/catt_tashkeel/models.py"):
        dst = ROOT / "m1" / "models" / "tts" / "tiny_voca_ar" / rel
        if not dst.exists():
            _fetch(base + rel, dst)

    manifest = []
    for rel, url, lic, source in FILES:
        if not url:
            continue
        p = ROOT / rel
        if not p.exists() and rel.startswith("m1/models/tts/tiny_voca_ar/"):
            _fetch(url, p)
        if p.is_file():
            manifest.append({"file": rel, "size_bytes": p.stat().st_size,
                             "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                             "url": url, "licence": lic, "source": source})
    out = ROOT / "m6" / "results" / "model_manifest.json"
    out.write_text(json.dumps({"files": manifest}, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"files": len(manifest), "mb": round(sum(f["size_bytes"] for f in manifest)/1048576, 1)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
