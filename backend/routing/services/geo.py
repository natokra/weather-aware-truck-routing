"""Geometry helpers: distances, interpolation along a polyline."""
import bisect
import math

EARTH_MI = 3958.8


def haversine(a, b) -> float:
    """Miles between two (lat, lon) points."""
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * EARTH_MI * math.asin(math.sqrt(h))


def cumulative_miles(line) -> list:
    out = [0.0]
    for p, q in zip(line, line[1:]):
        out.append(out[-1] + haversine(p, q))
    return out


def point_at(line, cum, miles):
    """(lat, lon) at `miles` along the line."""
    miles = max(0.0, min(miles, cum[-1]))
    i = bisect.bisect_right(cum, miles) - 1
    i = min(i, len(line) - 2)
    seg = cum[i + 1] - cum[i]
    t = 0 if seg == 0 else (miles - cum[i]) / seg
    return (line[i][0] + (line[i + 1][0] - line[i][0]) * t, line[i][1] + (line[i + 1][1] - line[i][1]) * t)


def sample_distances(total: float, step: float) -> list:
    d = [i * step for i in range(int(total // step) + 1)]
    if total - d[-1] > 1e-6:
        d.append(total)
    return d


def overlap_ratio(a, b, tol_mi=1.5, n=40) -> float:
    """Share of n points sampled on `a` that lie within tol_mi of polyline `b` (vertex-based)."""
    ca = cumulative_miles(a)
    hits = 0
    for k in range(n):
        p = point_at(a, ca, ca[-1] * k / (n - 1))
        if min(haversine(p, q) for q in b[:: max(1, len(b) // 400)]) <= tol_mi:
            hits += 1
    return hits / n
