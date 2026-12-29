"""Versioned JSON contracts for ZKR Studio M2.

Pure validation + migration logic; no I/O, no subprocesses.
"""
from __future__ import annotations

import re
from typing import Any

SCHEMA_VERSION = 1
ASPECTS = {"9:16", "16:9", "1:1"}
LANGUAGES = {"auto", "ar", "fr", "en", "ary"}
STAGES = ("created", "imported", "probed", "analysed", "captions", "styled", "rendered", "qa_passed", "exported")


class ContractError(ValueError):
    """Raised when a project document violates its schema or migration rules."""


def _require(cond: bool, msg: str) -> None:
    if not cond:
        raise ContractError(msg)


def _num(x: Any, name: str, minimum: float = 0.0) -> float:
    _require(isinstance(x, (int, float)) and not isinstance(x, bool), f"{name} must be a number")
    _require(x >= minimum, f"{name} must be >= {minimum}")
    return float(x)


def _str(x: Any, name: str, allow_empty: bool = False) -> str:
    _require(isinstance(x, str), f"{name} must be a string")
    if not allow_empty:
        _require(bool(x.strip()), f"{name} must not be empty")
    return x


def check_version(doc: dict, expected: int = SCHEMA_VERSION) -> None:
    _require(isinstance(doc, dict), "document must be an object")
    v = doc.get("schemaVersion")
    _require(isinstance(v, int), "schemaVersion must be an integer")
    _require(v <= expected, f"unsupported future schemaVersion {v} (max {expected})")


def migrate(doc: dict, kind: str) -> dict:
    """Forward migration entry point. M2 defines v1 only."""
    check_version(doc)
    if doc["schemaVersion"] < SCHEMA_VERSION:
        doc = dict(doc, schemaVersion=SCHEMA_VERSION)
    return doc


def validate_project(doc: dict) -> dict:
    check_version(doc)
    _str(doc.get("id"), "id")
    _str(doc.get("name"), "name")
    _require(doc.get("aspect") in ASPECTS, f"aspect must be one of {sorted(ASPECTS)}")
    _require(doc.get("language") in LANGUAGES, f"language must be one of {sorted(LANGUAGES)}")
    _require(doc.get("status") in STAGES, f"status must be one of {list(STAGES)}")
    _str(doc.get("created_at"), "created_at")
    _str(doc.get("updated_at"), "updated_at")
    _str(doc.get("style"), "style")
    _str(doc.get("safe_zone"), "safe_zone")
    return doc


def validate_source(doc: dict) -> dict:
    check_version(doc)
    _str(doc.get("path"), "path")
    _str(doc.get("name"), "name")
    _require(doc.get("sha256") is None or (isinstance(doc["sha256"], str) and len(doc["sha256"]) == 64),
             "sha256 must be a 64-char hex digest or null")
    return doc


def validate_probe(doc: dict) -> dict:
    check_version(doc)
    _num(doc.get("duration_s"), "duration_s", 0.01)
    _require(isinstance(doc.get("streams"), list) and doc["streams"], "streams must be a non-empty list")
    for s in doc["streams"]:
        _require(s.get("codec_type") in ("video", "audio", "subtitle"), "invalid stream codec_type")
    return doc


def _ranges(value: Any, name: str) -> list[list[float]]:
    _require(isinstance(value, list), f"{name} must be a list")
    out = []
    for r in value:
        _require(isinstance(r, list) and len(r) == 2, f"{name} entries must be [start, end]")
        s, e = _num(r[0], f"{name}.start"), _num(r[1], f"{name}.end")
        _require(e > s, f"{name} end must exceed start")
        out.append([s, e])
    return out


def validate_cut_plan(doc: dict) -> dict:
    check_version(doc)
    _num(doc.get("duration_s"), "duration_s", 0.01)
    _num(doc.get("threshold_db"), "threshold_db", -120.0)
    _num(doc.get("min_silence_s"), "min_silence_s", 0.01)
    _num(doc.get("kept_total_s"), "kept_total_s", 0.01)
    _ranges(doc.get("silences", []), "silences")
    kept = _ranges(doc.get("kept", []), "kept")
    _require(kept, "kept must contain at least one range")
    return doc


def validate_transcript(doc: dict) -> dict:
    check_version(doc)
    _str(doc.get("engine"), "engine")
    _str(doc.get("model"), "model")
    _require(doc.get("language") in LANGUAGES, "invalid language")
    _require(isinstance(doc.get("word_timestamps"), bool), "word_timestamps must be bool")
    _num(doc.get("duration_s"), "duration_s", 0.01)
    segs = doc.get("segments", [])
    _require(isinstance(segs, list), "segments must be a list")
    for seg in segs:
        _num(seg.get("start"), "segment.start")
        _num(seg.get("end"), "segment.end")
        _require(seg["end"] >= seg["start"], "segment end < start")
        _str(seg.get("text", ""), "segment.text", allow_empty=True)
    return doc


def validate_captions(doc: dict) -> dict:
    check_version(doc)
    _num(doc.get("version"), "version", 1)
    _require(isinstance(doc.get("edited"), bool), "edited must be bool")
    _str(doc.get("style"), "style")
    _str(doc.get("safe_zone"), "safe_zone")
    cards = doc.get("cards", [])
    _require(isinstance(cards, list) and cards, "cards must be a non-empty list")
    ids = set()
    for c in cards:
        _str(c.get("id"), "card.id")
        _require(c["id"] not in ids, f"duplicate card id: {c['id']}")
        ids.add(c["id"])
        _num(c.get("s"), "card.s")
        _num(c.get("e"), "card.e")
        _require(c["e"] > c["s"], "card end must exceed start")
        _str(c.get("text"), "card.text")
    return doc


def validate_audio_report(doc: dict) -> dict:
    check_version(doc)
    _num(doc.get("integrated_lufs"), "integrated_lufs", -70.0)
    _num(doc.get("true_peak_dbfs"), "true_peak_dbfs", -70.0)
    _num(doc.get("target_lufs"), "target_lufs", -70.0)
    _require(isinstance(doc.get("ok"), bool), "ok must be bool")
    return doc


def validate_qa(doc: dict) -> dict:
    check_version(doc)
    _require(isinstance(doc.get("assertions"), dict), "assertions must be an object")
    _require(isinstance(doc.get("ok"), bool), "ok must be bool")
    return doc


def srt_timestamp(seconds: float) -> str:
    _require(seconds >= 0, "SRT timestamp must be non-negative")
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}".replace(".", ",")


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", text.strip().lower()).strip("-")
    return slug[:40] or "project"
