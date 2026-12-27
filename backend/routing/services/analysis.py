"""Checkpoints, per-route metrics and the recommendation."""
from datetime import datetime, timedelta, timezone

from . import providers
from .geo import cumulative_miles, point_at, sample_distances
from .risk import Risk, classify

MILE_BUCKET = 5  # severe/high miles within the same 5-mile bucket count as a tie


def build_checkpoints(route, depart: datetime, step: int):
    """Checkpoints every `step` miles. ETA comes from the route's average speed (cumulative-distance share)."""
    line = route["line"]
    cum = cumulative_miles(line)
    total = cum[-1]
    dists = sample_distances(total, step)
    cps = []
    for i, d in enumerate(dists):
        lo = (dists[i - 1] + d) / 2 if i else 0.0
        hi = (d + dists[i + 1]) / 2 if i + 1 < len(dists) else total
        lat, lon = point_at(line, cum, d)
        eta = depart + timedelta(hours=route["hours"] * d / total) if total else depart
        cps.append({"mile": round(d, 1), "lat": lat, "lon": lon, "eta": eta, "segment_miles": hi - lo})
    return cps, total


MAX_LOOKUPS = 300  # keeps one analysis inside Open-Meteo's free-tier limits (600 location-calls/min)


def _snap(c, grid):
    return (round(round(c["lat"] / grid) * grid, 2), round(round(c["lon"] / grid) * grid, 2))


def _pick_grid(cps):
    """Finest grid (deg) whose unique lookup count fits MAX_LOOKUPS. Models are ~0.1-0.25 deg anyway."""
    for grid in (0.1, 0.25, 0.5):
        if len({_snap(c, grid) for c in cps}) <= MAX_LOOKUPS:
            return grid
    return 0.5


def score_all(cps_lists, load_lb):
    """Attach weather + risk to every checkpoint using the forecast at its own ETA (one deduped fetch)."""
    every = [c for cps in cps_lists for c in cps]
    first, last = min(c["eta"] for c in every), max(c["eta"] for c in every)
    for c in every:
        c.update(wind=None, rain=None, snow=None, risk=None)
    if not (providers.forecast_window_ok(first) and providers.forecast_window_ok(last)):
        return
    grid = _pick_grid(every)
    pts = list(dict.fromkeys(_snap(c, grid) for c in every))
    by_pt = dict(zip(pts, providers.forecast_series(pts, first - timedelta(hours=1), last + timedelta(hours=1))))
    for c in every:
        v = providers.value_at(by_pt[_snap(c, grid)], c["eta"])
        if v is not None:
            c.update(wind=v[0], rain=v[1], snow=v[2], risk=classify(*v, load_lb))


def summarize(cps, total, hours):
    mi = {r: 0.0 for r in Risk}
    weighted = 0.0
    known = 0.0
    for c in cps:
        if c["risk"] is not None:
            mi[c["risk"]] += c["segment_miles"]
            weighted += int(c["risk"]) * c["segment_miles"]
            known += c["segment_miles"]
    worst = max((c["risk"] for c in cps if c["risk"] is not None), default=None)
    return {
        "miles": total, "hours": hours,
        "no_travel_miles": mi[Risk.NO_TRAVEL], "severe_miles": mi[Risk.SEVERE],
        "high_miles": mi[Risk.HIGH], "moderate_miles": mi[Risk.MODERATE], "low_miles": mi[Risk.LOW],
        "avg_risk": weighted / known if known else None,
        "worst_risk": worst, "forecast_coverage": known / total if total else 0,
    }


def rank_key(m):
    b = lambda x: round(x / MILE_BUCKET)
    return (b(m["no_travel_miles"]), b(m["severe_miles"]), b(m["high_miles"]),
            round(m["avg_risk"] if m["avg_risk"] is not None else 9, 2), m["hours"])


def recommend(metrics: list) -> int:
    return min(range(len(metrics)), key=lambda i: rank_key(metrics[i]))


def explain(best, others) -> str:
    if not others:
        return "Only route available."
    o = min(others, key=rank_key)
    for k, name in (("no_travel_miles", "No Travel"), ("severe_miles", "Severe"), ("high_miles", "High")):
        if round(best[k] / MILE_BUCKET) < round(o[k] / MILE_BUCKET):
            return f"{best[k]:.0f} mi of {name} weather vs {o[k]:.0f} mi on the next best route."
    if best["avg_risk"] is not None and o["avg_risk"] is not None and round(best["avg_risk"], 2) < round(o["avg_risk"], 2):
        return "Same Severe/High exposure as the alternatives, but the lowest average risk."
    return "Weather risk is equivalent across routes; this one is the fastest."


def _thin(line, max_pts=1500):
    """Stride-decimate a polyline for the wire (keeps the last vertex); full resolution is not needed on screen."""
    k = -(-len(line) // max_pts)
    pts = line[::k]
    return pts if pts[-1] == line[-1] else pts + [line[-1]]


def analyze(origin, dest, depart: datetime, load_lb: float, step: int) -> dict:
    routes = providers.get_routes(origin, dest)
    built = [build_checkpoints(r, depart, step) for r in routes]
    score_all([cps for cps, _ in built], load_lb)
    metrics = [summarize(cps, total, r["hours"]) for r, (cps, total) in zip(routes, built)]
    out = [{"id": i, "summary": r["summary"], "geometry": [[round(lo, 5), round(la, 5)] for la, lo in _thin(r["line"])],
            "arrival": depart + timedelta(hours=r["hours"]), "metrics": m, "checkpoints": cps}
           for i, (r, (cps, _), m) in enumerate(zip(routes, built, metrics))]
    best = recommend(metrics)
    for i, o in enumerate(out):
        o["recommended"] = i == best
    return {"routes": out, "recommended_id": best,
            "reason": explain(metrics[best], [m for i, m in enumerate(metrics) if i != best]),
            "corridor": corridor_points(routes)}


def corridor_points(routes, step=20, grid=0.25):
    """Distinct points (~every `step` miles along every route, snapped to a grid) for the heatmap."""
    seen = {}
    for r in routes:
        cum = cumulative_miles(r["line"])
        for d in sample_distances(cum[-1], step):
            lat, lon = point_at(r["line"], cum, d)
            seen[(round(lat / grid) * grid, round(lon / grid) * grid)] = (lat, lon)
    return [list(p) for p in seen.values()]


def heatmap(points, load_lb, hours=49) -> dict:
    """Risk level per point for each hour from the current hour (0..48)."""
    start = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    series = providers.forecast_series([tuple(p) for p in points], start, start + timedelta(hours=hours))
    feats = []
    for p, s in zip(points, series):
        risk = []
        for h in range(hours):
            v = providers.value_at(s, start + timedelta(hours=h))
            risk.append(int(classify(*v, load_lb)) if v else 0)
        feats.append({"lat": p[0], "lon": p[1], "risk": risk})
    return {"start": start, "points": feats}
