# ADR-005 — Desktop shell decision

| Field | Value |
| --- | --- |
| Status | Accepted (M1) |
| Date | 2026-12-29 |
| Evidence | `m1/results/runtime_report.json` |

## Context

Research report §9.10 listed three shell candidates: (a) local web UI in a Chrome app window + Python/FastAPI backend behind a launcher; (b) `pywebview` using WebView2; (c) Tauri (Rust). M1 evaluates prerequisites only — no shell is built during the spike.

## Evidence on target machine

| Prerequisite | Observed | Implication |
| --- | --- | --- |
| Chrome | 159.0.8154.113 at `C:\Program Files\Google\Chrome\Application\chrome.exe` | (a) viable immediately; also used by compositor |
| WebView2 runtime | Present (`C:\Program Files (x86)\Microsoft\EdgeWebView\Application`, EdgeUpdate clients) | (b) `pywebview` viable without extra runtime install |
| Rust / cargo | **Absent** | (c) Tauri needs full Rust toolchain + MSVC build tools install — outside M1 constraints |
| Shell extras resolvable | `fastapi`, `uvicorn`, `pywebview` resolved in `uv.lock` for Python 3.12 | (a) and (b) have no wheel blockers |
| Localhost API security | Bind `127.0.0.1`, per-session token, CORS off | Required for both (a) and (b) |

## Decision

**MVP: (a) local web UI served by FastAPI/uvicorn on `127.0.0.1` with a session token, opened as a Chrome app window by a thin Python launcher.** Keep the UI as a standard local web app so the same surface can later be hosted in `pywebview` (WebView2) without rewriting frontend code. Defer Tauri indefinitely (requires Rust toolchain, adds native build complexity, no MVP benefit).

Rationale: zero additional runtime acquisition, shared theme/RTL CSS with the Chrome compositor, simplest automated accessibility testing via the already-pinned browser tooling, and a clean localhost API boundary that also serves future CLI/MCP adapters.

## Consequences

- Positive: fastest path to a dark, RTL-correct desktop experience on this Windows 11 machine; one browser stack for UI + rendering.
- Negative: Chrome app window is less "native" than a true desktop shell; launcher must enforce localhost-only binding and token auth (never LAN).
- Revisit trigger: only if packaging/installer requirements demand a single embedded WebView2 window; `pywebview` remains a low-risk swap because the UI is served over the same local HTTP API.
