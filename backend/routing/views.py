from datetime import timezone

from django.utils.dateparse import parse_datetime
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .services import analysis, providers


def _bad(msg):
    return Response({"error": msg}, status=400)


@api_view(["GET"])
def geocode(request):
    q = request.query_params.get("q", "").strip()
    return Response(providers.geocode(q) if len(q) >= 3 else [])


def _coord(v):
    lat, lon = float(v["lat"]), float(v["lon"])
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError
    return lat, lon


@api_view(["POST"])
def analyze(request):
    d = request.data
    try:
        origin, dest = _coord(d["origin"]), _coord(d["destination"])
        load = float(d["load_lb"])
        step = int(d.get("interval_miles", 25))
        depart = parse_datetime(d["departure_time"])
        assert depart is not None and load >= 0 and step in (10, 25, 50)
    except (KeyError, TypeError, ValueError, AssertionError):
        return _bad("origin, destination ({lat,lon}), departure_time (ISO), load_lb >= 0 and interval_miles in 10/25/50 are required")
    if depart.tzinfo is None:
        depart = depart.replace(tzinfo=timezone.utc)
    if not providers.forecast_window_ok(depart):
        return _bad("Departure must be within the available forecast window (now to +15 days).")
    return Response(analysis.analyze(origin, dest, depart.astimezone(timezone.utc), load, step))


@api_view(["POST"])
def heatmap(request):
    try:
        pts = [(float(a), float(b)) for a, b in request.data["points"]][:300]
        load = float(request.data.get("load_lb", 0))
    except (KeyError, TypeError, ValueError):
        return _bad("points [[lat, lon], ...] required")
    return Response(analysis.heatmap(pts, load))
