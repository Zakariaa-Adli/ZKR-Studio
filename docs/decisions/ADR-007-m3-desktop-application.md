# ADR-007 — M3 desktop application architecture

| Field | Value |
| --- | --- |
| Status | Accepted (M3) |
| Date | 2026-12-30 |
| Requirements | `ZKR_STUDIO_RESEARCH.md` §9.10, §11; `ADR-005`; M3 brief |
| Design source of truth | `DESIGN.md` |

## Context

M2 delivered a verified offline Python core and CLI (`zkr/`) but no desktop application. ADR-005 selected a local web UI over FastAPI on `127.0.0.1` opened in a Chrome app window (WebView2 present, Rust/cargo absent → Tauri deferred). M3 must expose real backend operations, not static mockups, while preserving M1/M2 contracts and offline operation.

## Decision

1. **Keep ADR-005 shell:** `zkr/launcher.py` starts FastAPI/uvicorn on an ephemeral `127.0.0.1` port, generates a per-session bearer token, and opens Chrome in `--app` mode. Chrome processes are launched with explicit `--app` URL and are never killed globally. No Tauri, no Rust, no pywebview.
2. **Dependencies:** move pinned `fastapi==0.115.12` and `uvicorn==0.35.0` from optional `shell` extra into core; add `python-multipart==0.0.20` (MIT) for multipart uploads. All installed through `uv sync --locked` in the project-local `.venv`; system Python untouched.
3. **API contract (`zkr/api.py`):**
   - All `/api/*` routes require `Authorization: Bearer <session-token>`; no CORS middleware; host bound strictly to `127.0.0.1`; static UI served from `zkr/ui/`.
   - Project CRUD: list/create/get/patch (rename, language, style, safe zone, initial prompt).
   - Media import via multipart upload to project-local `source/` (no arbitrary client filesystem paths); extension allowlist and size cap.
   - State aggregation: `GET /api/projects/{id}/state` returns validated contracts + derived timeline + job status.
   - Long-running jobs: single-worker `ThreadPoolExecutor` with job registry (`queued/running/done/failed`), progress percent and stage name, cancellation flag; `POST /api/projects/{id}/jobs/{operation}` + `GET /api/jobs/{job_id}`. No blocking API request during ASR/render.
   - Caption editing: get, add, edit text/timing, delete, split, merge, shift, drop, keep, undo/redo; every mutation validates contracts, pushes an undo snapshot and marks renders stale.
   - Style/safe-zone settings: style presets, safe-zone presets, licensed font selection (from `m1/assets/fonts/`), caption position within safe limits.
   - Preview: `GET /api/projects/{id}/media/proxy.mp4` for real footage playback with synchronized caption overlay; `GET /api/projects/{id}/preview/contact.jpg`; `POST /api/projects/{id}/preview-frame` for an actual Chrome-composited frame at a given `t`.
   - Exports: `GET /api/projects/{id}/exports/{filename}` restricted to an allowlist inside `exports/`.
4. **Security:** token from URL query stored in `sessionStorage` only, never in logs; path validation on every file read; no shell interpolation (all subprocess calls use argument lists via existing `zkr` modules); request body size limit; `no-store` on API responses; uploads restricted to video/audio extensions.
5. **Frontend:** vanilla ES modules with zero build step (`zkr/ui/`), one token system in `tokens.css`, logical properties for RTL, semantic HTML, native controls, inline SVG icons, authored per `DESIGN.md`.
6. **Redo support:** extend `zkr.project` undo history with a redo stack so UI undo/redo is symmetric without changing M2 undo behaviour.

## Consequences

- Positive: genuine desktop application using existing verified core; UI and final render share the same captions/contracts/fonts; offline by default; no new build toolchain.
- Negative: local HTTP + Chrome app window rather than a native OS window; multipart upload of large videos consumes time/memory (streamed to disk, 500 MB cap in M3); only one active long job per app instance (by design, to respect 16 GB RAM).
- Follow-ups: M4 MCP/agent bridge using the same service layer, M5 visual kit expansion.
