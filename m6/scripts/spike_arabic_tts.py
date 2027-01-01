"""Feasibility spike: Tiny-Voca Arabic ONNX TTS (Apache-2.0, CPU, no PyTorch)."""
import importlib.util, json, sys, time, wave
from pathlib import Path
import numpy as np, onnxruntime as ort

ROOT = Path(__file__).resolve().parents[2]
CODE = ROOT / "m1" / "models" / "tts" / "tiny_voca_ar" / "code"


def load_direct(name: str, path: Path, package: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    mod.__package__ = package
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def main():
    # Pre-register lightweight namespace packages so relative imports work without torch-heavy __init__
    import types
    catt = types.ModuleType("catt_tashkeel"); catt.__path__ = [str(CODE / "catt_tashkeel")]
    sys.modules["catt_tashkeel"] = catt
    load_direct("catt_tashkeel.utils", CODE / "catt_tashkeel" / "utils.py", "catt_tashkeel")
    load_direct("catt_tashkeel.tokenizer", CODE / "catt_tashkeel" / "tokenizer.py", "catt_tashkeel")
    load_direct("catt_tashkeel.models", CODE / "catt_tashkeel" / "models.py", "catt_tashkeel")
    catt.CATTEncoderDecoder = sys.modules["catt_tashkeel.models"].CATTEncoderDecoder

    tv = types.ModuleType("tiny_voca"); tv.__path__ = [str(CODE / "tiny_voca")]
    sys.modules["tiny_voca"] = tv
    af = load_direct("tiny_voca.arabic_frontend", CODE / "tiny_voca" / "arabic_frontend.py", "tiny_voca")

    text = "مرحباً بكم في استوديو ZKR"
    t0 = time.perf_counter()
    res = af.phonemize(text)
    phon_s = round(time.perf_counter() - t0, 2)
    print("phonemize_s", phon_s, "phrases", res.phrases, "symbols", "".join(res.symbols())[:120])
    cfg = json.loads((CODE.parent / "model.json").read_text(encoding="utf-8"))
    sym2id = {s: i for i, s in enumerate(cfg["symbols"])}
    tokens = [sym2id.get(s, 4) for s in res.symbols()]
    sess = ort.InferenceSession(str(CODE.parent / "model.onnx"), providers=["CPUExecutionProvider"])
    n = len(tokens)
    t1 = time.perf_counter()
    out = sess.run(None, {"tokens": np.array([tokens], dtype=np.int64),
                          "stress": np.zeros((1, n), dtype=np.int64),
                          "voice": np.array([0], dtype=np.int64),
                          "speed": np.array([1.0], dtype=np.float32),
                          "pitch_shift": np.array([0.0], dtype=np.float32),
                          "pitch_range": np.array([0.0], dtype=np.float32)})
    gen = round(time.perf_counter() - t1, 2)
    audio = np.asarray(out[0], dtype=np.float32).reshape(-1)
    sr = int(cfg["sample_rate"]); dur = len(audio) / sr
    print("gen_s", gen, "sr", sr, "dur", round(dur, 2), "rtf", round(gen / max(0.01, dur), 2),
          "rms", round(float(np.sqrt(np.mean(audio ** 2))), 4))
    dst = ROOT / "m6" / "results" / "spike_tts_ar_tinyvoca.wav"
    with wave.open(str(dst), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((np.clip(audio, -0.98, 0.98) * 32767).astype(np.int16).tobytes())


if __name__ == "__main__":
    main()
