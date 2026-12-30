"""M5 feasibility research probe: model sizes, licences, font availability."""
import json, urllib.request

URLS = {
    'YuNet_ONNX': 'https://huggingface.co/opencv/opencv_zoo/resolve/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx',
    'YuNet_LICENSE': 'https://raw.githubusercontent.com/opencv/opencv_zoo/main/models/face_detection_yunet/LICENSE',
    'OpenCV_LICENSE': 'https://raw.githubusercontent.com/opencv/opencv/4.x/LICENSE',
    'ArefRuqaa_OFL': 'https://raw.githubusercontent.com/google/fonts/main/ofl/arefruqaa/OFL.txt',
    'ArefRuqaa_TTF': 'https://raw.githubusercontent.com/google/fonts/main/ofl/arefruqaa/ArefRuqaa-Regular.ttf',
    'Cairo_OFL': 'https://raw.githubusercontent.com/google/fonts/main/ofl/cairo/OFL.txt',
    'Cairo_TTF': 'https://raw.githubusercontent.com/google/fonts/main/ofl/cairo/Cairo%5Bslnt%2Cwght%5D.ttf',
    'Amiri_OFL': 'https://raw.githubusercontent.com/google/fonts/main/ofl/amiri/OFL.txt',
    'Amiri_TTF': 'https://raw.githubusercontent.com/google/fonts/main/ofl/amiri/Amiri-Regular.ttf',
    'InstrumentSerif_OFL': 'https://raw.githubusercontent.com/google/fonts/main/ofl/instrumentserif/OFL.txt',
    'InstrumentSerif_TTF': 'https://raw.githubusercontent.com/google/fonts/main/ofl/instrumentserif/InstrumentSerif-Regular.ttf',
    'SpaceGrotesk_OFL': 'https://raw.githubusercontent.com/google/fonts/main/ofl/spacegrotesk/OFL.txt',
    'SpaceGrotesk_TTF': 'https://raw.githubusercontent.com/google/fonts/main/ofl/spacegrotesk/SpaceGrotesk%5Bwght%5D.ttf',
}
for k, u in URLS.items():
    try:
        req = urllib.request.Request(u, method='HEAD', headers={'User-Agent': 'zkr-m5/0.1'})
        with urllib.request.urlopen(req, timeout=20) as r:
            print(f"{k}: {r.status} len={r.headers.get('Content-Length')} ct={r.headers.get('Content-Type')}")
    except Exception as e:
        print(f"{k}: ERR {str(e)[:90]}")
