"""M5 YuNet CPU detection benchmark on real public-domain portraits."""
import cv2, numpy as np, time, json, psutil, os
from pathlib import Path

MODEL = 'm1/models/yunet/face_detection_yunet_2023mar.onnx'
ROOT = Path('.')
results = {}
for name in ('ada_lovelace.jpg', 'marie_curie.jpg'):
    img = cv2.imread(str(ROOT / 'm5/fixtures' / name))
    h0, w0 = img.shape[:2]
    for max_dim in (320, 640, 960):
        scale = min(1.0, max_dim / max(h0, w0))
        small = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        h, w = small.shape[:2]
        det = cv2.FaceDetectorYN.create(MODEL, '', (w, h), 0.6, 0.3, 5000)
        times, scores, boxes = [], [], []
        for _ in range(5):
            t0 = time.perf_counter()
            _, faces = det.detect(small)
            times.append((time.perf_counter() - t0) * 1000)
            if faces is not None:
                scores.append(float(faces[0][-1]))
                boxes.append([round(float(v / scale), 1) for v in faces[0][:4]])
        results[f'{name}@{max_dim}'] = {
            'orig': [w0, h0], 'detection_size': [w, h],
            'mean_ms': round(float(np.mean(times)), 1),
            'fps': round(1000.0 / float(np.mean(times)), 1),
            'score': round(scores[0], 3) if scores else None,
            'box_orig_px': boxes[0] if boxes else None,
        }
        print(f'{name}@{max_dim}: {results[f"{name}@{max_dim}"]}')
# peak RSS of process
print('peak_rss_mb', round(psutil.Process(os.getpid()).memory_info().rss / 1024**2, 1))
(ROOT / 'm5/results/detection_bench.json').write_text(json.dumps(results, indent=2), encoding='utf-8')
