from datetime import datetime, timedelta, timezone

import pytest

from routing.services import analysis
from routing.services.risk import Risk, classify, classify_rain, classify_snow, classify_wind


@pytest.mark.parametrize("fn,val,exp", [
    (classify_wind, 24.9, Risk.LOW), (classify_wind, 25, Risk.MODERATE), (classify_wind, 34.9, Risk.MODERATE),
    (classify_wind, 35, Risk.HIGH), (classify_wind, 45, Risk.SEVERE), (classify_wind, 54.9, Risk.SEVERE),
    (classify_wind, 55, Risk.NO_TRAVEL),
    (classify_rain, 0.09, Risk.LOW), (classify_rain, 0.10, Risk.MODERATE), (classify_rain, 0.25, Risk.HIGH),
    (classify_rain, 0.50, Risk.SEVERE), (classify_rain, 1.00, Risk.SEVERE), (classify_rain, 1.01, Risk.NO_TRAVEL),
    (classify_snow, 0.49, Risk.LOW), (classify_snow, 0.5, Risk.MODERATE), (classify_snow, 1.0, Risk.HIGH),
    (classify_snow, 2.0, Risk.SEVERE), (classify_snow, 3.0, Risk.SEVERE), (classify_snow, 3.01, Risk.NO_TRAVEL),
])
def test_thresholds(fn, val, exp):
    assert fn(val) == exp


def test_worst_condition_wins():
    assert classify(10, 0.3, 0.6, 0) == Risk.HIGH


@pytest.mark.parametrize("wind,load,exp", [
    (55, 0, Risk.NO_TRAVEL), (60, 1000, Risk.NO_TRAVEL),
    (45, 30_000, Risk.SEVERE), (45, 30_001, Risk.NO_TRAVEL), (54, 50_000, Risk.NO_TRAVEL),
    (35, 40_000, Risk.HIGH), (35, 40_001, Risk.SEVERE), (44, 45_000, Risk.SEVERE),
    (30, 80_000, Risk.MODERATE),
])
def test_load_rules(wind, load, exp):
    assert classify(wind, 0, 0, load) == exp


def test_load_rule_never_lowers_risk():
    assert classify(40, 0.6, 0, 50_000) == Risk.SEVERE  # rain already severe
    assert classify(40, 2.0, 0, 50_000) == Risk.NO_TRAVEL


def m(nt=0, sev=0, high=0, avg=1.0, hrs=10):
    return {"no_travel_miles": nt, "severe_miles": sev, "high_miles": high, "avg_risk": avg, "hours": hrs}


def test_ranking_order():
    assert analysis.recommend([m(sev=50), m(sev=0, high=100), m(sev=0, high=20, hrs=20)]) == 2
    assert analysis.recommend([m(nt=40), m(sev=100)]) == 1  # No Travel is worse than Severe
    assert analysis.recommend([m(avg=1.5, hrs=5), m(avg=1.0, hrs=9)]) == 1
    assert analysis.recommend([m(hrs=9), m(hrs=7)]) == 1


def test_small_differences_fall_through_to_time():
    assert analysis.recommend([m(sev=2, hrs=10), m(sev=0, hrs=8)]) == 1  # same 5-mi bucket -> faster wins... both bucket 0
    assert analysis.recommend([m(sev=2, hrs=12), m(sev=1, hrs=8)]) == 1


def test_checkpoints_eta_and_segments():
    line = [(40.0, -100.0), (40.0, -98.0)]  # ~106 mi
    route = {"line": line, "hours": 2.0}
    dep = datetime(2026, 1, 1, tzinfo=timezone.utc)
    cps, total = analysis.build_checkpoints(route, dep, 25)
    assert [c["mile"] for c in cps][:3] == [0, 25, 50]
    assert cps[-1]["mile"] == round(total, 1)
    assert cps[0]["eta"] == dep and cps[-1]["eta"] == dep + timedelta(hours=2)
    assert sum(c["segment_miles"] for c in cps) == pytest.approx(total)


# ---- integration: analyze() with mocked providers ----
from django.test import override_settings  # noqa: E402
from routing.services import providers  # noqa: E402


def _line(lat0):
    return [(lat0, -100.0 + i * 0.1) for i in range(0, 21)]  # ~106 mi east-west


def test_analyze_prefers_calmer_route(monkeypatch):
    dep = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    routes = [{"line": _line(40.0), "hours": 2.0, "summary": "via A"}, {"line": _line(41.0), "hours": 2.5, "summary": "via B"}]
    monkeypatch.setattr(providers, "get_routes", lambda o, d, n=3: routes)

    def fake_series(points, start, end, chunk=40):
        n = int((end - start).total_seconds() // 3600) + 1
        times = [start.replace(minute=0, second=0, microsecond=0) + timedelta(hours=i) for i in range(n)]
        # route A (lat 40) is windy (50 mph), route B (lat 41) calm
        return [{"times": times, "wind": [50.0 if abs(p[0] - 40.0) < 0.5 else 5.0] * n, "rain": [0] * n, "snow": [0] * n}
                for p in points]

    monkeypatch.setattr(providers, "forecast_series", fake_series)
    res = analysis.analyze((40.0, -100.0), (40.0, -98.0), dep, 20_000, 25)
    assert res["recommended_id"] == 1
    a, b = (r["metrics"] for r in res["routes"])
    assert a["severe_miles"] > 100 and b["severe_miles"] == 0
    assert "Severe" in res["reason"]
    # heavy load turns the same wind into No Travel
    heavy = analysis.analyze((40.0, -100.0), (40.0, -98.0), dep, 50_000, 25)
    assert heavy["routes"][0]["metrics"]["no_travel_miles"] > 100


def test_analyze_endpoint_validation(client):
    r = client.post("/api/analyze", {"origin": {"lat": 1, "lon": 1}}, content_type="application/json")
    assert r.status_code == 400
    r = client.post("/api/analyze", {"origin": {"lat": 1, "lon": 1}, "destination": {"lat": 2, "lon": 2},
                                     "departure_time": "2020-01-01T00:00:00Z", "load_lb": 1000}, content_type="application/json")
    assert r.status_code == 400  # outside forecast window
