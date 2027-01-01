"""Provider-independent offline multilingual TTS (ADR-010).

Arabic MSA: Tiny-Voca ONNX (Apache-2.0, ONNX Runtime, no PyTorch).
English/French: sherpa-onnx + Kokoro int8 multi-lang (Apache-2.0) + CC0 French lexicon.
Darija: no native voice; MSA best-effort only, clearly labelled.
"""
from __future__ import annotations

import importlib.util
import json
import sys
import time
import types
import uuid
import wave
from pathlib import Path

import numpy as np

from ..project import append_provenance, read_json, write_json

ROOT = Path(__file__).resolve().parents[2]
KOKORO_DIR = ROOT / "m1" / "models" / "tts" / "kokoro"
TINY_DIR = ROOT / "m1" / "models" / "tts" / "tiny_voca_ar"
TINY_CODE = TINY_DIR / "code"


class TTSProvider:
    name = "base"
    languages: tuple[str, ...] = ()
    voice_required = False

    def available(self) -> bool:
        return False

    def voices(self) -> list[str]:
        return []

    def synthesize(self, text: str, language: str, voice: str | None, speed: float,
                   dictionary: dict) -> tuple[np.ndarray, int, dict]:
        raise NotImplementedError


def load_dictionary(pdir: Path) -> dict:
    f = Path(pdir) / "design" / "pronunciation.json"
    if not f.is_file():
        return {}
    d = read_json(f)
    if not isinstance(d, dict):
        raise ValueError("pronunciation.json must be an object")
    return {str(k): str(v) for k, v in d.items()}


def apply_dictionary(text: str, dictionary: dict) -> tuple[str, list[str]]:
    applied = []
    for word, replacement in dictionary.items():
        if word and word in text:
            text = text.replace(word, replacement)
            applied.append(word)
    return text, applied


