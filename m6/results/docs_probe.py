import urllib.request, re, html
urls = {
 'sherpa_onnx_readme': 'https://raw.githubusercontent.com/k2-fsa/sherpa-onnx/master/README.md',
 'kokoro_onnx_readme': 'https://raw.githubusercontent.com/thewh1teagle/kokoro-onnx/main/README.md',
 'piper_voices_readme': 'https://raw.githubusercontent.com/rhasspy/piper-voices/main/README.md',
 'piper_ar_card': 'https://huggingface.co/rhasspy/piper-voices/raw/main/ar/ar_JO/kareem/medium/MODEL_CARD',
 'deepfilternet_license': 'https://raw.githubusercontent.com/Rikorose/DeepFilterNet/main/LICENSE',
 'chatterbox_card': 'https://huggingface.co/ResembleAI/chatterbox/raw/main/README.md',
}
for name, u in urls.items():
    try:
        t = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent':'zkr-m6/0.1'}), timeout=25).read().decode('utf-8','replace')
        open(f'm6/results/research/{name}.txt','w',encoding='utf-8').write(t)
        print(name, len(t))
    except Exception as e:
        print(name, 'ERR', str(e)[:80])
