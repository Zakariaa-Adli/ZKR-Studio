"""Original ZKR Studio style kit: five distinct presets + validated custom presets."""
from __future__ import annotations

import re
from pathlib import Path

from ..project import push_undo, read_json, write_json

ROOT = Path(__file__).resolve().parents[2]
FONTS_DIR = ROOT / "m1" / "assets" / "fonts"
PRESET_SCHEMA = 1
HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")

# Five genuinely distinct presets — original composition, not TikTok templates.
STYLE_PRESETS: dict[str, dict] = {
    "clean-editorial": {
        "name": "Clean Editorial", "description": "Quiet precision with a hairline rule and leading-aligned type.",
        "font_ar": "Cairo-VF.ttf", "font_latin": "Inter-Variable.ttf",
        "font_scale": 0.044, "line_height": 1.4, "max_chars": 44,
        "bg": "#101622", "bg_alpha": 0.88, "ink": "#F8FAFC", "accent": "#38BDF8",
        "outline_px": 0, "radius_scale": 0.006, "margin_x": 0.12, "bottom": 0.24,
        "align": "start", "accent_bar": True, "pill": False, "uppercase_latin": False,
        "motion": "editorial-rise",
    },
    "cinematic-minimal": {
        "name": "Cinematic Minimal", "description": "Serif display, restrained outline, generous breathing room.",
        "font_ar": "Amiri-Regular.ttf", "font_latin": "InstrumentSerif-Regular.ttf",
        "font_scale": 0.050, "line_height": 1.45, "max_chars": 40,
        "bg": "#070A0F", "bg_alpha": 0.55, "ink": "#F8FAFC", "accent": "#2DD4BF",
        "outline_px": 1, "radius_scale": 0.0, "margin_x": 0.10, "bottom": 0.22,
        "align": "center", "accent_bar": False, "pill": False, "uppercase_latin": False,
        "motion": "soft-fade",
    },
    "bold-social": {
        "name": "Bold Social", "description": "High-legibility solid pill with accent keyword emphasis.",
        "font_ar": "Cairo-VF.ttf", "font_latin": "SpaceGrotesk-VF.ttf",
        "font_scale": 0.056, "line_height": 1.3, "max_chars": 34,
        "bg": "#161F30", "bg_alpha": 0.95, "ink": "#F8FAFC", "accent": "#38BDF8",
        "outline_px": 0, "radius_scale": 0.022, "margin_x": 0.10, "bottom": 0.23,
        "align": "center", "accent_bar": False, "pill": True, "uppercase_latin": False,
        "motion": "word-emphasis",
    },
    "documentary": {
        "name": "Documentary", "description": "Report-style caption block with a subtle lower-third bar.",
        "font_ar": "IBMPlexSansArabic-Regular.ttf", "font_latin": "Inter-Variable.ttf",
        "font_scale": 0.040, "line_height": 1.5, "max_chars": 52,
        "bg": "#101622", "bg_alpha": 0.92, "ink": "#F8FAFC", "accent": "#F59E0B",
        "outline_px": 0, "radius_scale": 0.004, "margin_x": 0.12, "bottom": 0.20,
        "align": "start", "accent_bar": True, "pill": False, "uppercase_latin": False,
        "motion": "lower-third",
    },
    "kinetic-emphasis": {
        "name": "Kinetic Emphasis", "description": "Calligraphic Arabic display with measured word emphasis.",
        "font_ar": "ArefRuqaa-Regular.ttf", "font_latin": "SpaceGrotesk-VF.ttf",
        "font_scale": 0.054, "line_height": 1.35, "max_chars": 32,
        "bg": "#161F30", "bg_alpha": 0.90, "ink": "#F8FAFC", "accent": "#38BDF8",
        "outline_px": 0, "radius_scale": 0.012, "margin_x": 0.10, "bottom": 0.24,
        "align": "center", "accent_bar": False, "pill": True, "uppercase_latin": False,
        "motion": "kinetic-accent",
    },
}

# M2/M3 compatibility aliases; the five presets above are the M5 style kit.
STYLE_ALIASES = {"zkr-bold-ar": "bold-social", "zkr-bilingual": "clean-editorial"}

OVERRIDABLE = ("font_scale", "line_height", "max_chars", "bg", "bg_alpha", "ink", "accent",
               "outline_px", "radius_scale", "margin_x", "bottom", "align",
               "accent_bar", "pill", "uppercase_latin")


