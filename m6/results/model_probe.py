"""M6 model-size and licence probe (HEAD / metadata only; no large downloads)."""
import json, urllib.request

def head(u):
    try:
        req = urllib.request.Request(u, method='HEAD', headers={'User-Agent': 'zkr-m6/0.1'})
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, int(r.headers.get('Content-Length') or 0)
    except Exception as e:
        return 'ERR', str(e)[:60]

# DeepFilterNet release assets
try:
    d = json.load(urllib.request.urlopen(urllib.request.Request(
        'https://api.github.com/repos/Rikorose/DeepFilterNet/releases/latest',
        headers={'User-Agent': 'zkr-m6/0.1'}), timeout=20))
    print('DeepFilterNet latest', d.get('tag_name'))
    for a in d.get('assets', []):
        if 'win' in a['name'].lower() or 'onnx' in a['name'].lower():
            print(' ', a['name'], round(a['size']/1048576, 1), 'MB', a.get('browser_download_url'))
except Exception as e:
    print('DFN releases ERR', e)

# Model sizes via HF HEAD
urls = {
 'Kokoro-82M ONNX (hexgrad/kokoro-82m)': 'https://huggingface.co/hexgrad/Kokoro-82M/resolve/main/kokoro-v1.0.onnx',
 'Kokoro voices': 'https://huggingface.co/hexgrad/Kokoro-82M/resolve/main/voices-v1.0.bin',
 'Piper ar_JO-kareem-medium': 'https://huggingface.co/rhasspy/piper-voices/resolve/main/ar/ar_JO/kareem/medium/ar_JO-kareem-medium.onnx',
 'Piper fr_FR-siwis-medium': 'https://huggingface.co/rhasspy/piper-voices/resolve/main/fr/fr_FR/siwis/medium/fr_FR-siwis-medium.onnx',
 'Piper en_US-lessac-medium': 'https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx',
 'RNNoise ONNX (sherpa-onnx)': 'https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/rnnoise.onnx',
}
for name, u in urls.items():
    s, l = head(u)
    print(f'{name:42s} | {s} | {round(l/1048576,1) if isinstance(l,int) else l} MB')

# sherpa-onnx PyPI dependencies
d = json.load(urllib.request.urlopen('https://pypi.org/pypi/sherpa-onnx/2.0.4/json', timeout=15))
print('sherpa-onnx deps:', d['info'].get('requires_dist'))
