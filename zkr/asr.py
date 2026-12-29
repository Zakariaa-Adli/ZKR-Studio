"""Offline ASR adapters: faster-whisper (default, word-timed) and whisper.cpp (segment fallback)."""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

from .contracts import SCHEMA_VERSION, validate_transcript
from .project import append_provenance, read_json, set_status, write_json

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODELS = ROOT / "m1" / "models"

_OFFLINE = {"HTTP_PROXY": "http://127.0.0.1:9", "HTTPS_PROXY": "http://127.0.0.1:9",
            "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "PYTHONIOENCODING": "utf-8"}


def models_dir() -> Path:
    return Path(os.environ.get("ZKR_MODELS_DIR", DEFAULT_MODELS))


class Transcriber:
    name = "base"
    model = "unknown"
    word_timestamps = False

    def transcribe(self, wav: Path, language: str, initial_prompt: str | None = None) -> dict:
        raise NotImplementedError


class FasterWhisperAdapter(Transcriber):
    name = "faster-whisper-1.1.0(int8)"
    word_timestamps = True

    def __init__(self, model_size: str = "base"):
        self.model = f"faster-whisper-{model_size}"
        self.model_path = models_dir() / "faster-whisper" / self.model
        if not (self.model_path / "model.bin").is_file():
            raise FileNotFoundError(f"Model not installed: {self.model_path} (run m1/scripts/download_models.py)")
        os.environ.update(_OFFLINE)

    def transcribe(self, wav: Path, language: str, initial_prompt: str | None = None) -> dict:
        from faster_whisper import WhisperModel
        model = WhisperModel(str(self.model_path), device="cpu", compute_type="int8",
                             cpu_threads=6, local_files_only=True)
        lang = None if language == "auto" else ("ar" if language == "ary" else language)
        kwargs = {"language": lang, "beam_size": 5, "vad_filter": False, "word_timestamps": True}
        if initial_prompt:
            kwargs["initial_prompt"] = initial_prompt
        segs, info = model.transcribe(str(wav), **kwargs)
        segments, words = [], []
        for s in segs:
            segments.append({"start": round(float(s.start), 3), "end": round(float(s.end), 3),
                             "text": s.text.strip()})
            for w in (s.words or []):
                words.append({"start": round(float(w.start), 3), "end": round(float(w.end), 3),
                              "word": w.word.strip()})
        del model
        return {"segments": segments, "words": words, "detected_language": info.language}


class WhisperCppAdapter(Transcriber):
    name = "whisper.cpp(b5907-cpu-x64)"
    word_timestamps = False  # verified in m2/results/whisper_cpp_timestamp_probe.md

    def __init__(self, model: str = "ggml-base-q5_1.bin"):
        self.model = model
        self.bin = models_dir() / "whisper.cpp" / "Release" / "whisper-cli.exe"
        self.model_path = models_dir() / "whisper.cpp" / model
        if not self.bin.is_file() or not self.model_path.is_file():
            raise FileNotFoundError(f"whisper.cpp binary or model missing: {self.bin} / {self.model_path}")

    def transcribe(self, wav: Path, language: str, initial_prompt: str | None = None) -> dict:
        lang = "auto" if language == "auto" else ("ar" if language == "ary" else language)
        r = subprocess.run([str(self.bin), "-m", str(self.model_path), "-f", str(wav),
                            "-l", lang, "-t", "6", "--no-prints"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env={**os.environ, **_OFFLINE})
        if r.returncode != 0:
            raise RuntimeError(f"whisper.cpp failed: {r.stderr[-600:]}")
        pat = re.compile(r"\[(\d\d):(\d\d):(\d\d\.\d\d\d)\s*-->\s*(\d\d):(\d\d):(\d\d\.\d\d\d)\]\s*(.*)")
        segments = []
        for line in r.stdout.splitlines():
            m = pat.search(line)
            if not m:
                continue
            s = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
            e = int(m.group(4)) * 3600 + int(m.group(5)) * 60 + float(m.group(6))
            text = m.group(7).strip()
            if text:
                segments.append({"start": round(s, 3), "end": round(e, 3), "text": text})
        return {"segments": segments, "words": [], "detected_language": lang}


def get_transcriber(engine: str = "faster-whisper", model: str | None = None) -> Transcriber:
    if engine == "faster-whisper":
        return FasterWhisperAdapter(model or "base")
    if engine == "whisper-cpp":
        return WhisperCppAdapter(model or "ggml-base-q5_1.bin")
    raise ValueError(f"Unknown ASR engine: {engine}")


def transcribe_project(pdir: Path, engine: str = "faster-whisper", model: str | None = None,
                       language: str | None = None, initial_prompt: str | None = None) -> dict:
    pdir = Path(pdir)
    project = read_json(pdir / "project.json")
    wav = pdir / "analysis" / "cut_audio.wav"
    if not wav.is_file():
        raise FileNotFoundError(f"Run extract_cut_audio first: {wav}")
    adapter = get_transcriber(engine, model)
    lang = language or project["language"]
    prompt = initial_prompt if initial_prompt is not None else project.get("initial_prompt")
    result = adapter.transcribe(wav, lang, prompt)
    # Cut audio duration = sum of kept ranges (cut timeline)
    plan = read_json(pdir / "analysis" / "cut-plan.json")
    doc = {
        "schemaVersion": SCHEMA_VERSION, "engine": adapter.name, "model": adapter.model,
        "language": lang, "detected_language": result["detected_language"],
        "word_timestamps": adapter.word_timestamps, "duration_s": plan["kept_total_s"],
        "segments": result["segments"], "words": result["words"],
        "initial_prompt": prompt,
    }
    validate_transcript(doc)
    write_json(pdir / "analysis" / "transcript.json", doc)
    append_provenance(pdir, {"stage": "asr", "result": "ok",
                             "inputs": {"wav": wav.name, "engine": adapter.name, "model": adapter.model,
                                        "language": lang, "prompt": bool(prompt)},
                             "outputs": ["analysis/transcript.json"]})
    set_status(pdir, "analysed")
    return doc
