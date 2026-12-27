# Loom outline (5-10 min)
1. (0:30) Problem + stack: React/Vite/MapLibre, Django/DRF, Open-Meteo, OSRM. No keys.
2. (1:30) Demo: Chicago -> Denver, 42,000 lb, depart tomorrow. Show three routes, cards, recommended badge and reason.
3. (1:30) Checkpoints: hover a point (mile, ETA, wind/rain/snow, risk). Switch interval 10/25/50.
4. (1:30) Heatmap: drag 0-48h slider, toggle it. Explain prefetch-once, swap-properties-only for smoothness.
5. (2:00) Code: risk.py + boundary tests, load rules, ETA-based forecast lookup, recommend.py ranking and 5-mile bucket.
6. (1:00) Tradeoffs: car-profile OSRM + 10% factor, gusts not used, demo-server limits, what I'd do next.