def validate_style_overrides(overrides: dict) -> dict:
    if not isinstance(overrides, dict):
        raise ValueError("style overrides must be an object")
    for k, v in overrides.items():
        if k not in OVERRIDABLE:
            raise ValueError(f"non-overridable style key: {k}")
        if k in ("bg", "ink", "accent") and not (isinstance(v, str) and HEX.match(v)):
            raise ValueError(f"{k} must be a #RRGGBB hex color")
        if k in ("font_scale", "line_height", "bg_alpha", "radius_scale", "margin_x", "bottom"):
            if not isinstance(v, (int, float)) or not (0 <= float(v) <= 2.0):
                raise ValueError(f"{k} out of range")
        if k in ("max_chars", "outline_px"):
            if not isinstance(v, int) or not (0 <= v <= 200):
                raise ValueError(f"{k} out of range")
        if k == "align" and v not in ("start", "center", "end"):
            raise ValueError("align must be start, center or end")
    return overrides


def resolve_style(style_id: str, overrides: dict | None = None, safe_zone_min_margin: float = 0.10,
                  safe_zone_min_bottom: float = 0.22) -> dict:
    base = STYLE_PRESETS.get(STYLE_ALIASES.get(style_id, style_id))
    if not base:
        raise ValueError(f"Unknown style: {style_id}")
    out = dict(base)
    if overrides:
        out.update(validate_style_overrides(overrides))
    # Safe-zone clamping: no caption may enter platform danger regions.
    out["margin_x"] = max(float(out["margin_x"]), safe_zone_min_margin)
    out["bottom"] = max(float(out["bottom"]), safe_zone_min_bottom)
    for key in ("font_ar", "font_latin"):
        if not (FONTS_DIR / out[key]).is_file():
            raise ValueError(f"Unlicensed or missing font: {out[key]}")
    return out


def _preset_file(pdir: Path) -> Path:
    return Path(pdir) / "design" / "presets.json"


def _load_store(pdir: Path) -> dict:
    f = _preset_file(pdir)
    if f.is_file():
        return read_json(f)
    return {"schemaVersion": PRESET_SCHEMA, "presets": {}, "active_style": "clean-editorial"}


def list_presets(pdir: Path) -> list[dict]:
    store = _load_store(pdir)
    out = [{"id": k, **v, "builtin": True} for k, v in STYLE_PRESETS.items()]
    out += [{"id": k, **v, "builtin": False} for k, v in store["presets"].items()]
    return out


def _save(pdir: Path, store: dict) -> None:
    _preset_file(pdir).parent.mkdir(parents=True, exist_ok=True)
    write_json(_preset_file(pdir), store)


def create_preset(pdir: Path, name: str, base_style: str, overrides: dict) -> dict:
    if not name.strip() or base_style not in STYLE_PRESETS:
        raise ValueError("Preset requires a name and a known base style")
    validate_style_overrides(overrides)
    store = _load_store(pdir)
    push_undo(pdir, "design/presets.json", store)
    pid = "custom-" + re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")[:32] or "custom-style"
    store["presets"][pid] = {"name": name.strip(), "base_style": base_style, "overrides": overrides}
    store["active_style"] = pid
    _save(pdir, store)
    return {"id": pid, **store["presets"][pid], "builtin": False, "presets": list_presets(pdir)}


def update_preset(pdir: Path, preset_id: str, overrides: dict) -> dict:
    store = _load_store(pdir)
    if preset_id not in store["presets"]:
        raise ValueError("Custom preset not found")
    merged = {**store["presets"][preset_id]["overrides"], **validate_style_overrides(overrides)}
    push_undo(pdir, "design/presets.json", store)
    store["presets"][preset_id]["overrides"] = merged
    _save(pdir, store)
    return {"id": preset_id, **store["presets"][preset_id], "builtin": False, "presets": list_presets(pdir)}


def duplicate_preset(pdir: Path, preset_id: str, new_name: str) -> dict:
    store = _load_store(pdir)
    src = store["presets"].get(preset_id) or ({"base_style": preset_id, "overrides": {}} if preset_id in STYLE_PRESETS else None)
    if not src:
        raise ValueError("Preset to duplicate not found")
    return create_preset(pdir, new_name, src["base_style"], dict(src["overrides"]))


def resolve_project_style(pdir: Path) -> dict:
    """Resolve active project style (built-in or custom preset) with OFL font check."""
    project = read_json(Path(pdir) / "project.json")
    active = project["style"]
    store = _load_store(pdir)
    if active in store["presets"]:
        p = store["presets"][active]
        return resolve_style(p["base_style"], p["overrides"])
    return resolve_style(active if active in STYLE_PRESETS or active in STYLE_ALIASES else "clean-editorial")


def reset_preset(pdir: Path, preset_id: str | None = None) -> dict:
    store = _load_store(pdir)
    push_undo(pdir, "design/presets.json", store)
    if preset_id:
        if preset_id not in store["presets"]:
            raise ValueError("Custom preset not found")
        store["presets"][preset_id]["overrides"] = {}
    else:
        store["presets"] = {}
        store["active_style"] = "clean-editorial"
    _save(pdir, store)
    return {"presets": list_presets(pdir), "active_style": store["active_style"]}
