import urllib.request, pathlib, hashlib, cv2, numpy as np, time
d = pathlib.Path('m5/fixtures'); d.mkdir(parents=True, exist_ok=True)
files = {
    'ada_lovelace.jpg': 'https://upload.wikimedia.org/wikipedia/commons/a/a4/Ada_Lovelace_portrait.jpg',
    'marie_curie.jpg': 'https://upload.wikimedia.org/wikipedia/commons/7/7e/Marie_Curie_c1920.jpg',
}
for n, u in files.items():
    p = d / n
    if not p.exists():
        req = urllib.request.Request(u, headers={'User-Agent': 'zkr-studio-m5/0.1 (offline research)'})
        with urllib.request.urlopen(req, timeout=60) as r, p.open('wb') as f:
            f.write(r.read())
    print(n, p.stat().st_size, hashlib.sha256(p.read_bytes()).hexdigest())
model = 'm1/models/yunet/face_detection_yunet_2023mar.onnx'
for n in files:
    img = cv2.imread(str(d / n))
    h, w = img.shape[:2]
    det = cv2.FaceDetectorYN.create(model, '', (w, h), 0.6, 0.3, 5000)
    t0 = time.perf_counter(); _, faces = det.detect(img); ms = (time.perf_counter() - t0) * 1000
    print(n, 'size', w, h, 'ms', round(ms, 1), 'faces', None if faces is None else len(faces))
    if faces is not None:
        for f in faces[:3]:
            print('  ', np.round(f[:6], 2))
blank = np.zeros((480, 320, 3), np.uint8); blank[:] = (15, 10, 7)
det = cv2.FaceDetectorYN.create(model, '', (320, 480), 0.6, 0.3, 5000)
_, f = det.detect(blank)
print('blank faces', None if f is None else len(f))
