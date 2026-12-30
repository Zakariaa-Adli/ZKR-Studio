# ZKR Studio — M3 Desktop Application Report

| Field | Value |
| --- | --- |
| Date | 2026-12-30 |
| Branch | `m3/desktop-ui` (dedicated PR; not merged automatically) |
| Shell | FastAPI on `127.0.0.1` + per-session bearer token + Chrome `--app` window (`ADR-005`, `ADR-007`) |
| Design | `DESIGN.md` (signed-off obsidian cutting room, RTL-first) |
| Tests | **30/30 passing** (M1 13 + M2 13 + M3 4) |

---

## 1. Implemented features (all backed by real operations)

| Requirement | Implementation |
| --- | --- |
| Application shell | Dark desktop layout: 216px navigation rail, 52px toolbar, center workspace, RTL/LTR logical properties, status live region, undo/redo, primary action (`zkr/ui/`) |
| Project management | Create, list, open, rename, metadata, language/style/safe-zone settings; workspace guard refusing `My Videos` and research clone (`zkr/api.py`, `zkr/project.py`) |
| Media workspace | Multipart upload import with extension allowlist and 500 MB cap; probe info (duration, resolution, codecs, SHA256); proxy build; real job status |
| Timeline foundation | Visualized kept ranges on video/audio tracks, time ruler, tabular playhead and timecode, seeking; no fake drag/trim controls (`zkr/ui/app.js`) |
| Video preview | Portrait 9:16 canvas, proxy video playback with synchronized RTL/LTR caption overlay, dashed safe-zone guides, scrub/play/pause, and **Exact frame** button fetching a real Chrome-composited JPEG at the playhead |
| Caption editor (priority) | Editable cards, Arabic RTL + Darija/French/English, add/edit/delete/split/merge/timing, undo/redo, live preview synchronization, 2 OFL-1.1 styles, 4 safe-zone presets, safe-clamped position sliders, word-timestamp availability indicator |
| Processing pipeline | Real background jobs (single-worker executor, stage + percent progress, structured errors): probe, silence cut, audio extraction, proxy, offline ASR, caption generation, audio mastering, preview render, final render, export/QA, full pipeline |
| Export workspace | 1080×1920 H.264/AAC MP4, SRT, TXT, 9-assertion QA checklist, loudness/true-peak readout, authenticated download links |
| Settings | Workspace root, `initial_prompt` hotwords, UI direction override (auto/RTL/LTR), licence/font attribution |

## 2. Architecture decisions

- `DESIGN.md` and `docs/decisions/ADR-007-m3-desktop-application.md` established before frontend code (Impeccable Operate mode + `better-layout`, `better-typography`, `better-colors`, `better-accessibility`).
- Vanilla ES modules, zero build step, one token source (`tokens.css`), authored inline SVG icons, functional motion only, `prefers-reduced-motion` guard.
- Local API bound to `127.0.0.1`, bearer token required on every `/api/*` route, origin check, `no-store`, path validation, export allowlist, no CORS. Browser media/download elements receive the session token via query string on read-only asset GETs only.
- Redo stack added to `zkr.project` symmetrically with M2 undo; atomic JSON writes hardened with Windows retry/fallback.
- New pinned dependency: `python-multipart==0.0.20` (MIT) and `httpx==0.28.1` (BSD-3-Clause, tests); all other M1/M2 pins unchanged. Licence registry remains valid.

## 3. Verified previews (1440×900, Chrome)

- `m3/results/screenshots/01-projects-rtl.png` — Projects view, RTL mirror, calm hairline list.
- `m3/results/screenshots/02-captions-rtl.png` — 9:16 canvas hero, safe-zone guides, Arabic RTL caption, caption editor.
- `m3/results/screenshots/03-exact-frame-rtl.png` — exact Chrome-composited frame after live RTL caption edit and undo/redo.
- `m3/results/screenshots/04-settings-ltr.png` — LTR override verified.

Contrast measured from declared tokens: `ink/bg 18.95:1`, `muted/surface 7.06:1`, `muted/elevated 6.43:1`, `accent/surface 8.45:1`, `bg/accent (primary button) 9.25:1` — all exceed WCAG 2.2 AA 4.5:1. UI test verified 0 unnamed buttons, 0 horizontal overflow, RTL caption direction, live text sync, undo/redo, exact-frame load and LTR toggle with 0 console/network errors.

## 4. Idle hardware benchmark (Phase 3)

Blocked by an unrelated Remotion render in `My Videos` (13 processes, 96% CPU); no unrelated processes were touched. Full status in `m3/results/idle_benchmark_status.md`.

## 5. Tests and verification

```powershell
cd C:\Users\admin\Documents\ZKR-Studio
uv sync --locked
.\.venv\Scripts\python.exe -m pytest -q m1\tests m2\tests m3\tests
.\.venv\Scripts\python.exe -m zkr.launcher
```

**30 passed in 136 s** (M1 13, M2 13, M3 4). Launcher smoke test verified local URL, UI HTTP 200 and API 401 without token. M2 independent finalization (26 tests + 60 s final acceptance 9/9 assertions) verified before M3 began (`m2/M2_COMPLETION.md`).

## 6. Known limitations

- No MCP/agent bridge yet (M4); CLI remains provider-agnostic and agent-free by default.
- Proxy playback overlays captions in the UI; authoritative render is the Chrome compositor (verified via Exact frame and final MP4).
- Single active background job per app instance by design (16 GB RAM protection).
- Upload cap 500 MB; large projects may take minutes to import/render on CPU.
- Darija ASR accuracy remains unmeasured; manual caption editing is first-class.
- Idle-machine frame benchmark still requires owner to pause unrelated `My Videos` render.

## 7. Next milestone

M4: unified CLI / local API / MCP stdio server with cross-agent adapters (OpenCode, Claude Code, Codex, Gemini CLI) and per-project locking across agents.
