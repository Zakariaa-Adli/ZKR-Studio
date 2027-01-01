"""M6 feasibility research probe: licences, maintenance, model sizes (HEAD only, no large downloads)."""
import json, urllib.request

REPOS = [
    'Rikorose/DeepFilterNet', 'xiph/rnnoise', 'microsoft/DNS-Challenge',
    'rhasspy/piper', 'OHF-Voice/piper1-gpl', 'hexgrad/kokoro',
    'thewh1teagle/kokoro-onnx', 'k2-fsa/sherpa-onnx', 'coqui-ai/TTS',
    'SWivid/F5-TTS', 'fishaudio/fish-speech', 'snakers4/silero-vad',
    'openai/whisper', 'Helsinki-NLP/opus-mt', 'facebook/mms-tts',
    'coqui/XTTS-v2', 'resemble-ai/chatterbox', 'FunAudioLLM/CosyVoice',
]
for r in REPOS:
    try:
        req = urllib.request.Request(f'https://api.github.com/repos/{r}', headers={'User-Agent': 'zkr-m6/0.1'})
        d = json.load(urllib.request.urlopen(req, timeout=15))
        lic = (d.get('license') or {}).get('spdx_id') or 'NONE'
        print(f'{r:32s} | {lic:16s} | archived={d.get("archived")} | pushed={d.get("pushed_at","")[:10]} | stars={d.get("stargazers_count")}')
    except Exception as e:
        print(f'{r:32s} | ERR {str(e)[:60]}')

PYPI = ['deepfilternet', 'piper-tts', 'kokoro-onnx', 'sherpa-onnx', 'rnnoise', 'noisereduce', 'soundfile']
for n in PYPI:
    try:
        d = json.load(urllib.request.urlopen(f'https://pypi.org/pypi/{n}/json', timeout=15))
        i = d['info']
        cls = [c for c in (i.get('classifiers') or []) if c.startswith('License ::')]
        print(f'PyPI {n:16s} | {i["version"]:14s} | py={i.get("requires_python")} | {cls[0] if cls else (i.get("license") or "")[:50]}')
    except Exception as e:
        print(f'PyPI {n:16s} | ERR {str(e)[:60]}')
