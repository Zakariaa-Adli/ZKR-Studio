import pathlib, re
base = pathlib.Path(__file__).resolve().parent

def hits(name, patterns):
    t = (base / (name + '.txt')).read_text(encoding='utf-8')
    print('===', name, '===')
    for p in patterns:
        m = re.search(p, t, re.I)
        if m:
            s = max(0, m.start() - 120); e = min(len(t), m.end() + 420)
            print('---', p, '---')
            print(re.sub(r'\s+', ' ', t[s:e])[:540])

hits('mcp_spec_latest', [r'protocolVersion', r'2025-06-18', r'tools/list', r'newline-delimited'])
hits('claude_code_mcp', [r'\.mcp\.json', r'mcpServers', r'"type":\s*"stdio"'])
hits('codex_mcp', [r'mcp_servers', r'config\.toml'])
hits('gemini_cli_mcp', [r'mcpServers', r'settings\.json'])
hits('opencode_mcp', [r'opencode mcp add', r'mcp.servers', r'"type":\s*"local"'])
