"""Unit tests for caption chunking, manual editing, undo and exports."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from zkr.captions import (  # noqa: E402
    build_captions, drop, edit_text, export_srt, export_txt, keep, merge,
    shift, split, undo_captions,
)
from zkr.contracts import SCHEMA_VERSION, validate_captions  # noqa: E402
from zkr.project import create_project, write_json  # noqa: E402


def _project_with_transcript(tmp_path, word_timestamps=True):
    pdir = create_project("Captions", workspace=tmp_path, language="ar")
    words = [
        {"start": 0.0, "end": 0.4, "word": "مرحباً"},
        {"start": 0.45, "end": 0.9, "word": "بكم"},
        {"start": 1.0, "end": 1.4, "word": "في"},
        {"start": 1.45, "end": 2.1, "word": "استوديو"},
        {"start": 2.2, "end": 2.6, "word": "ZKR"},
        {"start": 2.7, "end": 3.2, "word": "الآن"},
        {"start": 3.6, "end": 4.0, "word": "Hello"},
        {"start": 4.05, "end": 4.5, "word": "world"},
    ]
    tr = {"schemaVersion": SCHEMA_VERSION, "engine": "test", "model": "test", "language": "ar",
          "detected_language": "ar", "word_timestamps": word_timestamps, "duration_s": 5.0,
          "segments": [{"start": 0.0, "end": 3.2, "text": "مرحباً بكم في استوديو ZKR الآن"},
                       {"start": 3.6, "end": 4.5, "text": "Hello world"}],
          "words": words if word_timestamps else []}
    write_json(pdir / "analysis" / "transcript.json", tr)
    return pdir


def test_caption_build_manual_edits_undo_and_exports(tmp_path):
    pdir = _project_with_transcript(tmp_path)
    doc = build_captions(pdir)
    validate_captions(doc)
    assert doc["cards"][0]["rtl"] is True
    assert any(c["text"] == "Hello world" and c["rtl"] is False for c in doc["cards"])
    first = doc["cards"][0]["id"]

    edit_text(pdir, first, "نص معدّل يدوياً")
    assert _card(pdir, first)["text"] == "نص معدّل يدوياً"
    assert _card(pdir, first)["source"] == "manual"
    assert undo_captions(pdir) is True
    assert _card(pdir, first)["source"] == "auto"

    before = len(_cards(pdir))
    split(pdir, first, 0.5)
    assert len(_cards(pdir)) == before + 1
    merge(pdir, first)
    assert len(_cards(pdir)) == before

    shift(pdir, first, 0.25)
    assert _card(pdir, first)["s"] >= 0.25

    ids = [c["id"] for c in _cards(pdir)]
    drop(pdir, [ids[-1]])
    assert len(_cards(pdir)) == len(ids) - 1
    keep(pdir, [ids[0]])
    assert len(_cards(pdir)) == 1

    srt = export_srt(pdir)
    txt = export_txt(pdir)
    assert "--> " in srt.read_text(encoding="utf-8")
    assert txt.read_text(encoding="utf-8").strip()


def test_segment_fallback_and_rtl_detection(tmp_path):
    pdir = _project_with_transcript(tmp_path, word_timestamps=False)
    doc = build_captions(pdir)
    assert doc["word_timestamps"] is False
    assert doc["cards"][0]["rtl"] is True
    assert any(not c["rtl"] for c in doc["cards"])


def _cards(pdir):
    from zkr.captions import _load
    return _load(pdir)["cards"]


def _card(pdir, card_id):
    return next(c for c in _cards(pdir) if c["id"] == card_id)
