# ZKR Studio — Agent adapter setup (M4)

All four adapters connect to the **same local MCP stdio server** (`python -m zkr.mcp`) and enforce the same capability manifest (`zkr/capabilities.py`, version 1.0.0). No API keys, tokens or credentials are stored in these configurations.

Replace `<ZKR_VENV_PYTHON>` with the isolated Python executable in your ZKR Studio `.venv`:

```powershell
cd C:\Users\admin\Documents\ZKR-Studio
.venv\Scripts\python.exe -c "import sys; print(sys.executable)"
```

Generate a config automatically:

```powershell
.venv\Scripts\python.exe -m zkr adapters generate opencode --permissions read --output opencode.jsonc
.venv\Scripts\python.exe -m zkr adapters generate claude   --permissions read --output .mcp.json
.venv\Scripts\python.exe -m zkr adapters generate codex    --permissions read --output .codex\config.toml
.venv\Scripts\python.exe -m zkr adapters generate gemini   --permissions read --output .gemini\settings.json
```

**Permissions:** `read` is the safe default (10 read-only tools). Switch to `--permissions write` only when you want the agent to modify projects (24 additional tools). Destructive operations are not exposed over MCP. Preserve unrelated settings when merging into existing configs.

## Integration status (honest evidence)

| Agent | Config example | Protocol-level test | Real host-client connection |
| --- | --- | --- | --- |
| OpenCode V2 | `opencode.read.example`, `opencode.write.example` | **Pass** (`m4/tests/test_mcp.py` via official `mcp.ClientSession`) | Not executed in M4 |
| Claude Code | `claude.read.example`, `claude.write.example` | **Pass** (same server/config contract) | Not executed in M4 |
| OpenAI Codex | `codex.read.example`, `codex.write.example` | **Pass** (same server/config contract) | Not executed in M4 |
| Gemini CLI | `gemini.read.example`, `gemini.write.example` | **Pass** (same server/config contract) | Not executed in M4 |

Config shapes were verified from official documentation archived in `m4/results/research/`. Real-client verification requires launching each host binary with the generated config; it is deliberately not claimed here.

## Troubleshooting

- **Server not connecting:** verify `<ZKR_VENV_PYTHON>` points to the project `.venv` Python and that `uv sync --locked` has been run.
- **Write tool missing:** set `ZKR_MCP_PERMISSIONS=write` explicitly (or regenerate with `--permissions write`).
- **E_LOCKED:** another agent or the desktop app holds the project lock; inspect with `zkr lock status <project>` and wait, or recover a confirmed stale lock with `zkr lock release <project> --force`.
- **Diagnostics:** MCP stdout is reserved for JSON-RPC; errors and diagnostics go to stderr. Run `ZKR_MCP_PERMISSIONS=read .venv\Scripts\python.exe -m zkr.mcp --help` for a quick startup check.
