# ZKR Studio — M4 Cross-Agent Bridge Report

| Field | Value |
| --- | --- |
| Date | 2026-12-30 |
| Branch | `m4/cross-agent-bridge` (based on `m3/desktop-ui`; PR #3/#4 open, not merged by agent) |
| Architecture | `docs/decisions/ADR-008-m4-cross-agent-bridge.md`, `m4/M4_DESIGN.md` |
| Protocol | MCP 2025-06-18 baseline via official `mcp==2.4.1` (MIT) SDK, stdio transport |

## 1. Baseline audit

- PR #3 (`m2/core-pipeline`) and PR #4 (`m3/desktop-ui`) were both **OPEN / MERGEABLE**; `m2` is an ancestor of `m3`, `origin/main` is an ancestor of `m3`; neither was merged by the agent.
- Existing CLI (`zkr`), FastAPI (`127.0.0.1` + bearer + origin), file-based project contracts, provenance log and M3 job manager were inspected; M4 builds on `m3/desktop-ui` without destabilizing existing branches.

## 2. Unified capability contract

- `zkr/capabilities.py`: versioned manifest `1.0.0` with **34 capabilities** (10 `read` default, 24 `write` opt-in), typed JSON Schemas for input/output, permission level, resource class (`instant`/`job`), error codes, formats and timeouts. Validated with `jsonschema` Draft 2020-12.
- `zkr/services.py`: single service layer (`run_capability`, `invoke`, `HANDLERS`) shared by CLI (`zkr capabilities`, `zkr call`, `zkr lock`, `zkr adapters`), FastAPI (all routes delegate; `/api/manifest` added; M3 hyphenated job aliases retained), and MCP stdio. No duplicated business logic.
- Structured errors: `E_SCHEMA`, `E_PERMISSION`, `E_NOT_FOUND`, `E_LOCKED`, `E_JOB_ACTIVE`, `E_PATH`, `E_MEDIA`, `E_CONTRACT`, `E_INTERNAL`.

## 3. MCP stdio server

- `zkr/mcp.py` uses `MCPServer` from official `mcp==2.4.1`; stdout is strictly JSON-RPC, diagnostics go to stderr.
- Tool schemas are generated from capability manifests via typed signatures; `ToolAnnotations(readOnlyHint=...)` marks read tools; structured JSON text results include `ok`, `capability`, `result`, `job_id` or `error` object; no tracebacks or secrets.
- Default `ZKR_MCP_PERMISSIONS=read` exposes only 10 read tools; `write` enables all 34. Destructive tools are never exposed.
- Official `mcp.ClientSession` + `stdio_client` protocol tests pass: `initialize` negotiates `2025-11-25` (SDK baseline compatible with manifest `2025-06-18`), `tools/list` schemas match manifest, `tools/call` executes read/write workflows, invalid inputs return `E_SCHEMA`, read-only mode hides write tools.

## 4. Agent adapters and honest integration status

Generated configs for **OpenCode V2** (`opencode.jsonc`), **Claude Code** (`.mcp.json`), **OpenAI Codex** (`~/.codex/config.toml`), **Gemini CLI** (`.gemini/settings.json`) in read and write modes (`m4/adapters/`, `zkr/adapters.py`). Config shapes verified from official docs cached in `m4/results/research/`.

| Agent | Configuration | Protocol-level test | Real host-client connection |
| --- | --- | --- | --- |
| OpenCode V2 | Generated + examples | **Pass** | Not executed in M4 |
| Claude Code | Generated + examples | **Pass** | Not executed in M4 |
| OpenAI Codex | Generated + examples | **Pass** | Not executed in M4 |
| Gemini CLI | Generated + examples | **Pass** | Not executed in M4 |

No real_client support is claimed; running each host binary with its generated config remains the owner's verification step.

## 5. Cross-process locking and job ownership

- `<project>/.zkr.lock` atomic `O_CREAT|O_EXCL` lease with `owner`, `pid`, `mode`, `operation`, `started_at`, `expires_at`, `token`; verified-owner release; stale recovery on dead PID or expiry. Write lease 30 min.
- Read operations are lock-free (atomic JSON writes prevent torn reads) so UI polling never blocks a writer; writers serialize exclusively.
- `<project>/jobs/<job_id>.json` records cross-process job ownership; `start_owned_job` prevents concurrent destructive jobs across agents/processes. `zkr lock status/release` exposes recovery.

## 6. Security model

Threat model in `m4/M4_DESIGN.md` §7 covers malicious inputs (JSON Schema), path traversal and symlink escapes (resolved workspace confinement), malformed media and oversized uploads (allowlist + 500 MB cap), unauthorized local clients (localhost-only, FastAPI token/origin, stdio-only MCP), concurrent requests (file locks + job ownership), prompt injection via captions/metadata (bounded untrusted strings, no shell, no raw media in tool results), and accidental destruction (no destructive MCP tools, opt-in write).

## 7. Test results

`python -m pytest -q m1\tests m2\tests m3\tests m4\tests` → **41 passed** (13 + 13 + 4 + 11). M4 tests: manifest validity, CLI/API/MCP consistency, permission/schema enforcement, MCP initialization/tool discovery/tool execution/read-only/hidden-write/invalid-input, cross-process lock conflict and ownership, stale lock recovery, concurrent agent serialization, job ownership isolation, adapter generation for all four agents (JSON + TOML parsing, no credentials).

## 8. Known limitations

- Real host-client connections for OpenCode, Claude Code, Codex and Gemini CLI are **not tested**; protocol-level tests only.
- `mcp==2.4.1` adds 14 transitive permissively licensed packages (recorded in `m1/licences/registry.json` update).
- Single active heavy job per project across processes by design (16 GB RAM protection).
- Idle-machine frame benchmark still blocked by unrelated `My Videos` Remotion render (unchanged from M3).
- Darija ASR accuracy remains unmeasured.

## 9. Next milestone

M5: original style kit, face-aware reframe and lightweight motion — built on the M4 unified service surface.
