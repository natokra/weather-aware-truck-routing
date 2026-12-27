"""Third-party API clients: OSRM (routing), Photon (geocoding), Open-Meteo (weather)."""
import math
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import requests
from django.conf import settings
from django.core.cache import cache

from .geo import haversine, overlap_ratio

TIMEOUT = 20
M_PER_MI = 1609.344
UA = {"User-Agent": "weather-aware-truck-routing/1.0"}


class UpstreamError(Exception):
    """A third-party API failed; surfaced to the client as 502."""


def _get(url, **params):
    for attempt in range(3):
        try:
            r = requests.get(url, params=params, timeout=TIMEOUT, headers=UA)
            if r.status_code == 429 and attempt < 2:  # free-tier rate limit: back off and retry
                time.sleep(1.5 * (attempt + 1))
                continue
            r.raise_for_status()
            return r.json()
        except (requests.RequestException, ValueError) as e:
            raise UpstreamError(f"{url.split('/')[2]}: {e}") from None


# ---------- geocoding ----------
def geocode(q: str, limit=6) -> list:
    data = _get(f"{settings.PHOTON_URL}/api", q=q, limit=limit, lang="en", bbox="-125,24,-66,50")
    out = []
    for f in data.get("features", []):
        p, (lon, lat) = f["properties"], f["geometry"]["coordinates"]
        label = ", ".join(dict.fromkeys(x for x in (p.get("name"), p.get("city"), p.get("state")) if x))
        out.append({"label": label, "lat": lat, "lon": lon})
    return out


# ---------- routing ----------
def _osrm(coords, alternatives):
    path = ";".join(f"{lon},{lat}" for lat, lon in coords)
    d = _get(f"{settings.OSRM_URL}/route/v1/driving/{path}", alternatives=alternatives,
             overview="full", geometries="geojson", steps="true")
    if d.get("code") != "Ok":
        raise UpstreamError(f"OSRM: {d.get('code')}")
    return d["routes"]


def _via_name(route) -> str:
    """Main roads of a route: the two names/refs covering the most distance."""
    dist = {}
    for leg in route["legs"]:
        for s in leg["steps"]:
            n = s.get("ref") or s.get("name")
            if n:
                dist[n.split(";")[0]] = dist.get(n.split(";")[0], 0) + s["distance"]
    top = sorted(dist, key=dist.get, reverse=True)[:2]
    return "via " + ", ".join(top) if top else "Direct route"


def _to_route(r):
    return {
        "line": [(lat, lon) for lon, lat in r["geometry"]["coordinates"]],
        "miles": r["distance"] / M_PER_MI,
        # OSRM's profile is for cars; trucks are governed/slower, so add 10%. shortcut: flat factor.
        "hours": r["duration"] / 3600 * settings.TRUCK_TIME_FACTOR,
        "summary": _via_name(r),
    }


def get_routes(origin, dest, n=3) -> list:
    """Up to n distinct routes: OSRM alternatives, topped up with detours via offset waypoints."""
    found = [_to_route(r) for r in _osrm([origin, dest], 3)]
    if len(found) < n:
        mid = ((origin[0] + dest[0]) / 2, (origin[1] + dest[1]) / 2)
        span = haversine(origin, dest)
        # perpendicular unit vector (in degrees) to the origin->dest direction
        dy, dx = dest[0] - origin[0], dest[1] - origin[1]
        norm = math.hypot(dx, dy) or 1
        px, py = -dy / norm, dx / norm
        for frac in (0.12, 0.25):
            for sign in (1, -1):
                if len(found) >= n:
                    break
                deg = span / 69 * frac
                via = (mid[0] + sign * py * deg, mid[1] + sign * px * deg)
                try:
                    cand = _to_route(_osrm([origin, via, dest], "false")[0])
                except UpstreamError:
                    continue
                if cand["miles"] > found[0]["miles"] * 1.6:
                    continue  # absurd detour
                if all(overlap_ratio(cand["line"], f["line"]) < 0.8 for f in found):
                    found.append(cand)
    return found[:n]


# ---------- weather ----------
HOURLY = "wind_speed_10m,rain,snowfall"


def _weather_batch(points, start, end):
    """Open-Meteo for many points at once. Returns list of {times, wind, rain, snow} (UTC)."""
    lat = ",".join(f"{p[0]:.2f}" for p in points)
    lon = ",".join(f"{p[1]:.2f}" for p in points)
    d = _get(settings.OPEN_METEO_URL, latitude=lat, longitude=lon, hourly=HOURLY,
             wind_speed_unit="mph", precipitation_unit="inch", timezone="GMT",
             start_date=start.isoformat(), end_date=end.isoformat())
    d = d if isinstance(d, list) else [d]
    out = []
    for loc in d:
        h = loc["hourly"]
        out.append({
            "times": [datetime.fromisoformat(t).replace(tzinfo=timezone.utc) for t in h["time"]],
            "wind": [v or 0 for v in h["wind_speed_10m"]],
            "rain": [v or 0 for v in h["rain"]],
            "snow": [v or 0 for v in h["snowfall"]],
        })
    return out


def forecast_series(points, start: datetime, end: datetime, chunk=40) -> list:
    """Hourly series per point covering [start, end]. Cached 30 min per rounded point+range."""
    s, e = start.date(), end.date()
    keys = [f"wx:{p[0]:.2f}:{p[1]:.2f}:{s}:{e}" for p in points]
    res = cache.get_many(keys)
    missing = []
    for k, p in zip(keys, points):
        if k not in res and (k, p) not in missing:
            missing.append((k, p))
    parts = [missing[i:i + chunk] for i in range(0, len(missing), chunk)]
    with ThreadPoolExecutor(max_workers=2) as pool:
        batches = list(pool.map(lambda part: _weather_batch([p for _, p in part], s, e), parts))
    for part, got in zip(parts, batches):
        for (k, _), series in zip(part, got):
            res[k] = series
            cache.set(k, series, 1800)
    return [res[k] for k in keys]


def value_at(series, when: datetime):
    """Nearest-hour (wind, rain, snow) or None if `when` is outside the series."""
    t0 = series["times"][0]
    i = round((when - t0).total_seconds() / 3600)
    if not 0 <= i < len(series["times"]):
        return None
    return series["wind"][i], series["rain"][i], series["snow"][i]


def forecast_window_ok(when: datetime) -> bool:
    now = datetime.now(timezone.utc)
    return now - timedelta(days=1) <= when <= now + timedelta(days=15)
