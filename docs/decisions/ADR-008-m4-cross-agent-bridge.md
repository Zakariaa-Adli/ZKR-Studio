# ADR-008 — M4 cross-agent bridge

| Field | Value |
| --- | --- |
| Status | Accepted (M4) |
| Date | 2026-12-30 |
| Baseline | `m3/desktop-ui` (PR #3 and PR #4 both OPEN/MERGEABLE; `m2` ancestor of `m3`, `origin/main` ancestor of `m3`; neither PR merged by agent) |

## Context

M2 delivers a deterministic offline Python core and `zkr` CLI; M3 adds a local-only FastAPI service and Chrome desktop UI. AI coding agents (OpenCode, Claude Code, OpenAI Codex, Gemini CLI) should be able to operate the **same** ZKR Studio capabilities without duplicating business logic, broadening the local attack surface, or requiring a paid service.

## Decision

1. **One capability contract (`zkr/capabilities.py`).** A versioned manifest (`manifest_version = "1.0.0"`, `protocol_version = "2025-06-18"`, `api_version = "v1"`) declares every operation with: id, permission level (`read` / `write` / `destructive`), resource class (`instant` / `job`), JSON Schema for inputs and outputs, error codes, supported formats and timeouts. CLI, FastAPI and MCP all validate against this manifest; all three call the same `zkr` library functions. No separate pipeline implementations.
2. **Official MCP SDK.** Pin `mcp==2.4.1` (MIT, Python >=3.11, official `modelcontextprotocol/python-sdk`) in the isolated `uv` environment. Use `MCPServer` (v2 API), `transport="stdio"`, tool schemas generated from typed Python functions, structured JSON results, diagnostics to stderr only. No shell tools, no arbitrary filesystem tools, no secrets in results.
3. **Permissions.** Read-only tools are enabled by default. Mutating tools require explicit `ZKR_MCP_PERMISSIONS=write` on the MCP server process; destructive operations are never exposed as MCP tools. FastAPI keeps its M3 bearer-token + origin guard on `127.0.0.1`; CLI continues to require local execution. Agent adapters never store credentials in project files.
4. **Cross-process locking (`zkr/project.py`).** Upgrade `.zkr.lock` to an atomic `O_CREAT|O_EXCL` file lock containing `owner` (agent id + PID + unique token), `mode` (`read`/`write`), `started_at`, `expires_at` (write 30 min, read 5 min), `operation`. Reject conflicting holders with a structured error including holder and recovery command; allow recovery when PID is dead or lease expired. Release only by verified owner. Track long-running jobs in `<project>/jobs/<job_id>.json` so multiple processes see job ownership and block simultaneous destructive operations.
5. **Agent adapters (`zkr/adapters.py`, `m4/adapters/`).** Generate minimal copy-paste configurations for OpenCode (`opencode.jsonc` `mcp.servers`, `type: local`, `command`), Claude Code (`.mcp.json` `mcpServers`, `type: stdio`), OpenAI Codex (`~/.codex/config.toml` `[mcp_servers.zkr]`), Gemini CLI (`.gemini/settings.json` `mcpServers`). Config shapes verified against official documentation archived in `m4/results/research/`. Protocol-level MCP client tests are run for every capability; **real host-client connections are explicitly marked untested** unless actually executed.
6. **Security posture.** Localhost-only, no remote control surface, upload/import path confinement to the declared workspace with symlink resolution, bounded caption/metadata strings in tool outputs (prompt-injection mitigation), size caps, JSON Schema input validation, no raw media bytes in tool results.

## Consequences

- Positive: one deterministic core, one contract, consistent cross-agent behaviour, auditable locking, offline-first and no paid dependency.
- Negative: `mcp==2.4.1` adds 14 transitive packages (all permissive licences, recorded in `m1/licences/registry.json`); write permission must be explicitly enabled per agent host; single active heavy job across processes by design.
- Follow-ups: M5 visual kit, M6 optional voice, M7 packaging/installer.
