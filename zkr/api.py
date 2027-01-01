"""Local-only FastAPI service for ZKR Studio (M3/M4).

All business logic is delegated to zkr.services so CLI, API and MCP share one contract.
Binds to 127.0.0.1 only, requires a per-session bearer token, validates every path,
and runs long operations in a single-worker background executor.
"""
from __future__ import annotations

import contextlib
import re
import secrets
import subprocess
import threading
import time
import uuid
from pathlib import Path
from typing import Callable

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import services, style
from .capabilities import CAPABILITY_MANIFEST, CAPABILITIES
from .jobs import finish_job, start_owned_job, write_job
from .project import project_lock, workspace_root

UI_DIR = Path(__file__).resolve().parent / "ui"
SAFE_ID = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
ALLOWED_MEDIA = services.ALLOWED_MEDIA
MAX_UPLOAD_BYTES = services.MAX_IMPORT_BYTES
# M3 route names kept as aliases for UI/CLI compatibility; all dispatch to M4 capability ids.
JOB_ALIASES = {
    "plan-cut": "plan_cut", "extract-audio": "extract_audio",
    "audio-master": "audio_master", "preview": "preview_render",
    "render-final": "render_final", "export": "export_subtitles",
    "qa": "qa_run", "pipe": "pipeline_run", "reframe-plan": "reframe_plan",
    "denoise": "denoise_apply", "tts": "tts_generate",
}
OPERATIONS = {k for k, c in CAPABILITIES.items() if c["resource"] == "job"} | set(JOB_ALIASES)


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    aspect: str = "9:16"
    language: str = "auto"
    style: str = "zkr-bold-ar"
    safe_zone: str = "reels"


class ProjectPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    language: str | None = None
    style: str | None = None
    safe_zone: str | None = None
    initial_prompt: str | None = None


class JobRequest(BaseModel):
    params: dict = Field(default_factory=dict)


class CaptionCreate(BaseModel):
    s: float
    e: float
    text: str = Field(min_length=1, max_length=2000)


class CaptionPatch(BaseModel):
    text: str | None = Field(default=None, min_length=1, max_length=2000)
    s: float | None = None
    e: float | None = None


class StylePatch(BaseModel):
    style: str | None = None
    safe_zone: str | None = None
    position: dict | None = None


class JobManager:
    def __init__(self):
        self._executor = concurrent.futures.ThreadPoolExecutor(max_workers=1, thread_name_prefix="zkr-job")
        self._lock = threading.Lock()
        self._jobs: dict[str, dict] = {}

    def submit(self, operation: str, project_id: str, fn: Callable[[Callable], dict]) -> dict:
        if self._executor is None or getattr(self._executor, "_shutdown", False):
            self._executor = concurrent.futures.ThreadPoolExecutor(max_workers=1, thread_name_prefix="zkr-job")
        jid = uuid.uuid4().hex[:10]
        with self._lock:
            self._jobs[jid] = {"id": jid, "operation": operation, "project_id": project_id,
                               "status": "queued", "stage": "queued", "percent": 0,
                               "result": None, "error": None, "created_at": time.time()}
        self._executor.submit(self._run, jid, fn)
        return self._jobs[jid]

    def _run(self, jid: str, fn: Callable[[Callable], dict]) -> None:
        def progress(stage: str, percent: int):
            with self._lock:
                self._jobs[jid].update({"status": "running", "stage": stage,
                                        "percent": max(0, min(100, int(percent)))})
        try:
            progress("starting", 2)
            result = fn(progress)
            with self._lock:
                self._jobs[jid].update({"status": "done", "stage": "done",
                                        "percent": 100, "result": result})
        except Exception as exc:  # noqa: BLE001
            with self._lock:
                self._jobs[jid].update({"status": "failed", "stage": "failed",
                                        "error": str(exc)[:1200]})

    def get(self, jid: str) -> dict | None:
        with self._lock:
            return dict(self._jobs.get(jid) or {})

    def recent(self, project_id: str, limit: int = 10) -> list[dict]:
        with self._lock:
            return [dict(j) for j in list(self._jobs.values())[::-1]
                    if j["project_id"] == project_id][:limit]

    def shutdown(self) -> None:
        if self._executor is not None:
            self._executor.shutdown(wait=False, cancel_futures=True)
            self._executor = None


