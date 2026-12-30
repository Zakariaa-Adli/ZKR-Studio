import pathlib, re
t = (pathlib.Path(__file__).resolve().parent / 'codex_mcp.txt').read_text(encoding='utf-8')
for m in list(re.finditer(r'\[mcp_servers\.[a-zA-Z0-9_-]+\]', t))[:5]:
    s = max(0, m.start() - 120); e = min(len(t), m.end() + 420)
    print(re.sub(r'\s+', ' ', t[s:e])[:560]); print('---')
