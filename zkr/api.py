"""Local-only FastAPI service for the ZKR Studio desktop application (ADR-007).

Binds to 127.0.0.1 only, requires a per-session bearer token, validates every path,
and runs long operations in a single-worker background executor.
"""
from __future__ import annotations

import concurrent.futures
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
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import asr, audio, captions, media, qa, render, style
from .contracts import SCHEMA_VERSION, validate_captions, validate_project
from .project import (append_provenance, create_project, list_projects, open_project,
                      project_lock, read_json, set_status, sha256_file, utc_now,
                      workspace_root, write_json)

UI_DIR = Path(__file__).resolve().parent / "ui"
SAFE_ID = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
ALLOWED_MEDIA = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v",
                 ".wav", ".mp3", ".m4a", ".flac", ".ogg"}
MAX_UPLOAD_BYTES = 500 * 1024 * 1024
OPERATIONS = {"probe", "plan-cut", "extract-audio", "proxy", "asr", "captions",
              "audio-master", "preview", "render-final", "export", "qa", "pipe"}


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
        self._executor.shutdown(wait=False, cancel_futures=True)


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
            # Browser media elements and download links cannot set an Authorization header;
            # allow the session token as a query parameter on read-only asset GETs only.
            if (not auth and request.method == "GET"
                    and any(x in request.url.path for x in ("/media/proxy.mp4", "/preview/contact.jpg", "/exports/"))):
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

    def pdir_of(project_id: str) -> Path:
        if not SAFE_ID.match(project_id):
            raise HTTPException(400, "Invalid project id")
        root = workspace_root(app.state.workspace)
        p = (root / project_id).resolve()
        if p.parent != root or not (p / "project.json").is_file():
            raise HTTPException(404, "Project not found")
        return open_project(p)

    def _safe_export(project_id: str, name: str) -> Path:
        if name not in {"final.mp4", "subtitles.srt", "transcript.txt", "qa.json"}:
            raise HTTPException(400, "Export not allowed")
        p = pdir_of(project_id) / "exports" / name
        if not p.is_file():
            raise HTTPException(404, "Export not generated yet")
        return p

    @app.get("/api/health")
    def health():
        return {"status": "ok", "offline": True, "workspace": str(workspace_root(app.state.workspace))}

    @app.get("/api/capabilities")
    def capabilities():
        return {"tokens": style.TOKENS, "styles": style.STYLES,
                "safe_zones": style.SAFE_ZONES, "operations": sorted(OPERATIONS),
                "languages": ["auto", "ar", "fr", "en", "ary"],
                "fonts": sorted(p.name for p in style.FONTS_DIR.glob("*.ttf"))}

    @app.get("/api/projects")
    def projects():
        return {"projects": list_projects(app.state.workspace)}

    @app.post("/api/projects", status_code=201)
    def create(body: ProjectCreate):
        try:
            p = create_project(body.name, app.state.workspace, aspect=body.aspect,
                               language=body.language, style=body.style, safe_zone=body.safe_zone)
        except ValueError as exc:
            raise HTTPException(400, str(exc))
        return {"project": read_json(p / "project.json"), "path": str(p)}

    @app.get("/api/projects/{project_id}")
    def get_project(project_id: str):
        p = pdir_of(project_id)
        return {"project": read_json(p / "project.json")}

    @app.patch("/api/projects/{project_id}")
    def patch_project(project_id: str, body: ProjectPatch):
        p = pdir_of(project_id)
        with project_lock(p, "zkr-api"):
            doc = validate_project(read_json(p / "project.json"))
            if body.name is not None:
                doc["name"] = body.name
            if body.language is not None:
                if body.language not in {"auto", "ar", "fr", "en", "ary"}:
                    raise HTTPException(400, "Unsupported language")
                doc["language"] = body.language
            if body.style is not None:
                if body.style not in style.STYLES:
                    raise HTTPException(400, "Unknown style")
                doc["style"] = body.style
            if body.safe_zone is not None:
                if body.safe_zone not in style.SAFE_ZONES:
                    raise HTTPException(400, "Unknown safe zone")
                doc["safe_zone"] = body.safe_zone
            if body.initial_prompt is not None:
                doc["initial_prompt"] = body.initial_prompt[:1000]
            doc["updated_at"] = utc_now()
            validate_project(doc)
            write_json(p / "project.json", doc)
            append_provenance(p, {"stage": "project.patch", "result": "ok",
                                  "inputs": body.model_dump(exclude_none=True), "outputs": ["project.json"]})
        return {"project": doc}

    @app.post("/api/projects/{project_id}/import")
    async def import_media(project_id: str, file: UploadFile = File(...)):
        p = pdir_of(project_id)
        name = Path(file.filename or "").name
        ext = Path(name).suffix.lower()
        if ext not in ALLOWED_MEDIA:
            raise HTTPException(400, f"Unsupported media extension: {ext}")
        clean = re.sub(r"[^a-zA-Z0-9._-]", "_", name)[:120]
        dst_dir = p / "source"
        dst_dir.mkdir(parents=True, exist_ok=True)
        dst = dst_dir / clean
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
        with project_lock(p, "zkr-api"):
            doc = {"schemaVersion": SCHEMA_VERSION, "path": str(dst), "name": clean,
                   "size_bytes": size, "sha256": sha256_file(dst)}
            write_json(p / "source.json", doc)
            set_status(p, "imported")
            append_provenance(p, {"stage": "source.import", "result": "ok",
                                  "inputs": {"sha256": doc["sha256"], "bytes": size},
                                  "outputs": ["source.json"]})
        return {"source": doc}

    @app.get("/api/projects/{project_id}/state")
    def project_state(project_id: str):
        p = pdir_of(project_id)
        def load(rel: str):
            f = p / rel
            return read_json(f) if f.is_file() else None
        captions_doc = load("edit/captions.json")
        tr = load("analysis/transcript.json")
        plan = load("analysis/cut-plan.json")
        hist = p / "edit" / "history"
        def has_stack(key: str) -> bool:
            f = hist / key
            return f.is_file() and bool(json_load(f))
        return {
            "project": load("project.json"),
            "source": load("source.json"),
            "probe": load("analysis/probe.json"),
            "cut_plan": plan,
            "transcript": ({"engine": tr["engine"], "model": tr["model"], "language": tr["language"],
                            "word_timestamps": tr["word_timestamps"], "segments": len(tr["segments"]),
                            "words": len(tr["words"])} if tr else None),
            "captions": captions_doc,
            "audio_report": load("audio/report.json"),
            "qa": load("exports/qa.json"),
            "preview_exists": (p / "render" / "preview" / "contact.jpg").is_file(),
            "exports": {n: (p / "exports" / n).is_file()
                        for n in ("final.mp4", "subtitles.srt", "transcript.txt", "qa.json")},
            "jobs": app.state.jobs.recent(project_id),
            "history": {"can_undo": has_stack("edit_captions.json"),
                        "can_redo": has_stack("edit_captions.redo.json")},
            "timeline": {"kept": plan["kept"] if plan else [],
                         "cut_duration_s": plan["kept_total_s"] if plan else None},
        }

    @app.post("/api/projects/{project_id}/jobs/{operation}")
    def start_job(project_id: str, operation: str, body: JobRequest):
        if operation not in OPERATIONS:
            raise HTTPException(400, f"Unknown operation: {operation}")
        p = pdir_of(project_id)
        params = body.params

        def make_fn(prog: Callable):
            with project_lock(p, "zkr-api-job"):
                steps: list[tuple[str, Callable]] = []
                if operation == "probe":
                    steps = [("Probing media", lambda: media.probe(p))]
                elif operation == "plan-cut":
                    steps = [("Detecting silence", lambda: media.plan_cut(
                        p, float(params.get("threshold_db", -32.0)),
                        float(params.get("min_silence_s", 0.45))))]
                elif operation == "extract-audio":
                    steps = [("Extracting cut audio", lambda: str(media.extract_cut_audio(p)))]
                elif operation == "proxy":
                    steps = [("Building proxy", lambda: str(media.make_proxy(p)))]
                elif operation == "asr":
                    steps = [("Transcribing offline", lambda: asr.transcribe_project(
                        p, params.get("engine", "faster-whisper"), params.get("model"),
                        params.get("language"), params.get("initial_prompt")))]
                elif operation == "captions":
                    steps = [("Building captions", lambda: captions.build_captions(p))]
                elif operation == "audio-master":
                    steps = [("Mastering audio", lambda: audio.master_audio(p))]
                elif operation == "preview":
                    steps = [("Rendering preview", lambda: render.render_preview(p, samples=int(params.get("samples", 8))))]
                elif operation == "render-final":
                    steps = [("Rendering final", lambda: render.render_final(
                        p, int(params.get("width", 1080)), int(params.get("height", 1920)),
                        int(params.get("fps", 30)), params.get("preset", "veryfast"),
                        int(params.get("crf", 23))))]
                elif operation == "export":
                    steps = [("Exporting SRT/TXT", lambda: (captions.export_srt(p), captions.export_txt(p))),
                             ("Verifying output", lambda: qa.verify_final(p))]
                elif operation == "qa":
                    steps = [("Quality checks", lambda: qa.verify_final(p))]
                elif operation == "pipe":
                    steps = [
                        ("Probing media", lambda: media.probe(p)),
                        ("Detecting silence", lambda: media.plan_cut(p)),
                        ("Extracting audio", lambda: media.extract_cut_audio(p)),
                        ("Transcribing offline", lambda: asr.transcribe_project(
                            p, params.get("engine", "faster-whisper"), params.get("model"),
                            params.get("language"), params.get("initial_prompt"))),
                        ("Building captions", lambda: captions.build_captions(p)),
                        ("Mastering audio", lambda: audio.master_audio(p)),
                        ("Rendering final", lambda: render.render_final(
                            p, int(params.get("width", 1080)), int(params.get("height", 1920)),
                            int(params.get("fps", 30)), params.get("preset", "veryfast"),
                            int(params.get("crf", 23)))),
                        ("Exporting subtitles", lambda: (captions.export_srt(p), captions.export_txt(p))),
                        ("Quality checks", lambda: qa.verify_final(p)),
                    ]
                out = {}
                for i, (label, fn_step) in enumerate(steps):
                    prog(label, int(5 + 90 * i / max(1, len(steps))))
                    out[label] = fn_step()
                return {"operation": operation, "steps": list(out.keys()), "ok": True}

        return JSONResponse(app.state.jobs.submit(operation, project_id, make_fn), status_code=202)

    @app.get("/api/jobs/{job_id}")
    def job_status(job_id: str):
        j = app.state.jobs.get(job_id)
        if not j:
            raise HTTPException(404, "Job not found")
        return j

    @app.get("/api/projects/{project_id}/captions")
    def get_captions(project_id: str):
        p = pdir_of(project_id)
        f = p / "edit" / "captions.json"
        if not f.is_file():
            raise HTTPException(404, "Captions not generated yet")
        return validate_captions(read_json(f))

    @app.post("/api/projects/{project_id}/captions", status_code=201)
    def add_caption(project_id: str, body: CaptionCreate):
        p = pdir_of(project_id)
        with project_lock(p, "zkr-api"):
            try:
                return captions.add_card(p, body.s, body.e, body.text)
            except (ValueError, KeyError) as exc:
                raise HTTPException(400, str(exc))

    @app.patch("/api/projects/{project_id}/captions/{card_id}")
    def patch_caption(project_id: str, card_id: str, body: CaptionPatch):
        p = pdir_of(project_id)
        with project_lock(p, "zkr-api"):
            try:
                doc = captions._load(p)
                cur = next((x for x in doc["cards"] if x["id"] == card_id), None)
                if not cur:
                    raise HTTPException(404, "Card not found")
                if body.text is not None and (body.s is not None or body.e is not None):
                    captions.update_card(p, card_id, body.text,
                                         body.s if body.s is not None else cur["s"],
                                         body.e if body.e is not None else cur["e"])
                else:
                    if body.text is not None:
                        captions.edit_text(p, card_id, body.text)
                    if body.s is not None or body.e is not None:
                        captions.set_timing(p, card_id,
                                            body.s if body.s is not None else cur["s"],
                                            body.e if body.e is not None else cur["e"])
                return captions._load(p)
            except (ValueError, KeyError) as exc:
                raise HTTPException(400, str(exc))

    @app.delete("/api/projects/{project_id}/captions/{card_id}")
    def delete_caption(project_id: str, card_id: str):
        p = pdir_of(project_id)
        with project_lock(p, "zkr-api"):
            try:
                return captions.drop(p, [card_id])
            except (ValueError, KeyError) as exc:
                raise HTTPException(400, str(exc))

    @app.post("/api/projects/{project_id}/captions/{card_id}/split")
    def split_caption(project_id: str, card_id: str, fraction: float = 0.5):
        p = pdir_of(project_id)
        with project_lock(p, "zkr-api"):
            try:
                return captions.split(p, card_id, fraction)
            except (ValueError, KeyError) as exc:
                raise HTTPException(400, str(exc))

    @app.post("/api/projects/{project_id}/captions/{card_id}/merge")
    def merge_caption(project_id: str, card_id: str):
        p = pdir_of(project_id)
        with project_lock(p, "zkr-api"):
            try:
                return captions.merge(p, card_id)
            except (ValueError, KeyError) as exc:
                raise HTTPException(400, str(exc))

    @app.post("/api/projects/{project_id}/captions/undo")
    def undo_caption(project_id: str):
        p = pdir_of(project_id)
        with project_lock(p, "zkr-api"):
            return {"undone": captions.undo_captions(p)}

    @app.post("/api/projects/{project_id}/captions/redo")
    def redo_caption(project_id: str):
        p = pdir_of(project_id)
        with project_lock(p, "zkr-api"):
            return {"redone": captions.redo_captions(p)}

    @app.patch("/api/projects/{project_id}/style")
    def patch_style(project_id: str, body: StylePatch):
        p = pdir_of(project_id)
        with project_lock(p, "zkr-api"):
            doc = validate_project(read_json(p / "project.json"))
            try:
                if body.style or body.safe_zone:
                    captions.set_style(p, body.style or doc["style"],
                                       body.safe_zone or doc["safe_zone"], body.position)
                elif body.position is not None:
                    captions.set_style(p, doc["style"], doc["safe_zone"], body.position)
                if body.style:
                    doc["style"] = body.style
                if body.safe_zone:
                    doc["safe_zone"] = body.safe_zone
                validate_project(doc)
                write_json(p / "project.json", doc)
                return {"project": doc, "captions": captions._load(p)}
            except ValueError as exc:
                raise HTTPException(400, str(exc))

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
        """Render one exact Chrome-composited frame at time t for preview verification."""
        p = pdir_of(project_id)
        if not (p / "audio" / "master.wav").is_file():
            raise HTTPException(404, "Run audio mastering first")
        cap_doc = captions._load(p)
        scene = p / "render" / "preview_frame.html"
        scene.write_text(style.scene_html(cap_doc["cards"], cap_doc["style"], cap_doc["safe_zone"],
                                          transparent=False, position=cap_doc.get("position")), encoding="utf-8")
        out = p / "render" / "preview" / "frame"
        out.mkdir(parents=True, exist_ok=True)
        for f in out.glob("*.jpg"):
            f.unlink()
        cmd = ["node", str(render.COMPOSITOR), "--scene", str(scene),
               "--fonts", str(style.FONTS_DIR), "--out", str(out),
               "--width", str(max(180, min(720, width))),
               "--height", str(max(320, min(1280, height))),
               "--fps", "1", "--duration", "1", "--times", f"{max(0.0, float(t)):.3f}"]
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if res.returncode != 0:
            raise HTTPException(500, f"Preview frame failed: {res.stderr[-400:]}")
        frame = sorted(out.glob("*.jpg"))[0]
        return FileResponse(frame, media_type="image/jpeg")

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


def json_load(path: Path):
    try:
        return read_json(path)
    except Exception:  # noqa: BLE001
        return []
