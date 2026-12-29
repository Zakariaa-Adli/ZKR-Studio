#!/usr/bin/env python3
"""ZKR Studio M1: build licence-clean test fixtures.

Sources (all attributed in fixture_manifest.json):
  - google/fleurs (CC-BY-4.0): human speech ar_eg, fr_fr, en_us with exact transcripts
  - anasmoutaoikil/Moroccan-Darija-ASR-Wikipedia (CC-BY-SA-4.0): real human Moroccan Darija
  - FFmpeg synthetic video patterns (locally generated, no external assets)
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[2]
DL = ROOT / "m1" / "fixtures" / "downloads"
SPEECH = ROOT / "m1" / "fixtures" / "speech"
VIDEO = ROOT / "m1" / "fixtures" / "video"
RESULTS = ROOT / "m1" / "results"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ffprobe(path: Path) -> dict:
    p = subprocess.run(
        ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", str(path)],
        capture_output=True, text=True, check=True,
    )
    return json.loads(p.stdout)


def wav_bytes_info(data: bytes) -> tuple[int, float]:
    """FLEURS ships 16 kHz IEEE-float WAV (format tag 3), unsupported by stdlib wave.
    Parse RIFF header directly to get sample rate and duration."""
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError("not a RIFF WAVE")
    sr = int.from_bytes(data[24:28], "little")
    channels = int.from_bytes(data[22:24], "little")
    bits = int.from_bytes(data[34:36], "little")
    pos = 12
    data_size = 0
    while pos + 8 <= len(data):
        cid = data[pos:pos + 4]
        size = int.from_bytes(data[pos + 4:pos + 8], "little")
        if cid == b"data":
            data_size = size
            break
        pos += 8 + size + (size % 2)
    frame_bytes = max(1, channels * (bits // 8))
    return sr, data_size / frame_bytes / sr


def write_wav16k(path: Path, data: bytes) -> None:
    """Convert FLEURS float WAV to 16 kHz 16-bit PCM mono WAV via local FFmpeg."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".raw.wav")
    tmp.write_bytes(data)
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), "-ar", "16000",
                        "-ac", "1", "-c:a", "pcm_s16le", str(path)], check=True)
    finally:
        tmp.unlink(missing_ok=True)


def build_speech() -> list[dict]:
    entries: list[dict] = []
    for lang in ("ar_eg", "fr_fr", "en_us"):
        pq_path = DL / f"fleurs_{lang}.parquet"
        if not pq_path.exists():
            raise FileNotFoundError(f"Missing {pq_path}")
        table = pq.read_table(pq_path)
        rows = table.to_pylist()
        picked = 0
        for row in rows:
            audio = row.get("audio") or {}
            raw = audio.get("bytes") if isinstance(audio, dict) else None
            if not raw:
                continue
            try:
                sr, dur = wav_bytes_info(raw)
            except Exception:  # noqa: BLE001
                continue
            if not (4.0 <= dur <= 11.0):
                continue
            text = (row.get("transcription") or "").strip()
            if not text:
                continue
            name = f"fleurs_{lang}_{picked:02d}.wav"
            dst = SPEECH / name
            write_wav16k(dst, raw)
            entries.append({
                "id": name,
                "language": lang.split("_")[0],
                "language_code": lang,
                "source": "google/fleurs (test split)",
                "source_url": f"https://huggingface.co/datasets/google/fleurs",
                "source_row_id": row.get("id"),
                "licence": "CC-BY-4.0 (dataset card); underlying recordings from Wikimedia Commons",
                "attribution": "FLEURS: Contributors, Google, CC BY 4.0; see https://huggingface.co/datasets/google/fleurs",
                "transcript": text,
                "transcript_kind": "exact",
                "sample_rate": sr,
                "duration_s": round(dur, 3),
                "path": str(dst.relative_to(ROOT)).replace("\\", "/"),
                "sha256": sha256(dst),
            })
            picked += 1
            if picked >= 3:
                break
        if picked < 2:
            raise RuntimeError(f"Not enough usable FLEURS clips for {lang}: {picked}")
    return entries


def build_darija() -> dict:
    src = DL / "darija_ary_wiki_0010.ogg"
    if not src.exists():
        raise FileNotFoundError(src)
    dst = SPEECH / "darija_ary_wiki_0010_25s.wav"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(src), "-t", "25", "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(dst)],
        check=True,
    )
    info = ffprobe(dst)
    dur = float(info["format"]["duration"])
    return {
        "id": dst.name,
        "language": "ary",
        "language_code": "ary",
        "source": "anasmoutaoikil/Moroccan-Darija-ASR-Wikipedia (ary_wiki_0010.ogg, first 25 s)",
        "source_url": "https://huggingface.co/datasets/anasmoutaoikil/Moroccan-Darija-ASR-Wikipedia",
        "licence": "CC-BY-SA-4.0 (most recordings); per-file Commons licence apply",
        "attribution": "Moroccan Darija ASR Wikipedia contributors, CC BY-SA 4.0; https://anasmtk.dev/posts/darija-forced-alignment/",
        "transcript": None,
        "transcript_kind": "none_qualitative_only",
        "sample_rate": 16000,
        "duration_s": round(dur, 3),
        "path": str(dst.relative_to(ROOT)).replace("\\", "/"),
        "sha256": sha256(dst),
    }


