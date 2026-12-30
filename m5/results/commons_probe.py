import hashlib, urllib.request, urllib.parse

names = [
    'Ada_Lovelace_portrait.jpg',
    'Ada_Lovelace_aged_36.jpg',
    'Marilyn_Monroe_in_1952.jpg',
    'Albert_Einstein_Head.jpg',
    'Marie_Curie_c1920.jpg',
]
for name in names:
    h = hashlib.md5(name.replace(' ', '_').encode()).hexdigest()
    u = f'https://upload.wikimedia.org/wikipedia/commons/{h[0]}/{h[:2]}/{urllib.parse.quote(name)}'
    try:
        req = urllib.request.Request(u, method='HEAD', headers={'User-Agent': 'zkr-studio-m5/0.1'})
        with urllib.request.urlopen(req, timeout=15) as r:
            print(name, r.status, r.headers.get('Content-Length'), u)
    except Exception as e:
        print(name, 'ERR', str(e)[:60])
