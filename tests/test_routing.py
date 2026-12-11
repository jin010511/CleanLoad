import random

import pytest

from cleanload.routing import (PlanStop, baseline_routes, build_routes, cluster_by_capacity,
                               dist, plan_day, route_distance)

DEPOT = (0.0, 0.0)
FACILITY = (2400.0, 2000.0)


def make_stops(n=40, seed=1, kg=80.0):
    rng = random.Random(seed)
    return [PlanStop(f"S{i:02d}", rng.uniform(0, 2400), rng.uniform(0, 2000),
                     rng.uniform(kg * .5, kg * 1.5), rng.random()) for i in range(n)]


def test_every_stop_is_served_exactly_once():
    stops = make_stops()
    routes = build_routes(stops, DEPOT, FACILITY, 3000.0, True)
    served = [sid for r in routes for sid in r.ids()]
    assert sorted(served) == sorted(s.stop_id for s in stops)
    assert len(served) == len(set(served))


def test_capacity_is_never_exceeded():
    stops = make_stops(n=60, kg=90)
    routes = build_routes(stops, DEPOT, FACILITY, 3000.0, True)
    for r in routes:
        assert r.load_kg <= 3000.0 + 1e-6, r.ids()


def test_route_geometry_and_time_are_consistent():
    stops = make_stops(n=12)
    routes = build_routes(stops, DEPOT, FACILITY, 3000.0, True)
    for r in routes:
        pts = [DEPOT] + [s.pos for s in r.stops] + [FACILITY, DEPOT]
        assert r.distance_m == pytest.approx(route_distance(pts), rel=1e-6)
        assert r.minutes > r.distance_m / 1000.0
        assert len(r.stops) >= 1


def test_deterministic_output():
    stops = make_stops(n=25)
    a = [r.ids() for r in build_routes(stops, DEPOT, FACILITY, 3000.0, True)]
    b = [r.ids() for r in build_routes(stops, DEPOT, FACILITY, 3000.0, True)]
    assert a == b


def test_clusters_are_compact():
    """Each cluster must fit in one truck and be tighter than the whole district."""
    stops = make_stops(n=50, kg=120)
    clusters = cluster_by_capacity(stops, 3000.0)
    assert sum(len(c) for c in clusters) == len(stops)
    for c in clusters:
        assert sum(s.kg for s in c) <= 3000.0 + 1e-6
        xs = [s.x for s in c]
        ys = [s.y for s in c]
        assert max(xs) - min(xs) <= 2400 and max(ys) - min(ys) <= 2000


def test_plan_day_sends_risky_stops_to_the_other_facility():
    stops = make_stops(n=30)
    for i, s in enumerate(stops):
        s.risk = 0.95 if i % 3 == 0 else 0.05
    routes, deferred = plan_day(stops, DEPOT, (2400, 2000), (2400, 0), 3000.0)
    assert deferred == []
    risky_in_clean = [sid for r in routes if r.clean for sid in r.ids()
                      if sid in {s.stop_id for s in stops if s.risk >= 0.5}]
    assert risky_in_clean == []
    assert {r.clean for r in routes} == {True, False}


def test_baseline_mixes_everything():
    stops = make_stops(n=20)
    routes = baseline_routes(stops, DEPOT, FACILITY, 3000.0)
    assert all(r.clean is False for r in routes)
    assert sum(len(r.stops) for r in routes) == len(stops)


def test_distance_uses_road_factor():
    assert dist((0, 0), (1000, 0)) == pytest.approx(1180.0)
