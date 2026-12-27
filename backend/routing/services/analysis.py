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


def score_checkpoints(cps, load_lb):
    """Attach weather + risk to each checkpoint using the forecast at its own ETA."""
    last = cps[-1]["eta"]
    first = cps[0]["eta"]
    if not providers.forecast_window_ok(first) or not providers.forecast_window_ok(last):
        for c in cps:
            c.update(wind=None, rain=None, snow=None, risk=None)
        return False
    series = providers.forecast_series([(c["lat"], c["lon"]) for c in cps],
                                       first - timedelta(hours=1), last + timedelta(hours=1))
    for c, s in zip(cps, series):
        v = providers.value_at(s, c["eta"])
        if v is None:
            c.update(wind=None, rain=None, snow=None, risk=None)
        else:
            c.update(wind=v[0], rain=v[1], snow=v[2], risk=classify(*v, load_lb))
    return True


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


def analyze(origin, dest, depart: datetime, load_lb: float, step: int) -> dict:
    routes = providers.get_routes(origin, dest)
    out, metrics = [], []
    for idx, r in enumerate(routes):
        cps, total = build_checkpoints(r, depart, step)
        score_checkpoints(cps, load_lb)
        m = summarize(cps, total, r["hours"])
        metrics.append(m)
        out.append({"id": idx, "summary": r["summary"], "geometry": [[lo, la] for la, lo in r["line"]],
                    "arrival": depart + timedelta(hours=r["hours"]), "metrics": m, "checkpoints": cps})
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