def _wav(path: Path, samples: np.ndarray, sr: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((np.clip(samples, -0.98, 0.98) * 32767).astype(np.int16).tobytes())


class TinyVocaArabicProvider(TTSProvider):
    name = "tiny-voca-arabic"
    languages = ("ar", "ary")  # ary is best-effort MSA, never claimed as native Darija

    def available(self) -> bool:
        return (TINY_DIR / "model.onnx").is_file() and (TINY_DIR / "model.json").is_file() \
            and (TINY_CODE / "tiny_voca" / "arabic_frontend.py").is_file() \
            and (TINY_CODE / "catt_tashkeel" / "onnx_models" / "ed_model" / "encoder.onnx").is_file()

    def voices(self) -> list[str]:
        return ["a000"]

    def _frontend(self):
        """Directly load Apache-2.0 frontend modules, bypassing the PyTorch-only __init__."""
        key = "_zkr_tiny_voca_frontend"
        if key in sys.modules:
            return sys.modules[key]
        def load_direct(name: str, path: Path, package: str):
            spec = importlib.util.spec_from_file_location(name, path)
            mod = importlib.util.module_from_spec(spec)
            mod.__package__ = package
            sys.modules[name] = mod
            spec.loader.exec_module(mod)
            return mod
        if "catt_tashkeel" not in sys.modules:
            catt = types.ModuleType("catt_tashkeel"); catt.__path__ = [str(TINY_CODE / "catt_tashkeel")]
            sys.modules["catt_tashkeel"] = catt
            load_direct("catt_tashkeel.utils", TINY_CODE / "catt_tashkeel" / "utils.py", "catt_tashkeel")
            load_direct("catt_tashkeel.tokenizer", TINY_CODE / "catt_tashkeel" / "tokenizer.py", "catt_tashkeel")
            m = load_direct("catt_tashkeel.models", TINY_CODE / "catt_tashkeel" / "models.py", "catt_tashkeel")
            catt.CATTEncoderDecoder = m.CATTEncoderDecoder
        if "tiny_voca" not in sys.modules:
            tv = types.ModuleType("tiny_voca"); tv.__path__ = [str(TINY_CODE / "tiny_voca")]
            sys.modules["tiny_voca"] = tv
        af = load_direct("zkr_tiny_voca_arabic_frontend", TINY_CODE / "tiny_voca" / "arabic_frontend.py", "tiny_voca")
        sys.modules[key] = af
        return af

    def synthesize(self, text: str, language: str, voice: str | None, speed: float,
                   dictionary: dict) -> tuple[np.ndarray, int, dict]:
        import onnxruntime as ort
        cfg = read_json(TINY_DIR / "model.json")
        af = self._frontend()
        res = af.phonemize(text)
        sym2id = {s: i for i, s in enumerate(cfg["symbols"])}
        tokens = [sym2id.get(s, 4) for s in res.symbols()]
        if not tokens:
            raise ValueError("Arabic front end produced no phonemes")
        sess = ort.InferenceSession(str(TINY_DIR / "model.onnx"), providers=["CPUExecutionProvider"])
        n = len(tokens)
        out = sess.run(None, {
            "tokens": np.array([tokens], dtype=np.int64),
            "stress": np.zeros((1, n), dtype=np.int64),
            "voice": np.array([0], dtype=np.int64),
            "speed": np.array([float(speed)], dtype=np.float32),
            "pitch_shift": np.array([0.0], dtype=np.float32),
            "pitch_range": np.array([0.0], dtype=np.float32),
        })
        return np.asarray(out[0], dtype=np.float32).reshape(-1), int(cfg["sample_rate"]), \
            {"phonemes": "".join(res.symbols()), "phrases": res.phrases}


class SherpaKokoroProvider(TTSProvider):
    name = "kokoro-multilingual"
    languages = ("en", "fr")

    def available(self) -> bool:
        return all((KOKORO_DIR / f).is_file() for f in
                   ("model.int8.onnx", "voices.bin", "tokens.txt", "lexicon-us-en.txt", "lexicon-fr.txt"))

    def voices(self) -> list[str]:
        return ["af_heart", "af_bella", "am_michael", "bf_emma", "ff_siwis"]

    def synthesize(self, text: str, language: str, voice: str | None, speed: float,
                   dictionary: dict) -> tuple[np.ndarray, int, dict]:
        import sherpa_onnx as so
        lex = KOKORO_DIR / ("lexicon-fr.txt" if language == "fr" else "lexicon-us-en.txt")
        sid = self.voices().index(voice) if voice in self.voices() else 0
        tts = so.OfflineTts(so.OfflineTtsConfig(
            model=so.OfflineTtsModelConfig(
                kokoro=so.OfflineTtsKokoroModelConfig(
                    model=str(KOKORO_DIR / "model.int8.onnx"),
                    voices=str(KOKORO_DIR / "voices.bin"),
                    tokens=str(KOKORO_DIR / "tokens.txt"),
                    lexicon=str(lex), lang=language),
                provider="cpu", num_threads=4),
            max_num_sentences=1))
        audio = tts.generate(text, sid=sid, speed=float(speed))
        return np.asarray(audio.samples, dtype=np.float32), int(audio.sample_rate), {"voice_index": sid}


class FishAudioOptionalProvider(TTSProvider):
    name = "fish-audio-optional"
    languages = ()

    def available(self) -> bool:
        return False  # external optional provider, never bundled or required

    def voices(self) -> list[str]:
        return []


PROVIDERS = [TinyVocaArabicProvider(), SherpaKokoroProvider(), FishAudioOptionalProvider()]


def get_provider(language: str, provider_name: str | None = None) -> TTSProvider:
    for p in PROVIDERS:
        if provider_name and p.name != provider_name:
            continue
        if not provider_name and language not in p.languages:
            continue
        if p.available():
            return p
    raise RuntimeError(f"No available local TTS provider for language '{language}'"
                       + (f" (requested {provider_name})" if provider_name else "")
                       + "; run m6/scripts/download_models.py")


def tts_status() -> dict:
    return [{"name": p.name, "languages": list(p.languages), "available": p.available(),
             "voices": p.voices()} for p in PROVIDERS]


def synthesize(pdir: Path, text: str, language: str = "ar", voice: str | None = None,
               speed: float = 1.0, provider_name: str | None = None,
               segment_id: str | None = None, progress=None) -> dict:
    if not text.strip() or len(text) > 2000:
        raise ValueError("TTS text must be 1..2000 characters")
    if not (0.5 <= float(speed) <= 2.0):
        raise ValueError("speed must be between 0.5 and 2.0")
    pdir = Path(pdir)
    dictionary = load_dictionary(pdir)
    text2, applied = apply_dictionary(text, dictionary)
    provider = get_provider(language, provider_name)
    if progress:
        progress("synthesizing", 20)
    samples, sr, meta = provider.synthesize(text2, language, voice, float(speed), dictionary)
    if len(samples) == 0:
        raise RuntimeError("TTS produced empty audio")
    sid = segment_id or uuid.uuid4().hex[:8]
    dst = pdir / "audio" / "tts" / f"{sid}.wav"
    _wav(dst, samples, sr)
    doc = {"id": sid, "text": text, "effective_text": text2, "language": language,
           "provider": provider.name, "voice": voice or (provider.voices()[0] if provider.voices() else None),
           "speed": float(speed), "sample_rate": sr, "duration_s": round(len(samples) / sr, 3),
           "rms": round(float(np.sqrt(np.mean(samples ** 2))), 5),
           "dictionary_applied": applied, "ai_generated": True, "created_at": time.time(),
           "darija_note": "MSA voice used as best-effort; not native Darija" if language == "ary" else None,
           "path": f"audio/tts/{sid}.wav", **meta}
    write_json(pdir / "audio" / "tts" / f"{sid}.json", doc)
    append_provenance(pdir, {"stage": "tts.generate", "result": "ok",
                             "inputs": {"language": language, "provider": provider.name, "speed": speed},
                             "outputs": [doc["path"]], "ai_generated": True})
    if progress:
        progress("done", 100)
    return doc


def insert_segment(pdir: Path, segment_id: str, start_s: float) -> dict:
    pdir = Path(pdir)
    f = pdir / "audio" / "tts" / f"{segment_id}.json"
    if not f.is_file():
        raise FileNotFoundError(f"TTS segment not found: {segment_id}")
    doc = read_json(f)
    if start_s < 0:
        raise ValueError("start_s must be >= 0")
    mf = pdir / "audio" / "tts_manifest.json"
    manifest = read_json(mf) if mf.is_file() else {"schemaVersion": 1, "segments": []}
    manifest["segments"] = [s for s in manifest["segments"] if s["id"] != segment_id]
    manifest["segments"].append({**doc, "start_s": round(float(start_s), 3)})
    manifest["segments"].sort(key=lambda s: s["start_s"])
    write_json(mf, manifest)
    append_provenance(pdir, {"stage": "tts.insert", "result": "ok",
                             "inputs": {"segment_id": segment_id, "start_s": start_s},
                             "outputs": ["audio/tts_manifest.json"], "ai_generated": True})
    return manifest
