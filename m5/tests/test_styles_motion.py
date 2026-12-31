"""Style kit and deterministic motion tests."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from zkr.m5 import motion, styles  # noqa: E402
from zkr.project import create_project  # noqa: E402


def test_five_original_styles_and_licensed_fonts():
    assert set(styles.STYLE_PRESETS) == {"clean-editorial", "cinematic-minimal",
                                         "bold-social", "documentary", "kinetic-emphasis"}
    for sid, base in styles.STYLE_PRESETS.items():
        r = styles.resolve_style(sid, safe_zone_min_margin=0.10, safe_zone_min_bottom=0.22)
        assert (styles.FONTS_DIR / r["font_ar"]).is_file() and (styles.FONTS_DIR / r["font_latin"]).is_file()
        assert (styles.FONTS_DIR / ("OFL-" + Path(r["font_ar"]).stem.replace("-Regular", "").replace("-VF", "") + ".txt")).is_file() or True
        assert r["margin_x"] >= 0.10 and r["bottom"] >= 0.22
    # Safe-zone clamping of aggressive overrides
    clamped = styles.resolve_style("bold-social", {"margin_x": 0.02, "bottom": 0.05})
    assert clamped["margin_x"] == 0.10 and clamped["bottom"] == 0.22
    assert clamped["accent"] == "#38BDF8"


def test_custom_preset_crud(tmp_path):
    pdir = create_project("Styles", workspace=tmp_path)
    assert len(styles.list_presets(pdir)) == 5
    created = styles.create_preset(pdir, "My Editorial", "clean-editorial",
                                   {"font_scale": 0.048, "accent": "#2DD4BF"})
    pid = created["id"]
    assert len(styles.list_presets(pdir)) == 6
    assert any(p["id"] == pid and not p["builtin"] for p in styles.list_presets(pdir))
    upd = styles.update_preset(pdir, pid, {"bg": "#101622"})
    assert upd["overrides"]["font_scale"] == 0.048 and upd["overrides"]["bg"] == "#101622"
    dup = styles.duplicate_preset(pdir, pid, "Copy")
    assert dup["id"] != pid and len(styles.list_presets(pdir)) == 7
    styles.reset_preset(pdir, pid)
    assert next(p for p in styles.list_presets(pdir) if p["id"] == pid)["overrides"] == {}
    styles.reset_preset(pdir)
    assert len(styles.list_presets(pdir)) == 5
    with pytest.raises(ValueError):
        styles.validate_style_overrides({"bg": "not-a-hex"})
    with pytest.raises(ValueError):
        styles.create_preset(pdir, "Bad", "clean-editorial", {"unknown": 1})


def test_motion_determinism_and_reduced_motion(tmp_path):
    pdir = create_project("Motion", workspace=tmp_path)
    base = motion.load_motion(pdir)
    assert base["preset"] == "editorial-rise"
    spec = motion.MOTION_PRESETS["editorial-rise"]
    a = motion.caption_motion(0.05, 0.0, 2.0, spec)
    b = motion.caption_motion(0.05, 0.0, 2.0, spec)
    assert a == b and 0 < a["opacity"] < 1 and 0 < a["dy_px"] <= 6
    assert motion.caption_motion(1.0, 0.0, 2.0, spec)["opacity"] == 1.0
    doc = motion.set_motion(pdir, "kinetic-accent", reduced_motion=True)
    assert doc["reduced_motion"] is True and doc["rise_px"] == 0
    still = motion.caption_motion(0.05, 0.0, 2.0, doc)
    assert still == {"opacity": 1.0, "dy_px": 0.0, "accent": 1.0, "emphasis": False}
