# Phase 3 — Idle hardware benchmark status

| Field | Value |
| --- | --- |
| Date | 2026-12-30 |
| Decision | **Blocked by unrelated user work** — do not kill, terminate or modify those processes |
| Machine | HP EliteBook 845 G8 · Ryzen 5 PRO 5650U (6C/12T) · 15.3 GB RAM |

## Process inspection (read-only)

- 13 active `ffmpeg.exe` / `chrome-headless-shell.exe` processes belonging to `C:\Users\admin\Documents\My Videos\projects\zkr-ecommerce-explainer` (Remotion render).
- Average CPU utilization: **96%**; free RAM: **5.5 GB**; free C: **68.4 GB**.
- None of these processes were touched.

## Latest benchmark run under contention (`m1/scripts/frame_bench.py`, refreshed on `m2/core-pipeline`)

| Resolution | FPS | 60 s predicted capture |
| --- | --- | --- |
| Proxy 360×640 | 15.27 | 1.96 min |
| Draft 720×1280 | 10.01 | 3.00 min |
| Final 1080×1920 | 6.43 | 4.67 min |

- Peak RSS (Node+Chrome tree): **553.6 MB**; determinism: 3/3 perceptually identical (2/3 byte-identical SHA256, 1 within JPEG DCT rounding).
- Comparison vs M1 best (12.69 fps final): ~49% of idle/best throughput; vs M1 worst under contention (5.98 fps): +7.5%.
- M2 production clipped-alpha compositor measured **11.06–13.8 fps** at 1080×1920 on the 60 s acceptance output, outperforming full-frame capture by ~2×.

## Conclusion

All M1/M2 measurements are conservative under heavy unrelated load; the application still meets the ≤8 min 60 s final budget. A clean idle baseline requires the owner to pause the `My Videos` Remotion render and re-run `m1/scripts/frame_bench.py`.
