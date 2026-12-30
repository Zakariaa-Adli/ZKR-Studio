"""Optional, deterministic face-aware 9:16 reframing using OpenCV YuNet (232 KB, MIT)."""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import cv2

from ..project import read_json, write_json
from ..media import source_path

ROOT = Path(__file__).resolve().parents[2]
MODEL_PATH = ROOT / "m1" / "models" / "yunet" / "face_detection_yunet_2023mar.onnx"
try:  # suppress ONNX backend warnings where supported
    cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_ERROR)
except Exception:  # noqa: BLE001
    pass


def model_sha256() -> str:
    return hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest() if MODEL_PATH.is_file() else ""


def detect_faces(image_bgr, score_threshold: float = 0.6, max_dim: int = 640,
                 nms: float = 0.3, top_k: int = 5000) -> tuple[list[dict], float]:
    """Detect faces on one frame; returns boxes in original frame coordinates and elapsed ms."""
    if not MODEL_PATH.is_file():
        raise FileNotFoundError(f"YuNet model missing: {MODEL_PATH} (run m5/scripts/download_fixtures.py)")
    h0, w0 = image_bgr.shape[:2]
    scale = min(1.0, max_dim / max(h0, w0))
    img = cv2.resize(image_bgr, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1.0 else image_bgr
    h, w = img.shape[:2]
    det = cv2.FaceDetectorYN.create(str(MODEL_PATH), "", (w, h), score_threshold, nms, top_k)
    t0 = time.perf_counter()
    _, faces = det.detect(img)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    out = []
    if faces is not None:
        for f in faces:
            score = float(f[-1])
            if score < score_threshold:
                continue
            out.append({"x": round(float(f[0]) / scale, 1), "y": round(float(f[1]) / scale, 1),
                        "w": round(float(f[2]) / scale, 1), "h": round(float(f[3]) / scale, 1),
                        "score": round(score, 4)})
    return out, round(elapsed_ms, 2)


def _crop_dims(src_w: int, src_h: int, max_zoom: float) -> tuple[int, int]:
    """9:16 crop that fits inside the source; max_zoom > 1 allows slight tightening."""
    h = min(src_h, src_w * 16.0 / 9.0) / max(1.0, float(max_zoom))
    w = h * 9.0 / 16.0
    if w > src_w:
        w = float(src_w)
        h = w * 16.0 / 9.0
    return int(round(w)), int(round(h))


def _clamp_crop(cx: float, cy: float, crop_w: int, crop_h: int, src_w: int, src_h: int) -> dict:
    x = max(0.0, min(float(src_w - crop_w), cx - crop_w / 2.0))
    y = max(0.0, min(float(src_h - crop_h), cy - crop_h / 2.0))
    return {"x": round(x, 2), "y": round(y, 2), "w": crop_w, "h": crop_h}


def _center_crop(src_w: int, src_h: int, crop_w: int, crop_h: int) -> dict:
    return _clamp_crop(src_w / 2.0, src_h / 2.0, crop_w, crop_h, src_w, src_h)


def smooth_path(targets: list[dict], smoothing: float, max_step_px: float,
                src_w: int, src_h: int, crop_w: int, crop_h: int) -> list[dict]:
    """EMA smoothing + step clamp + bound clamp; deterministic."""
    alpha = max(0.05, min(1.0, 1.0 - float(smoothing)))
    out, prev = [], None
    for tgt in targets:
        if prev is None:
            cur = dict(tgt)
        else:
            x = alpha * tgt["x"] + (1 - alpha) * prev["x"]
            y = alpha * tgt["y"] + (1 - alpha) * prev["y"]
            x = max(prev["x"] - max_step_px, min(prev["x"] + max_step_px, x))
            y = max(prev["y"] - max_step_px, min(prev["y"] + max_step_px, y))
            cur = _clamp_crop(x + crop_w / 2.0, y + crop_h / 2.0, crop_w, crop_h, src_w, src_h)
        out.append(cur)
        prev = cur
    return out


def plan_reframe(pdir: Path, enabled: bool = True, sample_interval_s: float = 0.5,
                 subject_index: int | None = None, framing_bias: float = 0.30,
                 smoothing: float = 0.5, confidence_threshold: float = 0.60,
                 max_zoom: float = 1.10, max_dim: int = 640,
                 manual_overrides: dict | None = None) -> dict:
    pdir = Path(pdir)
    src = source_path(pdir)
    cap = cv2.VideoCapture(str(src))
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open source video: {src}")
    try:
        src_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        src_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = float(cap.get(cv2.CAP_PROP_FPS)) or 30.0
        frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        duration = frames / fps if frames else 0.0
        probe = read_json(pdir / "analysis" / "probe.json") if (pdir / "analysis" / "probe.json").is_file() else None
        if probe:
            duration = float(probe["duration_s"])
        crop_w, crop_h = _crop_dims(src_w, src_h, max_zoom)
        times = [round(i * max(0.1, sample_interval_s), 3)
                 for i in range(int(duration / max(0.1, sample_interval_s)) + 1)]
        if duration and (not times or times[-1] < duration - 0.05):
            times.append(round(max(0.0, duration - 0.05), 3))
        times = [t for t in times if t <= duration][:240]

        targets, warnings, scores, faced = [], [], [], 0
        for t in times:
            cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000.0)
            ok, frame = cap.read()
            if not ok:
                targets.append(_center_crop(src_w, src_h, crop_w, crop_h))
                continue
            if not enabled:
                targets.append(_center_crop(src_w, src_h, crop_w, crop_h))
                continue
            faces, _ms = detect_faces(frame, confidence_threshold, max_dim)
            chosen = None
            if faces:
                if subject_index is not None and 0 <= int(subject_index) < len(faces):
                    chosen = faces[int(subject_index)]
                    if len(faces) > 1 and subject_index is None:
                        warnings.append({"t": t, "code": "multiple_faces", "count": len(faces)})
                else:
                    chosen = max(faces, key=lambda f: f["w"] * f["h"])
                    if len(faces) > 1:
                        warnings.append({"t": t, "code": "multiple_faces", "count": len(faces)})
            if chosen is None:
                targets.append(_center_crop(src_w, src_h, crop_w, crop_h))
                if times and (not warnings or warnings[-1].get("code") != "no_face" or
                              t - warnings[-1].get("t", 0) > sample_interval_s * 2):
                    warnings.append({"t": t, "code": "no_face" if not faces else "low_confidence",
                                     "max_score": max((f["score"] for f in faces), default=0.0)})
                continue
            faced += 1
            scores.append(chosen["score"])
            cx = chosen["x"] + chosen["w"] / 2.0
            cy = chosen["y"] + chosen["h"] * (1.0 - framing_bias)
            targets.append(_clamp_crop(cx, cy, crop_w, crop_h, src_w, src_h))
    finally:
        cap.release()

    max_step = max(20.0, src_w * 0.15)
    smoothed = smooth_path(targets, smoothing, max_step, src_w, src_h, crop_w, crop_h) if enabled else targets
    overrides = manual_overrides or {}
    keyframes = []
    for t, box in zip(times, smoothed):
        k = str(round(t, 3))
        if k in overrides:
            o = overrides[k]
            cx = float(o.get("x", box["x"])) + crop_w / 2.0
            cy = float(o.get("y", box["y"])) + crop_h / 2.0
            box = _clamp_crop(cx, cy, crop_w, crop_h, src_w, src_h)
        keyframes.append({"t": t, **box, "manual": k in overrides})
    doc = {
        "schemaVersion": 1, "enabled": bool(enabled),
        "method": "yunet-face-aware" if enabled and faced else "center-fallback",
        "model": "face_detection_yunet_2023mar.onnx", "model_sha256": model_sha256(),
        "source": {"path": str(src), "width": src_w, "height": src_h, "fps": fps, "duration_s": duration},
        "params": {"sample_interval_s": sample_interval_s, "subject_index": subject_index,
                   "framing_bias": framing_bias, "smoothing": smoothing,
                   "confidence_threshold": confidence_threshold, "max_zoom": max_zoom, "max_dim": max_dim},
        "detected_samples": faced, "sample_count": len(times),
        "confidence_mean": round(sum(scores) / len(scores), 4) if scores else 0.0,
        "warnings": warnings[:50], "keyframes": keyframes,
    }
    write_json(pdir / "edit" / "reframe.json", doc)
    return doc


def crop_expressions(doc: dict) -> tuple[str, str]:
    """FFmpeg x/y time expressions from keyframes (pure, deterministic)."""
    kfs = doc.get("keyframes") or []
    if not doc.get("enabled") or not kfs:
        return "iw/2-(iw/2/2)", "ih/2-(ih/2/2)"
    # Keep expression length bounded for long clips by thinning to <= 60 keyframes
    step = max(1, (len(kfs) + 59) // 60)
    pts = kfs[::step]
    if pts[-1] is not kfs[-1]:
        pts.append(kfs[-1])
    x_expr = f"{pts[-1]['x']:.2f}"
    y_expr = f"{pts[-1]['y']:.2f}"
    for k in reversed(pts[:-1]):
        x_expr = f"if(lt(t,{k['t']:.3f}),{k['x']:.2f},{x_expr})"
        y_expr = f"if(lt(t,{k['t']:.3f}),{k['y']:.2f},{y_expr})"
    return x_expr, y_expr
