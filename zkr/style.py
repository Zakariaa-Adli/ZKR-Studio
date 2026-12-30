"""Original ZKR dark theme tokens, two caption styles, safe-zone presets and pixel QA."""
from __future__ import annotations

from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
FONTS_DIR = ROOT / "m1" / "assets" / "fonts"

TOKENS = {
    "bg": "#070A0F", "surface": "#101622", "surfaceElevated": "#161F30",
    "ink": "#F8FAFC", "muted": "#94A3B8", "accent": "#38BDF8",
    "teal": "#2DD4BF", "warm": "#F59E0B",
}

STYLES = {
    "zkr-bold-ar": {
        "name": "ZKR Bold Arabic", "font_ar": "IBMPlexSansArabic-Regular.ttf",
        "font_latin": "Inter-Variable.ttf", "font_scale": 0.052,
        "bg_alpha": 0.92, "radius_scale": 0.022, "margin_x": 0.10,
        "bottom": 0.22, "pill": True, "accent_bar": True,
        "licences": ["m1/assets/fonts/OFL-IBM-Plex-Sans-Arabic.txt", "m1/assets/fonts/OFL-Inter.txt"],
    },
    "zkr-bilingual": {
        "name": "ZKR Clean Bilingual", "font_ar": "IBMPlexSansArabic-Regular.ttf",
        "font_latin": "Inter-Variable.ttf", "font_scale": 0.042,
        "bg_alpha": 0.86, "radius_scale": 0.016, "margin_x": 0.10,
        "bottom": 0.22, "pill": True, "accent_bar": False,
        "licences": ["m1/assets/fonts/OFL-IBM-Plex-Sans-Arabic.txt", "m1/assets/fonts/OFL-Inter.txt"],
    },
}

# Danger rectangles as fractions (x0, y0, x1, y1); M1 validated reels-like subset is the baseline.
SAFE_ZONES = {
    "reels": {"label": "Instagram Reels (M1-validated subset)",
              "bottom": 0.20, "side_x": 0.08, "side_y0": 0.25, "top": 0.0},
    "shorts": {"label": "YouTube Shorts (conservative)",
               "bottom": 0.22, "side_x": 0.09, "side_y0": 0.25, "top": 0.12},
    "tiktok": {"label": "TikTok (conservative)",
               "bottom": 0.22, "side_x": 0.10, "side_y0": 0.25, "top": 0.14},
    "youtube": {"label": "YouTube 16:9",
                "bottom": 0.14, "side_x": 0.05, "side_y0": 0.15, "top": 0.0},
}


def safe_zone_boxes(width: int, height: int, preset: str) -> dict[str, tuple[int, int, int, int]]:
    if preset not in SAFE_ZONES:
        raise ValueError(f"Unknown safe-zone preset: {preset}")
    z = SAFE_ZONES[preset]
    sx = int(width * z["side_x"])
    return {
        "bottom": (0, int(height * (1 - z["bottom"])), width, height),
        "left": (0, int(height * z["side_y0"]), sx, height),
        "right": (width - sx, int(height * z["side_y0"]), width, height),
        "top": (0, 0, width, int(height * z["top"])) if z["top"] > 0 else None,
    }


def safe_zone_check(image_path: Path, preset: str, bg=(7, 10, 15), threshold: int = 60) -> dict:
    im = Image.open(image_path).convert("RGB")
    w, h = im.size
    counts = {}
    for name, box in safe_zone_boxes(w, h, preset).items():
        if box is None:
            continue
        crop = im.crop(box)
        counts[name] = sum(1 for px in crop.getdata() if sum(abs(px[i] - bg[i]) for i in range(3)) > threshold)
    return {"preset": preset, "counts": counts, "pass": sum(counts.values()) == 0}


