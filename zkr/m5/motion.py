"""Deterministic, CPU-conscious motion specification shared by preview and export."""
from __future__ import annotations

from pathlib import Path

from ..project import push_undo, read_json, write_json

MOTION_SCHEMA = 1
MOTION_PRESETS = {
    "none": {"entrance_ms": 0, "exit_ms": 0, "rise_px": 0, "word_emphasis": False,
             "accent_wipe": False, "lower_third": False},
    "soft-fade": {"entrance_ms": 140, "exit_ms": 100, "rise_px": 0,
                  "word_emphasis": False, "accent_wipe": False, "lower_third": False},
    "editorial-rise": {"entrance_ms": 180, "exit_ms": 120, "rise_px": 6,
                       "word_emphasis": False, "accent_wipe": False, "lower_third": False},
    "word-emphasis": {"entrance_ms": 140, "exit_ms": 100, "rise_px": 3,
                      "word_emphasis": True, "accent_wipe": False, "lower_third": False},
    "lower-third": {"entrance_ms": 220, "exit_ms": 140, "rise_px": 8,
                    "word_emphasis": False, "accent_wipe": False, "lower_third": True},
    "kinetic-accent": {"entrance_ms": 160, "exit_ms": 100, "rise_px": 4,
                       "word_emphasis": True, "accent_wipe": True, "lower_third": False},
}


def ease_out_cubic(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3


def caption_motion(t: float, start: float, end: float, spec: dict,
                   reduced_motion: bool = False) -> dict:
    """Pure time function: returns opacity, translation y (px) and accent progress 0..1."""
    if reduced_motion or spec.get("reduced_motion"):
        return {"opacity": 1.0, "dy_px": 0.0, "accent": 1.0, "emphasis": False}
    ent = max(0, int(spec.get("entrance_ms", 0))) / 1000.0
    ex = max(0, int(spec.get("exit_ms", 0))) / 1000.0
    rise = float(spec.get("rise_px", 0))
    op, dy = 1.0, 0.0
    if ent > 0 and t < start + ent:
        p = ease_out_cubic((t - start) / ent)
        op *= p
        dy += rise * (1.0 - p)
    if ex > 0 and t > end - ex:
        p = ease_out_cubic((end - t) / ex)
        op *= p
    accent = ease_out_cubic((t - start) / ent) if ent > 0 and spec.get("accent_wipe") else 1.0
    return {"opacity": round(op, 4), "dy_px": round(dy, 2),
            "accent": round(accent, 4), "emphasis": bool(spec.get("word_emphasis"))}


def load_motion(pdir: Path) -> dict:
    f = Path(pdir) / "design" / "motion.json"
    if f.is_file():
        return read_json(f)
    return {"schemaVersion": MOTION_SCHEMA, "preset": "editorial-rise", "reduced_motion": False,
            "entrance_ms": 180, "exit_ms": 120, "rise_px": 6}


def set_motion(pdir: Path, preset: str, reduced_motion: bool = False,
               entrance_ms: int | None = None, exit_ms: int | None = None) -> dict:
    if preset not in MOTION_PRESETS:
        raise ValueError(f"Unknown motion preset: {preset}")
    base = MOTION_PRESETS[preset]
    doc = {"schemaVersion": MOTION_SCHEMA, "preset": preset,
           "reduced_motion": bool(reduced_motion),
           "entrance_ms": int(entrance_ms if entrance_ms is not None else base["entrance_ms"]),
           "exit_ms": int(exit_ms if exit_ms is not None else base["exit_ms"]),
           "rise_px": int(base["rise_px"]),
           "word_emphasis": bool(base["word_emphasis"]),
           "accent_wipe": bool(base["accent_wipe"]),
           "lower_third": bool(base["lower_third"])}
    if not (0 <= doc["entrance_ms"] <= 600 and 0 <= doc["exit_ms"] <= 600):
        raise ValueError("motion duration must be between 0 and 600 ms")
    if reduced_motion:
        doc["rise_px"] = 0
    f = Path(pdir) / "design" / "motion.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    push_undo(pdir, "design/motion.json", load_motion(pdir))
    write_json(f, doc)
    return doc
