"""Deterministic Chrome frame renderer: preview contact sheet and final composited MP4."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from PIL import Image

from .captions import _load as load_captions
from .media import source_path
from .project import append_provenance, read_json, set_status, write_json
from .style import FONTS_DIR, scene_html

COMPOSITOR = Path(__file__).resolve().parent / "render" / "compositor.js"
OVERLAY_Y_FRACTION = 0.625  # upper bound of caption region (captions sit at bottom >= 22%)


def _checked(cmd: list[str]) -> subprocess.CompletedProcess:
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"Render command failed: {' '.join(cmd[:8])} ...\n{r.stderr[-1000:]}")
    return r


def _duration(pdir: Path) -> float:
    wav = pdir / "audio" / "master.wav"
    r = _checked(["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", str(wav)])
    return float(json.loads(r.stdout)["format"]["duration"])


def write_scene(pdir: Path, transparent: bool = False) -> Path:
    pdir = Path(pdir)
    doc = load_captions(pdir)
    dst = pdir / "render" / ("scene_overlay.html" if transparent else "scene.html")
    from .m5 import motion as m5_motion, styles as m5_styles
    resolved = m5_styles.resolve_project_style(pdir)
    motion_doc = m5_motion.load_motion(pdir)
    dst.write_text(scene_html(doc["cards"], doc["style"], doc["safe_zone"], transparent=transparent,
                              position=doc.get("position"), style_config=resolved,
                              motion_config=motion_doc), encoding="utf-8")
    return dst


def prepare_footage(pdir: Path, width: int, height: int, fps: int = 30) -> Path:
    """Reframe source to output canvas (scale+pad obsidian) and apply the silence cut plan."""
    pdir = Path(pdir)
    plan = read_json(pdir / "analysis" / "cut-plan.json")
    src = source_path(pdir)
    expr = "+".join(f"between(t,{s:.3f},{e:.3f})" for s, e in plan["kept"])
    dst = pdir / "cache" / "footage_cut.mp4"
    # Optional face-aware crop runs BEFORE select/setpts so its keyframe t uses source time.
    crop_prefix = ""
    reframe_file = pdir / "edit" / "reframe.json"
    if reframe_file.is_file():
        from .m5.reframe import crop_expressions
        rf = read_json(reframe_file)
        if rf.get("enabled") and rf.get("keyframes"):
            x_expr, y_expr = crop_expressions(rf)
            cw, ch = int(rf["keyframes"][0]["w"]), int(rf["keyframes"][0]["h"])
            crop_prefix = f"crop={cw}:{ch}:x='{x_expr}':y='{y_expr}',"
    vf = (crop_prefix +
          f"select='{expr}',setpts=N/({fps}*TB),"
          f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
          f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=#070A0F,format=yuv420p")
    _checked(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-an", "-vf", vf,
              "-r", str(fps), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", str(dst)])
    return dst


def _capture(scene: Path, outdir: Path, width: int, height: int, fps: int,
             duration: float, times: list[float] | None = None,
             png_alpha: bool = False) -> dict:
    ext = "png" if png_alpha else "jpg"
    if outdir.exists():
        for f in outdir.glob("*." + ext):
            f.unlink()
    outdir.mkdir(parents=True, exist_ok=True)
    cmd = ["node", str(COMPOSITOR), "--scene", str(scene), "--fonts", str(FONTS_DIR),
           "--out", str(outdir), "--width", str(width), "--height", str(height),
           "--fps", str(fps), "--duration", f"{duration:.3f}",
           "--format", "png" if png_alpha else "jpeg"]
    if png_alpha:
        oy = int(height * OVERLAY_Y_FRACTION)
        cmd += ["--omit-background", "--clip-y", str(oy), "--clip-h", str(height - oy)]
    if times is not None:
        cmd += ["--times", ",".join(f"{t:.3f}" for t in times)]
    return json.loads(_checked(cmd).stdout.strip().splitlines()[-1])


def render_preview(pdir: Path, width: int = 360, height: int = 640, samples: int = 8) -> dict:
    """Fast caption/style/safe-zone preview contact sheet on the dark ZKR canvas."""
    pdir = Path(pdir)
    scene = write_scene(pdir, transparent=False)
    duration = _duration(pdir)
    times = [round(duration * (i + 0.5) / samples, 3) for i in range(samples)]
    out = pdir / "render" / "preview"
    cap = _capture(scene, out, width, height, 1, duration, times)
    frames = sorted(out.glob("*.jpg"))
    cols = 4
    rows = (len(frames) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * width, rows * height), (7, 10, 15))
    for i, fp in enumerate(frames):
        sheet.paste(Image.open(fp).convert("RGB"), ((i % cols) * width, (i // cols) * height))
    sheet_path = out / "contact.jpg"
    sheet.save(sheet_path, quality=85)
    report = {"mode": "preview", "capture": cap, "contact_sheet": str(sheet_path),
              "sample_count": len(frames), "duration_s": duration}
    write_json(pdir / "render" / "preview.json", report)
    append_provenance(pdir, {"stage": "render.preview", "result": "ok",
                             "inputs": {"captions": "edit/captions.json"},
                             "outputs": ["render/preview/contact.jpg", "render/preview.json"]})
    return report


def render_final(pdir: Path, width: int = 1080, height: int = 1920, fps: int = 30,
                 preset: str = "veryfast", crf: int = 23) -> dict:
    """Composite reframed source footage + transparent Chrome caption overlay + mastered audio."""
    pdir = Path(pdir)
    duration = _duration(pdir)
    footage = prepare_footage(pdir, width, height, fps)
    scene = write_scene(pdir, transparent=True)
    frames_dir = pdir / "render" / "frames"
    cap = _capture(scene, frames_dir, width, height, fps, duration, png_alpha=True)
    oy = int(height * OVERLAY_Y_FRACTION)
    dst = pdir / "exports" / "final.mp4"
    _checked(["ffmpeg", "-v", "error", "-y", "-i", str(footage),
              "-framerate", str(fps), "-i", str(frames_dir / "%06d.png"),
              "-i", str(pdir / "audio" / "master.wav"),
              "-filter_complex",
              f"[0:v][1:v]overlay=0:{oy}:shortest=1,scale=in_range=full:out_range=tv,format=yuv420p[v]",
              "-map", "[v]", "-map", "2:a:0",
              "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
              "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
              "-movflags", "+faststart", "-shortest", str(dst)])
    manifest = {
        "mode": "final", "width": width, "height": height, "fps": fps,
        "preset": preset, "crf": crf, "duration_s": duration,
        "overlay_y": oy, "capture": cap, "output": "exports/final.mp4",
        "output_bytes": dst.stat().st_size,
        "captions_version": load_captions(pdir)["version"],
    }
    write_json(pdir / "render" / "manifest.json", manifest)
    append_provenance(pdir, {"stage": "render.final", "result": "ok",
                             "inputs": {"captions_version": manifest["captions_version"],
                                        "scene": "render/scene_overlay.html",
                                        "footage": "cache/footage_cut.mp4"},
                             "outputs": ["exports/final.mp4", "render/manifest.json"]})
    set_status(pdir, "rendered")
    return manifest
