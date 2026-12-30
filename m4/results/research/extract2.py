import pathlib, re
base = pathlib.Path(__file__).resolve().parent
def all_hits(name, pattern, limit=4, width=500):
    t = (base / (name + '.txt')).read_text(encoding='utf-8')
    print('===', name, pattern, '===')
    for m in list(re.finditer(pattern, t, re.I))[:limit]:
        s = max(0, m.start() - 150); e = min(len(t), m.end() + width)
        print(re.sub(r'\s+', ' ', t[s:e])[:650]); print('---')

all_hits('opencode_mcp', r'--command|"command"|local.*stdio', 4)
all_hits('codex_mcp', r'\[mcp_servers', 3, 400)
all_hits('gemini_cli_mcp', r'"command"\s*:', 3, 350)
all_hits('claude_code_mcp', r'"mcpServers"\s*:\s*\{', 3, 350)