def safe_zone_check_overlay(overlay_png: Path, preset: str, overlay_y: int,
                            full_width: int, full_height: int, alpha_threshold: int = 40) -> dict:
    """Check non-transparent caption overlay pixels against full-frame danger zones."""
    im = Image.open(overlay_png).convert("RGBA")
    w, h = im.size
    boxes = {k: v for k, v in safe_zone_boxes(full_width, full_height, preset).items() if v}
    counts = {k: 0 for k in boxes}
    px = im.load()
    for y in range(h):
        gy = overlay_y + y
        for x in range(w):
            if px[x, y][3] <= alpha_threshold:
                continue
            for name, (x0, y0, x1, y1) in boxes.items():
                if x0 <= x < x1 and y0 <= gy < y1:
                    counts[name] += 1
    return {"preset": preset, "overlay_y": overlay_y, "counts": counts,
            "pass": sum(counts.values()) == 0}


def scene_html(cards: list[dict], style_id: str, safe_zone: str, transparent: bool = False,
               position: dict | None = None) -> str:
    """Generate an original, pure frame(t) HTML compositor scene (no wall-clock animation)."""
    if style_id not in STYLES:
        raise ValueError(f"Unknown style: {style_id}")
    if safe_zone not in SAFE_ZONES:
        raise ValueError(f"Unknown safe zone: {safe_zone}")
    s = STYLES[style_id]
    z = SAFE_ZONES[safe_zone]
    import json
    payload = json.dumps([{"s": c["s"], "e": c["e"], "text": c["text"], "rtl": c.get("rtl", False)}
                          for c in cards], ensure_ascii=False)
    # Safe-zone preset constrains caption margins; no web fonts or network requests.
    margin_x = max(s["margin_x"], z["side_x"] + 0.02)
    bottom = max(s["bottom"], z["bottom"] + 0.02)
    if position:
        if position.get("margin_x") is not None:
            margin_x = min(0.30, max(z["side_x"] + 0.02, float(position["margin_x"])))
        if position.get("bottom") is not None:
            bottom = min(0.70, max(z["bottom"] + 0.02, float(position["bottom"])))
    bg = "transparent" if transparent else TOKENS["bg"]
    return f"""<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<style>
@font-face {{ font-family: 'ZKRArabic'; src: url('/fonts/{s["font_ar"]}') format('truetype'); }}
@font-face {{ font-family: 'ZKRLatin'; src: url('/fonts/{s["font_latin"]}') format('truetype'); }}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{ width: 100%; height: 100%; overflow: hidden; background: {bg}; }}
#stage {{ position: relative; width: 100%; height: 100%; background: {bg}; color: {TOKENS["ink"]}; }}
#bar {{ position: absolute; top: 0; left: 0; width: 0; height: 6px; background: {TOKENS["accent"]}; display: {'block' if s['accent_bar'] else 'none'}; }}
#caption {{
  position: absolute; left: {margin_x * 100:.2f}%; right: {margin_x * 100:.2f}%; bottom: {bottom * 100:.2f}%;
  padding: 0.06em 0.07em; text-align: center; line-height: 1.35;
  font-family: 'ZKRArabic', 'ZKRLatin', sans-serif;
  background: rgba(16, 22, 34, {s['bg_alpha']}); border-radius: 0.16em;
  direction: rtl; unicode-bidi: plaintext;
}}
</style>
</head>
<body>
<div id="stage"><div id="bar"></div><div id="caption"></div></div>
<script>
const CARDS = {payload};
window.drawZkrFrame = function(t, total) {{
  const card = CARDS.find(c => t >= c.s && t < c.e) || null;
  const w = document.getElementById('stage').clientWidth;
  const cap = document.getElementById('caption');
  cap.style.fontSize = Math.max(18, Math.round(w * {s['font_scale']})) + 'px';
  cap.style.borderRadius = Math.round(w * {s['radius_scale']}) + 'px';
  cap.style.visibility = card ? 'visible' : 'hidden';
  if (card) {{
    cap.textContent = card.text;
    cap.style.direction = card.rtl ? 'rtl' : 'ltr';
  }}
  document.getElementById('bar').style.width = (Math.min(1, t / Math.max(0.01, total || 10)) * 100).toFixed(3) + '%';
  return card;
}};
window.zkrFontsReady = () => Promise.all([
  document.fonts.load('40px ZKRArabic'), document.fonts.load('40px ZKRLatin')
]).then(() => document.fonts.ready);
</script>
</body>
</html>
"""