def build_video(entry: dict) -> None:
    """Build 30 s 9:16 and 60 s 16:9 synthetic videos with known silence windows."""
    VIDEO.mkdir(parents=True, exist_ok=True)
    # Known timeline: 0-4s speech, 4-6s silence, 6-10s speech, 10-12s silence, ...
    speech = ROOT / entry["path"]
    audio_30 = VIDEO / "audio_30s.wav"
    audio_60 = VIDEO / "audio_60s.wav"
    for target, dur in ((audio_30, 30), (audio_60, 60)):
        # Compose speech + exact silence: 4s speech then 2s silence repeated.
        parts = []
        for i in range(dur // 6):
            parts.append(f"-i {speech}")
        silence = VIDEO / "silence_2s.wav"
        if not silence.exists():
            subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono",
                 "-t", "2", "-c:a", "pcm_s16le", str(silence)], check=True,
            )
        # Build filter_complex concat
        inputs = []
        concat = []
        for i in range(dur // 6):
            inputs += ["-i", str(silence)]
            concat.append(f"[{i}:a]atrim=0:4,asetpts=PTS-STARTPTS[a{i}]")
            concat.append(f"[{i + dur // 6}:a][a{i}]concat=n=2:v=0:a=1[c{i}]")
        chain = "".join(f"[c{i}]" for i in range(dur // 6)) + f"concat=n={dur // 6}:v=0:a=1[out]"
        cmd = "ffmpeg -v error -y " + " ".join(inputs) + " -filter_complex \"" + ";".join(concat + [chain]) + \
              "\" -map \"[out]\" -ar 48000 -ac 2 -c:a pcm_s16le \"" + str(target) + "\""
        subprocess.run(cmd, shell=True, check=True)

    specs = [
        ("synthetic_9x16_30s.mp4", "1080x1920", audio_30, 30),
        ("synthetic_16x9_60s.mp4", "1280x720", audio_60, 60),
    ]
    for name, size, audio, dur in specs:
        dst = VIDEO / name
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=size={size}:rate=30:duration={dur}",
             "-i", str(audio), "-map", "0:v:0", "-map", "1:a:0", "-c:v", "libx264", "-preset", "ultrafast",
             "-crf", "28", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-shortest", str(dst)],
            check=True,
        )


def main() -> int:
    RESULTS.mkdir(parents=True, exist_ok=True)
    entries = build_speech()
    entries.append(build_darija())
    build_video(entries[0])
    videos = []
    for p in sorted(VIDEO.glob("*.mp4")):
        info = ffprobe(p)
        videos.append({
            "path": str(p.relative_to(ROOT)).replace("\\", "/"),
            "sha256": sha256(p),
            "size_bytes": p.stat().st_size,
            "duration_s": float(info["format"]["duration"]),
            "streams": [{"codec_type": s["codec_type"], "codec_name": s["codec_name"],
                         "width": s.get("width"), "height": s.get("height"),
                         "sample_rate": s.get("sample_rate"), "channels": s.get("channels")}
                        for s in info["streams"]],
            "provenance": "Locally generated with FFmpeg testsrc2 + CC-BY-4.0 FLEURS speech + exact 2 s silences",
        })
    manifest = {
        "generated_by": "m1/scripts/build_fixtures.py",
        "sources": [
            {"name": "google/fleurs", "licence": "CC-BY-4.0", "url": "https://huggingface.co/datasets/google/fleurs"},
            {"name": "anasmoutaoikil/Moroccan-Darija-ASR-Wikipedia", "licence": "CC-BY-SA-4.0",
             "url": "https://huggingface.co/datasets/anasmoutaoikil/Moroccan-Darija-ASR-Wikipedia"},
            {"name": "FFmpeg testsrc2 + anullsrc", "licence": "GPL-built external tool, generated output has no third-party content", "url": "https://ffmpeg.org"},
        ],
        "speech": entries,
        "videos": videos,
        "known_silence_windows_s": [[4 + 6 * i, 6 + 6 * i] for i in range(10)],
    }
    (ROOT / "m1" / "fixtures" / "fixture_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"speech": len(entries), "videos": len(videos),
                      "languages": sorted({e["language"] for e in entries})}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
