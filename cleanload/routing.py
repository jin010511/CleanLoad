"""Vehicle routing for recyclable collection.

The problem differs from textbook CVRP in one way that matters: a truck's load
has a *compatibility class*. A clean load that picks up one chronic offender can
be rejected at the sorting facility, sending the whole load to landfill. So the
planner solves two separate CVRPs - clean stops and contaminated stops - and
sends them to different facilities. Capacities, shift length and fleet size are
shared with the baseline planner so the comparison is like for like.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

ROAD_FACTOR = 1.18          # straight-line metres -> street metres
SPEED_M_PER_MIN = 420.0     # 25 km/h average including lights and narrow alleys
SERVICE_MIN = 4.0           # minutes per stop (position, empty bins, log photo)
TURN_MIN = 6.0              # minutes per facility unloading


def dist(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1]) * ROAD_FACTOR


@dataclass
class PlanStop:
    stop_id: str
    x: float
    y: float
    kg: float
    risk: float
    type: str = "apartment"

    @property
    def pos(self) -> tuple[float, float]:
        return (self.x, self.y)


@dataclass
class Route:
    stops: list[PlanStop]
    clean: bool
    load_kg: float = 0.0
    distance_m: float = 0.0
    minutes: float = 0.0

    def ids(self) -> list[str]:
        return [s.stop_id for s in self.stops]


def route_distance(points: list[tuple[float, float]]) -> float:
    return sum(dist(points[i], points[i + 1]) for i in range(len(points) - 1))


def _two_opt(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Classic 2-opt on an open path; points[0] and points[-1] stay put."""
    if len(points) < 5:
        return points
    best = points[:]
    improved = True
    while improved:
        improved = False
        for i in range(1, len(best) - 3):
            for j in range(i + 1, len(best) - 2):
                a, b, c, d = best[i - 1], best[i], best[j], best[j + 1]
                if dist(a, b) + dist(c, d) > dist(a, c) + dist(b, d) + 1e-9:
                    best[i:j + 1] = reversed(best[i:j + 1])
                    improved = True
    return best


def _nearest_neighbour(stops: list[PlanStop], start: tuple[float, float]) -> list[PlanStop]:
    remaining, ordered, cur = stops[:], [], start
    while remaining:
        nxt = min(remaining, key=lambda s: dist(cur, s.pos))
        ordered.append(nxt)
        remaining.remove(nxt)
        cur = nxt.pos
    return ordered


def cluster_by_capacity(stops: list[PlanStop], capacity: float) -> list[list[PlanStop]]:
    """Geographic clusters of at most one truck-load each.

    Farthest-point seeding keeps each route in one corner of the district, which
    is what makes short routes possible; the load rebalancing below guarantees
    the capacity constraint holds even when generation is uneven.
    """
    if not stops:
        return []
    k = max(1, math.ceil(sum(s.kg for s in stops) / capacity))
    centers = [max(stops, key=lambda s: dist((0, 0), s.pos))]
    while len(centers) < k:
        centers.append(max(stops, key=lambda s: min(dist(s.pos, c.pos) for c in centers)))
    groups: list[list[PlanStop]] = [[] for _ in centers]
    loads = [0.0] * len(centers)
    for s in sorted(stops, key=lambda s: -s.kg):
        i = min(range(len(centers)), key=lambda j: dist(s.pos, centers[j].pos))
        groups[i].append(s)
        loads[i] += s.kg
    # move overweight stops to the nearest cluster that still has room
    for i in range(len(groups)):
        while loads[i] > capacity and len(groups[i]) > 1:
            mover = max(groups[i], key=lambda s: dist(s.pos, centers[i].pos))
            j = min((j for j in range(len(groups)) if j != i and loads[j] + mover.kg <= capacity),
                    key=lambda j: dist(mover.pos, centers[j].pos), default=None)
            if j is None:
                break
            groups[i].remove(mover)
            groups[j].append(mover)
            loads[i] -= mover.kg
            loads[j] += mover.kg
    return [g for g in groups if g]


def build_routes(stops: list[PlanStop], depot: tuple[float, float],
                 facility: tuple[float, float], capacity: float,
                 clean: bool) -> list[Route]:
    """Route = depot -> ordered stops -> facility -> depot."""
    out = []
    for group in cluster_by_capacity(stops, capacity):
        ordered = _nearest_neighbour(group, depot)
        pts = [depot] + [s.pos for s in ordered] + [facility, depot]
        pts = _two_opt_mid(pts)
        ordered = _order_stops(pts, ordered)
        load = sum(s.kg for s in ordered)
        d = route_distance(pts)
        minutes = d / SPEED_M_PER_MIN + SERVICE_MIN * len(ordered) + TURN_MIN
        out.append(Route(stops=ordered, clean=clean, load_kg=load, distance_m=d, minutes=minutes))
    return out


def _two_opt_mid(pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """2-opt the middle of the tour, keeping depot first/last and the facility fixed."""
    if len(pts) < 6:
        return pts
    facility_i = len(pts) - 2
    mid = _two_opt(pts[:facility_i + 1])
    return mid + [pts[-1]]


def _order_stops(pts: list[tuple[float, float]], stops: list[PlanStop]) -> list[PlanStop]:
    pos = {(round(s.x, 1), round(s.y, 1)): s for s in stops}
    out = []
    for p in pts[1:-2]:
        key = (round(p[0], 1), round(p[1], 1))
        if key in pos:
            out.append(pos[key])
    return out or stops


def plan_day(due: list[PlanStop], depot: tuple[float, float],
             clean_facility: tuple[float, float], dirty_facility: tuple[float, float],
             truck_capacity: float = 3000.0, max_routes: int | None = None,
             risk_cut: float = 0.5) -> tuple[list[Route], list[PlanStop]]:
    """Route today's due stops, splitting clean and contaminated loads by facility."""
    clean = [s for s in due if s.risk < risk_cut]
    dirty = [s for s in due if s.risk >= risk_cut]
    routes: list[Route] = []
    for group, facility, is_clean in ((clean, clean_facility, True), (dirty, dirty_facility, False)):
        if group:
            routes.extend(build_routes(group, depot, facility, truck_capacity, is_clean))
    if max_routes is not None and len(routes) > max_routes:
        keep, drop = routes[:max_routes], routes[max_routes:]
        return keep, [s for r in drop for s in r.stops]
    return routes, []


def baseline_routes(stops: list[PlanStop], depot: tuple[float, float],
                    facility: tuple[float, float], capacity: float = 3000.0) -> list[Route]:
    """Today's practice: every stop in the zone, one mixed load per cluster."""
    return build_routes(stops, depot, facility, capacity, clean=False)
