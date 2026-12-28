# Weather-Aware Truck Routing

React + Django app that generates three routes between two US locations, samples the forecast at the
time the truck will actually reach each checkpoint, scores weather risk against the load, and recommends
the safest route. A map shows all routes, checkpoints and a 0-48h weather heatmap.

## Run locally
```bash
# backend (Python 3.10+)
cd backend && python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt -r requirements.txt
python manage.py runserver 8000        # tests: pytest

# frontend
cd frontend && npm install && npm run dev   # tests: npm test; http://localhost:5173, API at VITE_API_URL (default http://localhost:8000)
```
No API keys needed.

## How it works
- **Routing**: public OSRM, `alternatives=3`. If OSRM returns fewer than 3 distinct routes, extra candidates are
  routed via waypoints offset perpendicular to the straight line and kept only if <80% overlap with existing ones.
  OSRM has a car profile, so durations get a 10% truck factor (`TRUCK_TIME_FACTOR`).
- **Geocoding**: Photon (OpenStreetMap), restricted to the continental US.
- **Weather**: Open-Meteo hourly wind (mph), rain and snowfall (in/hr), batched and cached 30 min.
- **Checkpoints**: every 10/25/50 mi (user's choice). ETA = departure + route duration x (distance share). The
  forecast hour used is the one nearest to that ETA.
- **Risk** (`backend/routing/services/risk.py`): worst of wind/rain/snow using the PDF table, then load rules
  (>=55 mph No Travel; 45-54 mph and >30,000 lb No Travel; 35-44 mph and >40,000 lb at least Severe).
- **Recommendation**: each checkpoint "owns" the miles halfway to its neighbours. Routes are ranked by No Travel
  miles, Severe miles, High miles, average risk (mile-weighted, 0-4), then travel time.
- **Heatmap**: `/api/heatmap` returns the risk level for ~every 20 mi along all routes for hours 0-48 in one call;
  the slider only swaps a property on a static GeoJSON source client-side, so scrubbing is instant.

## Assumptions and tradeoffs
- Range boundaries shared by the PDF table (e.g. rain 0.25) belong to the higher level; rain/snow No Travel is strictly ">" so 1.00 / 3.0 stay Severe.
- No Travel is ranked before Severe (a route you cannot drive is worse than a severe one). Severe/High miles within the same 5-mile bucket count as a tie so time can break it; otherwise tiny differences would make travel time irrelevant.
- Wind uses sustained 10 m speed, not gusts.
- Checkpoints outside the forecast window (now+15 days) have no risk; the UI flags the covered share.
- Open-Meteo's free tier is rate limited. Weather is fetched once per analysis for all routes, deduplicated on a ~0.1 deg grid (coarsened to 0.25/0.5 deg only when a very long trip would need >300 lookups), cached 30 min, with retry on HTTP 429. Responses are gzipped and route geometry is thinned to <=1,500 points.
- Heatmap risk uses the entered load; intensity is a density blend of nearby points, not a measured field.
- Public OSRM/Photon demo servers are rate-limited; swap `OSRM_URL` / `PHOTON_URL` for self-hosted ones in production.
- Not done: user accounts, saved trips, truck-specific restrictions (height/weight bridges, hazmat).

## Deploy (both on Vercel)
- Live app: https://weather-aware-truck-routing-lilac.vercel.app
- API: https://weather-aware-truck-routing-api-beryl.vercel.app (Vercel auto-detects Django; root directory `backend`;
  env `DEBUG=0`, `SECRET_KEY`, `CORS_ORIGIN_REGEX=^https://.*\.vercel\.app$`).
- Frontend: root directory `frontend`, env `VITE_API_URL=<API url>`.
- Caveat: the response cache is in-memory per serverless instance, so it is warm only while an instance lives.
