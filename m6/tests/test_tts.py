"""Offline multilingual TTS tests: Arabic, English, French, dictionary, timeline insertion."""
from __future__ import annotations

import json, sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from zkr.m6 import tts  # noqa: E402
from zkr.project import create_project, write_json  # noqa: E402


def test_provider_availability_and_languages():
    st = {p["name"]: p for p in tts.tts_status()}
    assert st["tiny-voca-arabic"]["available"] is True
    assert st["kokoro-multilingual"]["available"] is True
    assert st["fish-audio-optional"]["available"] is False
    assert "ar" in st["tiny-voca-arabic"]["languages"]
    assert {"en", "fr"}.issubset(st["kokoro-multilingual"]["languages"])


@pytest.mark.parametrize("lang,text", [
    ("ar", "مرحباً بكم في استوديو ZKR"),
    ("en", "Hello, welcome to ZKR Studio."),
    ("fr", "Bonjour, bienvenue dans le studio."),
])
def test_local_tts_generation(tmp_path, lang, text):
    pdir = create_project("TTS", workspace=tmp_path)
    seg = tts.synthesize(pdir, text, language=lang, speed=1.0)
    assert seg["ai_generated"] is True and seg["rms"] > 0.001
    assert seg["duration_s"] > 0.3 and seg["sample_rate"] == 24000
    assert (pdir / seg["path"]).is_file() and (pdir / "audio" / "tts" / f"{seg['id']}.json").is_file()
    manifest = tts.insert_segment(pdir, seg["id"], 1.5)
    assert manifest["segments"][0]["start_s"] == 1.5
    assert manifest["segments"][0]["ai_generated"] is True


def test_dictionary_speed_bounds_and_darija_note(tmp_path):
    pdir = create_project("TTS2", workspace=tmp_path)
    write_json(pdir / "design" / "pronunciation.json", {"ZKR": "زد كاي آر"})
    seg = tts.synthesize(pdir, "مرحباً ZKR", language="ary")
    assert "ZKR" in seg["dictionary_applied"] and "ZD" not in seg["effective_text"]
    assert "Darija" in (seg["darija_note"] or "")
    with pytest.raises(ValueError):
        tts.synthesize(pdir, "hi", language="en", speed=5.0)
    with pytest.raises(RuntimeError):
        tts.synthesize(pdir, "hi", language="ja")
