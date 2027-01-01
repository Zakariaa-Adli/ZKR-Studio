import json, urllib.request

# Chatterbox HF model files (sizes)
try:
    d = json.load(urllib.request.urlopen('https://huggingface.co/api/models/ResembleAI/chatterbox/tree/main', timeout=20))
    print('chatterbox files:')
    for f in d[:15]:
        print(' ', f['path'], round(f.get('size',0)/1048576,1), 'MB')
except Exception as e: print('chatterbox ERR', e)

# Kokoro-82M HF model files
for repo in ['hexgrad/Kokoro-82M', 'onnx-community/Kokoro-82M-v1.0-ONNX']:
    try:
        d = json.load(urllib.request.urlopen(f'https://huggingface.co/api/models/{repo}/tree/main', timeout=20))
        print(repo, 'license info via model card')
        for f in d[:8]: print(' ', f['path'], round(f.get('size',0)/1048576,1), 'MB')
    except Exception as e: print(repo, 'ERR', str(e)[:60])

# Piper voice licence from HF model card metadata
for repo in ['rhasspy/piper-voices']:
    try:
        d = json.load(urllib.request.urlopen(f'https://huggingface.co/api/models/{repo}', timeout=20))
        print('piper-voices cardData', d.get('cardData'))
    except Exception as e: print('piper card ERR', e)
