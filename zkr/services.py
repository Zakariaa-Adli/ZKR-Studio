"""Unified service layer: CLI, FastAPI and MCP all dispatch through these handlers (ADR-008)."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Callable

from . import asr, audio, captions, media, qa, render, style
from .capabilities import (CAPABILITY_MANIFEST, CAPABILITIES, validate_input,
                           validate_output, validate_manifest)
from .jobs import finish_job, start_owned_job, write_job
from .project import (LOCK_TTL_READ_S, LOCK_TTL_WRITE_S, ProjectLockedError,
                      create_project, list_projects, lock_status, open_project,
                      project_lock, read_json, release_lock, set_status,
                      sha256_file, workspace_root, write_json)
from .contracts import SCHEMA_VERSION, validate_project, validate_source

SAFE_ID = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
ALLOWED_MEDIA = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v",
                 ".wav", ".mp3", ".m4a", ".flac", ".ogg"}
MAX_IMPORT_BYTES = 500 * 1024 * 1024


class CapabilityError(Exception):
    def __init__(self, code: str, message: str, recovery: str = "", details: dict | None = None):
        self.code, self.message, self.recovery, self.details = code, message, recovery, details or {}
        super().__init__(f"{code}: {message}")

    def to_dict(self) -> dict:
        return {"ok": False, "error": {"code": self.code, "message": self.message,
                                       "recovery": self.recovery, "details": self.details}}


def project_dir(workspace: str | Path | None, project_id: str) -> Path:
    if not SAFE_ID.match(project_id):
        raise CapabilityError("E_PATH", "Invalid project id", "Use an id returned by projects_list")
    root = workspace_root(workspace)
    p = (root / project_id).resolve()
    if p.parent != root or not (p / "project.json").is_file():
        raise CapabilityError("E_NOT_FOUND", "Project not found", "Call projects_list")
    return open_project(p)


def _state(pdir: Path) -> dict:
    def load(rel):
        f = pdir / rel
        return read_json(f) if f.is_file() else None
    captions_doc = load("edit/captions.json")
    tr = load("analysis/transcript.json")
    plan = load("analysis/cut-plan.json")
    from .jobs import list_jobs
    hist = pdir / "edit" / "history"
    def has(key):
        f = hist / key
        try:
            return bool(read_json(f)) if f.is_file() else False
        except Exception:  # noqa: BLE001
            return False
    return {
        "project": load("project.json"), "source": load("source.json"),
        "probe": load("analysis/probe.json"), "cut_plan": plan,
        "transcript": ({"engine": tr["engine"], "model": tr["model"], "language": tr["language"],
                        "word_timestamps": tr["word_timestamps"], "segments": len(tr["segments"]),
                        "words": len(tr["words"])} if tr else None),
        "captions": captions_doc, "audio_report": load("audio/report.json"),
        "qa": load("exports/qa.json"),
        "preview_exists": (pdir / "render" / "preview" / "contact.jpg").is_file(),
        "exports": {n: (pdir / "exports" / n).is_file()
                    for n in ("final.mp4", "subtitles.srt", "transcript.txt", "qa.json")},
        "jobs": list_jobs(pdir),
        "history": {"can_undo": has("edit_captions.json"),
                    "can_redo": has("edit_captions.redo.json")},
        "timeline": {"kept": plan["kept"] if plan else [],
                     "cut_duration_s": plan["kept_total_s"] if plan else None},
    }


def _job_status(pdir: Path, job_id: str | None) -> dict:
    from .jobs import list_jobs, read_job
    job = read_job(pdir, job_id) if job_id else (list_jobs(pdir)[0] if list_jobs(pdir) else None)
    if not job:
        raise CapabilityError("E_NOT_FOUND", "Job not found", "Run a job capability first")
    return {"job": job}


def _import(a: dict, pdir: Path) -> dict:
    from .project import utc_now
    src = Path(a["path"]).expanduser()
    if not src.is_absolute():
        raise CapabilityError("E_PATH", "Import path must be absolute", "Pass a resolved local file path")
    real = src.resolve()
    if not real.is_file() or real.suffix.lower() not in ALLOWED_MEDIA:
        raise CapabilityError("E_PATH", "Unsupported or missing media file",
                              "Provide an existing video/audio file with a supported extension")
    if real.stat().st_size > MAX_IMPORT_BYTES:
        raise CapabilityError("E_PATH", "Media exceeds 500 MB cap", "Trim or compress the source")
    dst_dir = pdir / "source"
    dst_dir.mkdir(parents=True, exist_ok=True)
    dst = dst_dir / re.sub(r"[^a-zA-Z0-9._-]", "_", real.name)[:120]
    if real != dst:
        import shutil
        shutil.copyfile(real, dst)
    doc = {"schemaVersion": SCHEMA_VERSION, "path": str(dst), "name": dst.name,
           "size_bytes": dst.stat().st_size, "sha256": sha256_file(dst), "imported_at": utc_now()}
    validate_source(doc)
    write_json(pdir / "source.json", doc)
    set_status(pdir, "imported")
    return {"source": doc}


HANDLERS: dict[str, Callable[[dict, Path | None, str], dict]] = {
    "health": lambda a, p, w: {"status": "ok", "offline": True, "workspace": str(workspace_root(w))},
    "capabilities": lambda a, p, w: {"manifest_version": CAPABILITY_MANIFEST["manifest_version"],
                                     "capabilities": list(CAPABILITIES)},
    "licences": lambda a, p, w: {"registry": "m1/licences/registry.json",
                                 "model_manifest": "m1/licences/model_download_manifest.json"},
    "projects_list": lambda a, p, w: {"projects": list_projects(w)},
    "project_get": lambda a, p, w: {"project": read_json(p / "project.json")},
    "project_state": lambda a, p, w: {"state": _state(p)},
    "captions_get": lambda a, p, w: {"captions": captions._load(p)},
    "job_status": lambda a, p, w: _job_status(p, a.get("job_id")),
    "qa_get": lambda a, p, w: {"qa": read_json(p / "exports" / "qa.json")}
    if (p / "exports" / "qa.json").is_file() else (_ for _ in ()).throw(
        CapabilityError("E_NOT_FOUND", "QA report not generated", "Run qa_run")),
    "lock_status": lambda a, p, w: {"lock": lock_status(p) or {}},

    "project_create": lambda a, p, w: {"project": read_json(
        (d := create_project(a["name"], w, aspect=a.get("aspect", "9:16"),
                             language=a.get("language", "auto"),
                             style=a.get("style", "zkr-bold-ar"),
                             safe_zone=a.get("safe_zone", "reels"))) / "project.json"),
        "path": str(d)},
    "project_patch": lambda a, p, w: _patch_project(a, p),
    "media_import": lambda a, p, w: _import(a, p),
    "probe": lambda a, p, w: {"probe": media.probe(p)},
    "plan_cut": lambda a, p, w: {"cut_plan": media.plan_cut(
        p, float(a.get("threshold_db", -32.0)), float(a.get("min_silence_s", 0.45)))},
    "extract_audio": lambda a, p, w: {"wav": str(media.extract_cut_audio(p))},
    "proxy": lambda a, p, w: {"proxy": str(media.make_proxy(p))},
    "transcribe": lambda a, p, w: {"transcript": asr.transcribe_project(
        p, a.get("engine", "faster-whisper"), a.get("model"), a.get("language"),
        a.get("initial_prompt"))},
    "captions_build": lambda a, p, w: {"captions": captions.build_captions(
        p, int(a.get("max_words", 7)), int(a.get("max_chars", 48)),
        float(a.get("max_gap_s", 0.55)))},
    "caption_add": lambda a, p, w: {"captions": captions.add_card(p, a["s"], a["e"], a["text"])},
    "caption_edit": lambda a, p, w: _caption_edit(a, p),
    "caption_delete": lambda a, p, w: {"captions": captions.drop(p, [a["card_id"]])},
    "caption_split": lambda a, p, w: {"captions": captions.split(p, a["card_id"],
                                                                 float(a.get("fraction", 0.5)))},
    "caption_merge": lambda a, p, w: {"captions": captions.merge(p, a["card_id"])},
    "captions_undo": lambda a, p, w: {"undone": captions.undo_captions(p)},
    "captions_redo": lambda a, p, w: {"redone": captions.redo_captions(p)},
    "style_set": lambda a, p, w: _style_set(a, p),
    "audio_master": lambda a, p, w: {"audio_report": audio.master_audio(p)},
    "preview_render": lambda a, p, w: {"preview": render.render_preview(p, samples=int(a.get("samples", 8)))},
    "render_final": lambda a, p, w: {"render": render.render_final(
        p, int(a.get("width", 1080)), int(a.get("height", 1920)), int(a.get("fps", 30)),
        a.get("preset", "veryfast"), int(a.get("crf", 23)))},
    "export_subtitles": lambda a, p, w: _export_subtitles(a, p),
    "qa_run": lambda a, p, w: {"qa": qa.verify_final(p)},
    "pipeline_run": lambda a, p, w: _pipeline(a, p),
    "lock_release": lambda a, p, w: {"released": release_lock(p, force=bool(a.get("force", True)))},

    # --- M5 creative video intelligence ---
    "styles_list": lambda a, p, w: _styles_list(),
    "presets_list": lambda a, p, w: _presets_list(p),
    "reframe_get": lambda a, p, w: {"reframe": read_json(p / "edit" / "reframe.json") if (p / "edit" / "reframe.json").is_file() else {}},
    "motion_get": lambda a, p, w: {"motion": __import__("zkr.m5.motion", fromlist=["load_motion"]).load_motion(p)},
    "style_apply": lambda a, p, w: _style_apply(a, p),
    "preset_create": lambda a, p, w: _preset_create(a, p),
    "preset_update": lambda a, p, w: _preset_update(a, p),
    "preset_duplicate": lambda a, p, w: _preset_duplicate(a, p),
    "preset_reset": lambda a, p, w: _preset_reset(a, p),
    "reframe_plan": lambda a, p, w: _reframe_plan(a, p),
    "reframe_override": lambda a, p, w: _reframe_override(a, p),
    "motion_set": lambda a, p, w: _motion_set(a, p),

    # --- M6 audio intelligence ---
    "denoise_presets": lambda a, p, w: _denoise_presets(),
    "tts_voices": lambda a, p, w: {"providers": __import__("zkr.m6.tts", fromlist=["tts_status"]).tts_status(),
                                   "darija_note": "No native Darija voice; Arabic MSA used best-effort with pronunciation dictionary."},
    "denoise_report_get": lambda a, p, w: {"report": read_json(p / "audio" / "denoise_report.json")}
    if (p / "audio" / "denoise_report.json").is_file() else {"report": {}},
    "tts_segments_get": lambda a, p, w: {"segments": _tts_segments(p)},
    "voice_profiles_list": lambda a, p, w: {"profiles": __import__("zkr.m6.voice_profiles", fromlist=["list_profiles"]).list_profiles(w),
                                            "cloning_synthesis_bundled": False},
    "denoise_apply": lambda a, p, w: _denoise_apply(a, p),
    "tts_generate": lambda a, p, w: _tts_generate(a, p),
    "tts_insert": lambda a, p, w: {"segments": __import__("zkr.m6.tts", fromlist=["insert_segment"]).insert_segment(
        p, a["segment_id"], float(a["start_s"]))["segments"]},
    "voice_profile_create": lambda a, p, w: _voice_profile_create(a, w),
    "voice_profile_rename": lambda a, p, w: _voice_profile_rename(a, w),
    "voice_profile_delete": lambda a, p, w: {"deleted": __import__("zkr.m6.voice_profiles", fromlist=["delete_profile"]).delete_profile(
        a["profile_id"], w)},
}


def _styles_list() -> dict:
    from .m5 import motion, styles
    return {"styles": [{"id": k, **v} for k, v in styles.STYLE_PRESETS.items()],
            "builtins": styles.STYLE_PRESETS, "motion_presets": motion.MOTION_PRESETS,
            "fonts": sorted(f.name for f in styles.FONTS_DIR.glob("*.ttf"))}


def _presets_list(pdir: Path) -> dict:
    from .m5 import styles
    store = read_json(pdir / "design" / "presets.json") if (pdir / "design" / "presets.json").is_file() else {}
    return {"presets": styles.list_presets(pdir),
            "active_style": store.get("active_style", read_json(pdir / "project.json")["style"])}


def _style_apply(a: dict, pdir: Path) -> dict:
    from .m5 import styles
    doc = validate_project(read_json(pdir / "project.json"))
    st = a["style"]
    if st not in styles.STYLE_PRESETS and st not in styles.STYLE_ALIASES and st not in styles._load_store(pdir)["presets"]:
        raise CapabilityError("E_SCHEMA", f"Unknown style: {st}")
    r = captions.set_style(pdir, st, a.get("safe_zone") or doc["safe_zone"], a.get("position"))
    doc["style"] = st
    if a.get("safe_zone"):
        doc["safe_zone"] = a["safe_zone"]
    validate_project(doc)
    write_json(pdir / "project.json", doc)
    return {"project": doc, "captions": r}


def _preset_create(a: dict, pdir: Path) -> dict:
    from .m5 import styles
    created = styles.create_preset(pdir, a["name"], a["base_style"], a.get("overrides", {}))
    return {"preset": {k: v for k, v in created.items() if k != "presets"}, "presets": created["presets"]}


def _preset_update(a: dict, pdir: Path) -> dict:
    from .m5 import styles
    out = styles.update_preset(pdir, a["preset_id"], a.get("overrides", {}))
    return {"preset": {k: v for k, v in out.items() if k != "presets"}, "presets": out["presets"]}


def _preset_duplicate(a: dict, pdir: Path) -> dict:
    from .m5 import styles
    out = styles.duplicate_preset(pdir, a["preset_id"], a["name"])
    return {"preset": {k: v for k, v in out.items() if k != "presets"}, "presets": out["presets"]}


def _preset_reset(a: dict, pdir: Path) -> dict:
    from .m5 import styles
    return styles.reset_preset(pdir, a.get("preset_id"))


def _reframe_plan(a: dict, pdir: Path) -> dict:
    from .m5 import reframe
    params = {k: v for k, v in a.items() if k != "project_id"}
    return {"reframe": reframe.plan_reframe(pdir, **params)}


def _reframe_override(a: dict, pdir: Path) -> dict:
    from .m5 import reframe
    f = pdir / "edit" / "reframe.json"
    if not f.is_file():
        raise CapabilityError("E_NOT_FOUND", "Run reframe_plan first")
    doc = read_json(f)
    kfs = doc.get("keyframes") or []
    if not kfs:
        raise CapabilityError("E_CONTRACT", "No reframe keyframes")
    nearest = min(kfs, key=lambda k: abs(float(k["t"]) - float(a["t"])))
    cw, ch = int(nearest["w"]), int(nearest["h"])
    src_w, src_h = int(doc["source"]["width"]), int(doc["source"]["height"])
    x = max(0.0, min(float(src_w - cw), float(a["x"])))
    y = max(0.0, min(float(src_h - ch), float(a["y"])))
    nearest.update({"x": round(x, 2), "y": round(y, 2), "manual": True})
    write_json(f, doc)
    return {"reframe": doc}


def _motion_set(a: dict, pdir: Path) -> dict:
    from .m5 import motion
    return {"motion": motion.set_motion(pdir, a["preset"], bool(a.get("reduced_motion", False)),
                                        a.get("entrance_ms"), a.get("exit_ms"))}


def _denoise_presets() -> dict:
    from .m6 import denoise
    return {"presets": denoise.PRESETS, "deepfilter_available": denoise.DF_BIN.is_file()}


def _tts_segments(pdir: Path) -> list[dict]:
    mf = pdir / "audio" / "tts_manifest.json"
    placed = {s["id"]: s.get("start_s") for s in (read_json(mf)["segments"] if mf.is_file() else [])}
    segs = []
    for f in sorted((pdir / "audio" / "tts").glob("*.json")):
        try:
            d = read_json(f)
            d["start_s"] = placed.get(d.get("id"))
            segs.append(d)
        except Exception:  # noqa: BLE001
            continue
    segs.sort(key=lambda s: s.get("created_at", 0))
    return segs


def _denoise_apply(a: dict, pdir: Path) -> dict:
    from .m6 import denoise
    return {"report": denoise.denoise(pdir, preset=a.get("preset", "balanced"),
                                      engine=a.get("engine", "ffmpeg"),
                                      makeup=bool(a.get("makeup", True)))}


def _tts_generate(a: dict, pdir: Path) -> dict:
    from .m6 import tts
    return {"segment": tts.synthesize(pdir, a["text"], a.get("language", "ar"),
                                      a.get("voice"), float(a.get("speed", 1.0)),
                                      a.get("provider"), a.get("segment_id"))}


def _voice_profile_create(a: dict, workspace) -> dict:
    from .m6 import voice_profiles
    return {"profile": voice_profiles.create_profile(
        a["name"], a["consent_confirmed"], a["consent_statement"], a["purpose"],
        a.get("provider", "local-owner-supplied"), a.get("model", "not-bundled"),
        a.get("licence", "owner-responsibility"), workspace)}


def _voice_profile_rename(a: dict, workspace) -> dict:
    from .m6 import voice_profiles
    return {"profile": voice_profiles.rename_profile(a["profile_id"], a["name"], workspace)}


def _patch_project(a: dict, pdir: Path) -> dict:
    from .project import utc_now
    doc = validate_project(read_json(pdir / "project.json"))
    for k in ("name", "language", "style", "safe_zone", "initial_prompt"):
        if k in a and a[k] is not None:
            doc[k] = a[k]
    doc["updated_at"] = utc_now()
    validate_project(doc)
    write_json(pdir / "project.json", doc)
    return {"project": doc}


def _caption_edit(a: dict, pdir: Path) -> dict:
    doc = captions._load(pdir)
    cur = next((c for c in doc["cards"] if c["id"] == a["card_id"]), None)
    if not cur:
        raise CapabilityError("E_NOT_FOUND", "Caption card not found", "Call captions_get")
    if "text" in a and ("s" in a or "e" in a):
        return {"captions": captions.update_card(pdir, a["card_id"], a["text"],
                                                 a.get("s", cur["s"]), a.get("e", cur["e"]))}
    if "text" in a:
        return {"captions": captions.edit_text(pdir, a["card_id"], a["text"])}
    return {"captions": captions.set_timing(pdir, a["card_id"],
                                            a.get("s", cur["s"]), a.get("e", cur["e"]))}


def _style_set(a: dict, pdir: Path) -> dict:
    doc = validate_project(read_json(pdir / "project.json"))
    st = a.get("style") or doc["style"]
    sz = a.get("safe_zone") or doc["safe_zone"]
    if st not in style.STYLES or sz not in style.SAFE_ZONES:
        raise CapabilityError("E_SCHEMA", "Unknown style or safe-zone preset")
    captions.set_style(pdir, st, sz, a.get("position"))
    doc["style"], doc["safe_zone"] = st, sz
    validate_project(doc)
    write_json(pdir / "project.json", doc)
    return {"captions": captions._load(pdir), "project": doc}


def _export_subtitles(a: dict, pdir: Path) -> dict:
    return {"srt": str(captions.export_srt(pdir)), "txt": str(captions.export_txt(pdir))}


def _pipeline(a: dict, pdir: Path) -> dict:
    media.probe(pdir)
    media.plan_cut(pdir)
    media.extract_cut_audio(pdir)
    asr.transcribe_project(pdir, a.get("engine", "faster-whisper"), a.get("model"), a.get("language"))
    captions.build_captions(pdir)
    audio.master_audio(pdir)
    render.render_final(pdir, int(a.get("width", 1080)), int(a.get("height", 1920)),
                        int(a.get("fps", 30)), a.get("preset", "veryfast"), int(a.get("crf", 23)))
    captions.export_srt(pdir)
    captions.export_txt(pdir)
    return {"qa": qa.verify_final(pdir),
            "exports": {n: (pdir / "exports" / n).is_file()
                        for n in ("final.mp4", "subtitles.srt", "transcript.txt", "qa.json")}}


def run_capability(capability_id: str, args: dict, workspace: str | Path | None = None,
                   owner: str = "zkr", permission: str = "write") -> dict:
    """Validate permission/schema and execute one handler under the project lock."""
    validate_manifest()
    cap = CAPABILITIES.get(capability_id)
    if not cap:
        raise CapabilityError("E_SCHEMA", f"Unknown capability: {capability_id}")
    if cap["permission"] == "write" and permission != "write":
        raise CapabilityError("E_PERMISSION", f"Capability '{capability_id}' requires write permission",
                              "Set ZKR_MCP_PERMISSIONS=write on the MCP server process")
    try:
        validate_input(capability_id, args)
    except Exception as exc:  # noqa: BLE001
        raise CapabilityError("E_SCHEMA", str(exc)[:400], "Check the capability input_schema") from exc

    pdir = project_dir(workspace, args["project_id"]) if "project_id" in args else None
    mode = "read" if cap["permission"] == "read" else "write"
    ttl = LOCK_TTL_READ_S if mode == "read" else LOCK_TTL_WRITE_S
    try:
        # Readers use atomic JSON writes (write_json) and never hold an exclusive lock,
        # so UI polling cannot block a writer. Writers serialize through the exclusive lock.
        if pdir and mode == "write":
            with project_lock(pdir, owner=owner, mode="write", operation=capability_id, ttl_s=ttl):
                result = HANDLERS[capability_id](args, pdir, workspace)
        else:
            result = HANDLERS[capability_id](args, pdir, workspace)
    except CapabilityError:
        raise
    except ProjectLockedError as exc:
        raise CapabilityError("E_LOCKED", str(exc), "Wait or run 'zkr lock status <project>'",
                              exc.info) from exc
    except FileNotFoundError as exc:
        raise CapabilityError("E_NOT_FOUND", str(exc), "Run prerequisite stages first") from exc
    except (ValueError, KeyError) as exc:
        raise CapabilityError("E_CONTRACT", str(exc)[:400], "Check project contracts/inputs") from exc
    except Exception as exc:  # noqa: BLE001
        raise CapabilityError("E_INTERNAL", str(exc)[:400], "Check local diagnostics") from exc
    try:
        validate_output(capability_id, result)
    except Exception as exc:  # noqa: BLE001
        raise CapabilityError("E_INTERNAL", f"output schema violation: {str(exc)[:300]}") from exc
    return result


def invoke(capability_id: str, args: dict, workspace: str | Path | None = None,
           owner: str = "zkr", permission: str = "write") -> dict:
    """Full capability invocation with job ownership for job resources."""
    cap = CAPABILITIES.get(capability_id)
    if not cap:
        raise CapabilityError("E_SCHEMA", f"Unknown capability: {capability_id}")
    if cap["permission"] == "write" and permission != "write":
        raise CapabilityError("E_PERMISSION", f"Capability '{capability_id}' requires write permission",
                              "Set ZKR_MCP_PERMISSIONS=write on the MCP server process")
    try:
        validate_input(capability_id, args)
    except Exception as exc:  # noqa: BLE001
        raise CapabilityError("E_SCHEMA", str(exc)[:400], "Check the capability input_schema") from exc
    pdir = project_dir(workspace, args["project_id"]) if "project_id" in args else None
    job_id = None
    if pdir and cap["resource"] == "job":
        import uuid
        job_id = uuid.uuid4().hex[:10]
        start_owned_job(pdir, job_id, owner, capability_id)
    try:
        result = run_capability(capability_id, args, workspace, owner, permission)
    except Exception:
        if job_id:
            finish_job(pdir, job_id, "failed")
        raise
    if job_id:
        finish_job(pdir, job_id, "done")
    return {"ok": True, "capability": capability_id, "result": result, "job_id": job_id}
