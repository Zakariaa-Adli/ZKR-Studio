# M3 Implementation Plan — Desktop Application

| Field | Value |
| --- | --- |
| Branch | `m3/desktop-ui` (created from `m2/core-pipeline`) |
| Design | `DESIGN.md` |
| Architecture | `docs/decisions/ADR-007-m3-desktop-application.md`, `ADR-005` |
| Shell | Local FastAPI on `127.0.0.1` + bearer token + Chrome `--app` window |

## Batch order (small, testable commits)

1. **Service layer:** pinned FastAPI deps, `zkr.project` redo support, `zkr.api` with project CRUD, safe multipart import, state aggregation, job manager, security middleware and path validation. Tests: API integration + security.
2. **Processing & caption API:** job operations (probe, plan-cut, extract-audio, proxy, asr, captions, audio-master, preview, render-final, export, qa, pipe), caption CRUD with undo/redo, style/safe-zone settings, preview-frame endpoint, export allowlist. Tests: job lifecycle, caption editing, RTL contracts.
3. **UI shell & design system:** `zkr/ui/index.html`, `tokens.css`, `app.css`, `app.js` state store/router/API client; dark obsidian layout per DESIGN.md; RTL/LTR, keyboard focus, reduced motion. Tests: served static assets, HTML semantics.
4. **Views:** Projects, Media + Timeline (visualized kept ranges, playhead, no fake editing), Preview (real proxy video + synced caption overlay + rendered-frame verification), Caption Editor (priority: RTL/LTR, add/edit/delete/split/merge, undo/redo, style/font/safe-zone, live preview), Pipeline (real jobs/progress/errors), Export (MP4/SRT/TXT/QA), Settings. Tests: browser interaction via Chrome CDP.
5. **Launcher & verification:** `zkr/launcher.py`, real UI screenshots at 1440×900 and RTL mode, accessibility/contrast checks, offline verification (no network during processing), full regression (M1+M2+M3), `m3/M3_REPORT.md`, PR #4.

## Non-goals (explicitly deferred)

MCP/agent adapters (M4), face-aware crop and expanded motion/style packs (M5), local TTS/voice cloning (M6), CapCut/OTIO export and installer (M7).

## Quality gates per batch

- Unit/API/UI tests added with the batch.
- No paid API, no mandatory network, no global installs.
- No forbidden paths (`My Videos`, portfolio repo, XAMPP, system Python).
- Clean-room and licence checks remain green.
