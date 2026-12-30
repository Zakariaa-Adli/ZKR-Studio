import json, urllib.request
names = ['mcp', 'mcp-types', 'jsonschema', 'pyjwt', 'cryptography', 'pywin32',
         'opentelemetry-api', 'attrs', 'referencing', 'rpds-py', 'sse-starlette',
         'cffi', 'pycparser', 'httpcore', 'httpx', 'pydantic', 'starlette',
         'python-multipart', 'httpx2']
for name in names:
    try:
        d = json.load(urllib.request.urlopen(f'https://pypi.org/pypi/{name}/json', timeout=15))
        info = d['info']
        cls = [c for c in (info.get('classifiers') or []) if c.startswith('License ::')]
        lic = (info.get('license') or '').replace('\n', ' ')[:60]
        print(f"{name}: {info['version']} | license={lic!r} | {cls[0] if cls else ''}")
    except Exception as e:
        print(name, 'ERR', str(e)[:80])