import concurrent.futures  # noqa: E402  (used by JobManager above)


def create_app(session_token: str | None = None, workspace: str | Path | None = None) -> FastAPI:
    @contextlib.asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        app.state.jobs.shutdown()

    app = FastAPI(title="ZKR Studio Local API", docs_url=None, redoc_url=None,
                  openapi_url=None, lifespan=lifespan)
    app.state.token = session_token or secrets.token_urlsafe(24)
    app.state.workspace = workspace
    app.state.jobs = JobManager()

    @app.middleware("http")
    async def guard(request: Request, call_next):
        if request.url.path.startswith("/api/"):
            auth = request.headers.get("authorization", "")
            if (not auth and request.method == "GET"
                    and any(x in request.url.path for x in ("/media/proxy.mp4", "/preview/contact.jpg", "/exports/", "/audio/"))):
                q = request.query_params.get("session", "")
                auth = "Bearer " + q if q else ""
            expected = "Bearer " + app.state.token
            if not secrets.compare_digest(auth, expected):
                return JSONResponse({"detail": "Unauthorized"}, status_code=401)
            origin = request.headers.get("origin")
            if origin and origin != f"http://127.0.0.1:{request.url.port}":
                return JSONResponse({"detail": "Forbidden origin"}, status_code=403)
            if request.headers.get("content-length"):
                try:
                    if int(request.headers["content-length"]) > MAX_UPLOAD_BYTES + (1 << 20):
                        return JSONResponse({"detail": "Payload too large"}, status_code=413)
                except ValueError:
                    return JSONResponse({"detail": "Invalid content length"}, status_code=400)
            response = await call_next(request)
            response.headers["Cache-Control"] = "no-store"
            return response
        return await call_next(request)

    def cap(capability_id: str, args: dict | None = None) -> dict:
        try:
            return services.run_capability(capability_id, args or {}, workspace, owner="zkr-api")
        except services.CapabilityError as exc:
            if exc.code in ("E_LOCKED", "E_JOB_ACTIVE"):
                import sys
                print("ZKR_LOCK_CONFLICT:", exc.to_dict(), file=sys.stderr, flush=True)
            status = {"E_SCHEMA": 400, "E_PERMISSION": 403, "E_NOT_FOUND": 404,
                      "E_PATH": 400, "E_CONTRACT": 400, "E_LOCKED": 409,
                      "E_JOB_ACTIVE": 409, "E_MEDIA": 422}.get(exc.code, 500)
            raise HTTPException(status, exc.message) from exc

    def pdir_of(project_id: str) -> Path:
        try:
            return services.project_dir(workspace, project_id)
        except services.CapabilityError as exc:
            raise HTTPException(404 if exc.code == "E_NOT_FOUND" else 400, exc.message) from exc

    def _safe_export(project_id: str, name: str) -> Path:
        if name not in {"final.mp4", "subtitles.srt", "transcript.txt", "qa.json"}:
            raise HTTPException(400, "Export not allowed")
        p = pdir_of(project_id) / "exports" / name
        if not p.is_file():
            raise HTTPException(404, "Export not generated yet")
        return p

    @app.get("/api/health")
    def health():
        return cap("health")

    @app.get("/api/manifest")
    def manifest():
        return CAPABILITY_MANIFEST

    @app.get("/api/capabilities")
    def capabilities():
        return {"tokens": style.TOKENS, "styles": style.STYLES,
                "safe_zones": style.SAFE_ZONES, "operations": sorted(OPERATIONS),
                "languages": ["auto", "ar", "fr", "en", "ary"],
                "fonts": sorted(p.name for p in style.FONTS_DIR.glob("*.ttf")),
                "manifest_version": CAPABILITY_MANIFEST["manifest_version"]}

    @app.get("/api/projects")
    def projects():
        return cap("projects_list")

    @app.post("/api/projects", status_code=201)
    def create(body: ProjectCreate):
        return cap("project_create", body.model_dump())

    @app.get("/api/projects/{project_id}")
    def get_project(project_id: str):
        return cap("project_get", {"project_id": project_id})

    @app.patch("/api/projects/{project_id}")
    def patch_project(project_id: str, body: ProjectPatch):
        return cap("project_patch", {"project_id": project_id, **body.model_dump(exclude_none=True)})

    @app.post("/api/projects/{project_id}/import")
    async def import_media(project_id: str, file: UploadFile = File(...)):
        pdir = pdir_of(project_id)
        name = Path(file.filename or "").name
        if Path(name).suffix.lower() not in ALLOWED_MEDIA:
            raise HTTPException(400, "Unsupported media extension")
        clean = re.sub(r"[^a-zA-Z0-9._-]", "_", name)[:120]
        dst = pdir / "source" / clean
        dst.parent.mkdir(parents=True, exist_ok=True)
        size = 0
        with dst.open("wb") as out:
            while True:
                chunk = await file.read(1 << 20)
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    dst.unlink(missing_ok=True)
                    raise HTTPException(413, "Upload exceeds 500 MB limit")
                out.write(chunk)
        if size == 0:
            dst.unlink(missing_ok=True)
            raise HTTPException(400, "Empty upload")
        try:
            return cap("media_import", {"project_id": project_id, "path": str(dst.resolve())})
        except HTTPException:
            dst.unlink(missing_ok=True)
            raise

    @app.get("/api/projects/{project_id}/state")
    def project_state(project_id: str):
        return cap("project_state", {"project_id": project_id})["state"]

    @app.post("/api/projects/{project_id}/jobs/{operation}")
    def start_job(project_id: str, operation: str, body: JobRequest):
        if operation not in OPERATIONS:
            raise HTTPException(400, f"Unknown operation: {operation}")
        capability_id = JOB_ALIASES.get(operation, operation)
        pdir = pdir_of(project_id)
        params = {"project_id": project_id, **body.params}

        def make_fn(prog: Callable):
            jid = uuid.uuid4().hex[:10]
            try:
                start_owned_job(pdir, jid, "zkr-api", capability_id)
                prog(capability_id, 10)
                result = services.run_capability(capability_id, params, workspace, owner="zkr-api")
                finish_job(pdir, jid, "done")
                prog("done", 100)
                return result
            except Exception as exc:
                finish_job(pdir, jid, "failed", str(exc)[:600])
                raise

        return JSONResponse(app.state.jobs.submit(operation, project_id, make_fn), status_code=202)

    @app.get("/api/jobs/{job_id}")
    def job_status(job_id: str):
        j = app.state.jobs.get(job_id)
        if not j:
            raise HTTPException(404, "Job not found")
        return j

    @app.get("/api/projects/{project_id}/captions")
    def get_captions(project_id: str):
        return cap("captions_get", {"project_id": project_id})["captions"]

    @app.post("/api/projects/{project_id}/captions", status_code=201)
    def add_caption(project_id: str, body: CaptionCreate):
        return cap("caption_add", {"project_id": project_id, **body.model_dump()})["captions"]

    @app.patch("/api/projects/{project_id}/captions/{card_id}")
    def patch_caption(project_id: str, card_id: str, body: CaptionPatch):
        args = {"project_id": project_id, "card_id": card_id, **body.model_dump(exclude_none=True)}
        return cap("caption_edit", args)["captions"]

    @app.delete("/api/projects/{project_id}/captions/{card_id}")
    def delete_caption(project_id: str, card_id: str):
        return cap("caption_delete", {"project_id": project_id, "card_id": card_id})["captions"]

    @app.post("/api/projects/{project_id}/captions/{card_id}/split")
    def split_caption(project_id: str, card_id: str, fraction: float = 0.5):
        return cap("caption_split", {"project_id": project_id, "card_id": card_id,
                                     "fraction": fraction})["captions"]

    @app.post("/api/projects/{project_id}/captions/{card_id}/merge")
    def merge_caption(project_id: str, card_id: str):
        return cap("caption_merge", {"project_id": project_id, "card_id": card_id})["captions"]

    @app.post("/api/projects/{project_id}/captions/undo")
    def undo_caption(project_id: str):
        return cap("captions_undo", {"project_id": project_id})

    @app.post("/api/projects/{project_id}/captions/redo")
    def redo_caption(project_id: str):
        return cap("captions_redo", {"project_id": project_id})

    @app.patch("/api/projects/{project_id}/style")
    def patch_style(project_id: str, body: StylePatch):
        return cap("style_apply", {"project_id": project_id, **body.model_dump(exclude_none=True)})

    # --- M5 creative workspaces (all delegate to the unified service layer) ---
    @app.get("/api/styles")
    def styles_info():
        return cap("styles_list")

    @app.get("/api/projects/{project_id}/presets")
    def presets_list(project_id: str):
        return cap("presets_list", {"project_id": project_id})

    @app.post("/api/projects/{project_id}/presets", status_code=201)
    def preset_create(project_id: str, body: dict):
        return cap("preset_create", {"project_id": project_id, **body})

    @app.patch("/api/projects/{project_id}/presets/{preset_id}")
    def preset_update(project_id: str, preset_id: str, body: dict):
        return cap("preset_update", {"project_id": project_id, "preset_id": preset_id, **body})

    @app.post("/api/projects/{project_id}/presets/{preset_id}/duplicate")
    def preset_duplicate(project_id: str, preset_id: str, body: dict):
        return cap("preset_duplicate", {"project_id": project_id, "preset_id": preset_id,
                                        "name": body.get("name", "Copy")})

    @app.post("/api/projects/{project_id}/presets/reset")
    def preset_reset(project_id: str, body: dict | None = None):
        args = {"project_id": project_id}
        if body and body.get("preset_id"):
            args["preset_id"] = body["preset_id"]
        return cap("preset_reset", args)

    @app.get("/api/projects/{project_id}/reframe")
    def reframe_get(project_id: str):
        return cap("reframe_get", {"project_id": project_id})

    @app.post("/api/projects/{project_id}/reframe/override")
    def reframe_override(project_id: str, body: dict):
        return cap("reframe_override", {"project_id": project_id, **body})

    @app.get("/api/projects/{project_id}/motion")
    def motion_get(project_id: str):
        return cap("motion_get", {"project_id": project_id})

    @app.patch("/api/projects/{project_id}/motion")
    def motion_set(project_id: str, body: dict):
        return cap("motion_set", {"project_id": project_id, **body})

    # --- M6 audio intelligence (all delegate to the unified service layer) ---
    @app.get("/api/audio/denoise-presets")
    def denoise_presets():
        return cap("denoise_presets")

    @app.get("/api/audio/tts-voices")
    def tts_voices():
        return cap("tts_voices")

    @app.get("/api/projects/{project_id}/denoise-report")
    def denoise_report(project_id: str):
        return cap("denoise_report_get", {"project_id": project_id})

    @app.get("/api/projects/{project_id}/tts/segments")
    def tts_segments(project_id: str):
        return cap("tts_segments_get", {"project_id": project_id})

    @app.post("/api/projects/{project_id}/tts/insert")
    def tts_insert(project_id: str, body: dict):
        return cap("tts_insert", {"project_id": project_id, **body})

    @app.get("/api/projects/{project_id}/audio/{filename}")
    def project_audio(project_id: str, filename: str):
        pdir = pdir_of(project_id)
        if not re.match(r"^[a-zA-Z0-9_\-]+\.wav$", filename):
            raise HTTPException(400, "Invalid audio filename")
        p = (pdir / "audio" / filename).resolve()
        if p.parent != (pdir / "audio").resolve():
            raise HTTPException(400, "Audio path outside project")
        if not p.is_file():
            raise HTTPException(404, "Audio not generated yet")
        return FileResponse(p, media_type="audio/wav")

    @app.get("/api/projects/{project_id}/audio/tts/{filename}")
    def project_tts_audio(project_id: str, filename: str):
        pdir = pdir_of(project_id)
        if not re.match(r"^[a-zA-Z0-9_\-]+\.wav$", filename):
            raise HTTPException(400, "Invalid audio filename")
        p = (pdir / "audio" / "tts" / filename).resolve()
        if p.parent != (pdir / "audio" / "tts").resolve() or not p.is_file():
            raise HTTPException(404, "TTS segment not found")
        return FileResponse(p, media_type="audio/wav")

    @app.get("/api/voice-profiles")
    def voice_profiles_list():
        return cap("voice_profiles_list")

    @app.post("/api/voice-profiles", status_code=201)
    def voice_profile_create(body: dict):
        return cap("voice_profile_create", body)

    @app.patch("/api/voice-profiles/{profile_id}")
    def voice_profile_rename(profile_id: str, body: dict):
        return cap("voice_profile_rename", {"profile_id": profile_id, **body})

    @app.delete("/api/voice-profiles/{profile_id}")
    def voice_profile_delete(profile_id: str):
        return cap("voice_profile_delete", {"profile_id": profile_id})

    @app.get("/api/projects/{project_id}/media/proxy.mp4")
    def proxy_video(project_id: str):
        p = pdir_of(project_id) / "cache" / "proxy.mp4"
        if not p.is_file():
            raise HTTPException(404, "Proxy not built yet")
        return FileResponse(p, media_type="video/mp4")

    @app.get("/api/projects/{project_id}/preview/contact.jpg")
    def contact_sheet(project_id: str):
        p = pdir_of(project_id) / "render" / "preview" / "contact.jpg"
        if not p.is_file():
            raise HTTPException(404, "Preview not rendered yet")
        return FileResponse(p, media_type="image/jpeg")

    @app.post("/api/projects/{project_id}/preview-frame")
    def preview_frame(project_id: str, t: float = 0.0, width: int = 360, height: int = 640):
        pdir = pdir_of(project_id)
        if not (pdir / "audio" / "master.wav").is_file():
            raise HTTPException(404, "Run audio mastering first")
        from .captions import _load as load_captions
        cap_doc = load_captions(pdir)
        scene = pdir / "render" / "preview_frame.html"
        from .m5 import motion as m5_motion, styles as m5_styles
        scene.write_text(style.scene_html(cap_doc["cards"], cap_doc["style"], cap_doc["safe_zone"],
                                          transparent=False, position=cap_doc.get("position"),
                                          style_config=m5_styles.resolve_project_style(pdir),
                                          motion_config=m5_motion.load_motion(pdir)), encoding="utf-8")
        out = pdir / "render" / "preview" / "frame"
        out.mkdir(parents=True, exist_ok=True)
        for f in out.glob("*.jpg"):
            f.unlink()
        cmd = ["node", str(services.render.COMPOSITOR), "--scene", str(scene),
               "--fonts", str(style.FONTS_DIR), "--out", str(out),
               "--width", str(max(180, min(720, width))),
               "--height", str(max(320, min(1280, height))),
               "--fps", "1", "--duration", "1", "--times", f"{max(0.0, float(t)):.3f}"]
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if res.returncode != 0:
            raise HTTPException(500, f"Preview frame failed: {res.stderr[-400:]}")
        return FileResponse(sorted(out.glob("*.jpg"))[0], media_type="image/jpeg")

    @app.get("/api/projects/{project_id}/exports/{filename}")
    def get_export(project_id: str, filename: str):
        return FileResponse(_safe_export(project_id, filename))

    @app.api_route("/api/{rest:path}", methods=["GET", "POST", "PATCH", "DELETE", "PUT"])
    def api_not_found(rest: str):
        raise HTTPException(404, "Not Found")

    app.mount("/fonts", StaticFiles(directory=str(style.FONTS_DIR)), name="fonts")
    if UI_DIR.is_dir():
        app.mount("/", StaticFiles(directory=str(UI_DIR), html=True), name="ui")
    return app
