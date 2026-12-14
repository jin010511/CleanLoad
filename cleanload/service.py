"""Service layer for the web dashboard and the JSON API."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import features
from .model import RiskModel
from .routing import PlanStop, plan_day
from .sim import DEPOT, MRF, PRESORT, ROOT, TICKET, compare, compare_ensemble, load_data, season, simulate

RISK_CUT = 0.80
SNAPSHOT_WEEKS = 2


@lru_cache(maxsize=1)
def overview() -> dict:
    """Headline numbers: mean of ten independent 12-week runs, with the spread."""
    e = compare_ensemble(10)
    base, clean, d = e["baseline"], e["cleanload"], e["delta"]
    return {
        "baseline": base, "cleanload": clean,
        "delta": {
            "km_pct": d["km"]["mean"], "hours_pct": d["hours"]["mean"],
            "recycled_t_pct": d["recycled_t"]["mean"], "rejected_t_pct": d["rejected_t"]["mean"],
            "cost_pct": d["cost"]["mean"], "co2_pct": d["co2"]["mean"],
            "recycled_t": d["recycled_t_abs"]["mean"],
            "cost_krw": int(clean["cost_krw"] - base["cost_krw"]),
        },
        "spread": d, "runs": e["runs"],
        "positive_recycled_runs": e["positive_recycled_runs"],
    }


@lru_cache(maxsize=1)
def metrics() -> dict:
    return json.loads((ROOT / "data" / "metrics.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _model() -> RiskModel:
    return RiskModel.load(ROOT / "data" / "model.json")


@lru_cache(maxsize=1)
def _snapshot():
    """State after two simulated weeks, used to show one realistic morning."""
    result = simulate("cleanload", weeks=SNAPSHOT_WEEKS, capture_state=True)
    return result["state"]


def stops_snapshot() -> list[dict]:
    stops, _ = load_data()
    state = _snapshot()
    model = _model()
    out = []
    for s in stops:
        hist = state["history"].get(s["stop_id"], [])[-8:]
        gap = max(0.5, (state["last_day"] - hist[-1]["week"] * 7) / 7) if hist else 4.0
        x = features.build(s, hist, gap)
        out.append({
            "stop_id": s["stop_id"], "name": s["name"], "type": s["type"],
            "x": s["x"], "y": s["y"], "capacity_kg": s["capacity_kg"],
            "risk": round(model.predict_proba(x), 3),
            "last_contamination": round(hist[-1]["contamination"], 3) if hist else None,
            "weeks_since_audit": round(gap, 1),
            "explain": model.explain(x, 3),
        })
    return out


def sample_day() -> dict:
    """The plan for the morning after the simulated snapshot."""
    stops, _ = load_data()
    state = _snapshot()
    model = _model()
    due, rows = [], []
    for s in stops:
        hist = state["history"].get(s["stop_id"], [])[-8:]
        gap = max(0.5, (state["last_day"] + 1 - hist[-1]["week"] * 7) / 7) if hist else 4.0
        x = features.build(s, hist, gap)
        risk = model.predict_proba(x)
        # one more night of generation since the snapshot was taken
        fill = min(state["fill"][s["stop_id"]]
                   + s["base_rate_kg_day"] * season(state["last_week"] + 1),
                   s["capacity_kg"] * 1.14)
        is_due = fill >= s["capacity_kg"] * TICKET["threshold_fill"]
        rows.append({**s, "risk": risk, "fill_kg": fill, "due": is_due,
                     "explain": model.explain(x, 3),
                     "weeks_since_audit": round(gap, 1),
                     "last_contamination": round(hist[-1]["contamination"], 3) if hist else None})
        if is_due:
            due.append(PlanStop(s["stop_id"], s["x"], s["y"], fill, risk, s["type"]))
    routes, _ = plan_day(due, DEPOT, MRF, PRESORT, TICKET["truck_capacity_kg"], risk_cut=RISK_CUT)
    by_id = {s["stop_id"]: s for s in rows}
    return {
        "day": state["last_day"] + 1,
        "depot": {"x": DEPOT[0], "y": DEPOT[1], "name": "MRF / yard"},
        "presort": {"x": PRESORT[0], "y": PRESORT[1], "name": "Pre-sort"},
        "bounds": {"w_max": 2400, "h_max": 2000},
        "stops": [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in s.items()}
                  for s in rows],
        "routes": [{
            "id": f"R{i + 1:02d}", "clean": r.clean, "load_kg": round(r.load_kg, 1),
            "km": round(r.distance_m / 1000, 2), "minutes": round(r.minutes, 1),
            "stop_ids": r.ids(),
            "path": [{"x": DEPOT[0], "y": DEPOT[1]}]
                    + [{"x": by_id[i]["x"], "y": by_id[i]["y"]} for i in r.ids()]
                    + [{"x": (MRF if r.clean else PRESORT)[0], "y": (MRF if r.clean else PRESORT)[1]}],
        } for i, r in enumerate(routes)],
        "summary": {
            "due_stops": len(due),
            "clean_routes": sum(1 for r in routes if r.clean),
            "presort_routes": sum(1 for r in routes if not r.clean),
            "clean_t": round(sum(r.load_kg for r in routes if r.clean) / 1000, 2),
            "presort_t": round(sum(r.load_kg for r in routes if not r.clean) / 1000, 2),
            "km": round(sum(r.distance_m for r in routes) / 1000, 1),
        },
    }


def audit_priority(n: int = 8) -> list[dict]:
    return sorted(stops_snapshot(), key=lambda r: -r["risk"])[:n]


# --- exports: the same plan, in the format a dispatch system or a spreadsheet takes ----

ROUTE_COLUMNS = ["day", "route_id", "facility", "stop_order", "stop_id", "name", "type",
                 "fill_kg", "risk", "route_load_kg", "route_km", "route_minutes"]
QUEUE_COLUMNS = ["rank", "stop_id", "name", "type", "risk", "weeks_since_audit",
                 "last_contamination", "top_reason", "second_reason"]


def _csv(rows: list[dict], columns: list[str]) -> str:
    import csv
    import io

    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=columns, extrasaction="ignore", lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow(r)
    return buf.getvalue()


def route_sheet_rows(plan: dict | None = None) -> list[dict]:
    """One row per stop served, with the route it belongs to and where that load tips."""
    plan = plan or sample_day()
    rows = []
    for route in plan["routes"]:
        for order, sid in enumerate(route["stop_ids"], start=1):
            stop = next(s for s in plan["stops"] if s["stop_id"] == sid)
            rows.append({
                "day": plan["day"],
                "route_id": route["id"],
                "facility": "MRF" if route["clean"] else "pre-sort",
                "stop_order": order,
                "stop_id": sid,
                "name": stop["name"],
                "type": stop["type"],
                "fill_kg": round(stop["fill_kg"], 1),
                "risk": stop["risk"],
                "route_load_kg": route["load_kg"],
                "route_km": route["km"],
                "route_minutes": route["minutes"],
            })
    return rows


def route_sheet_csv(plan: dict | None = None) -> str:
    return _csv(route_sheet_rows(plan), ROUTE_COLUMNS)


def audit_queue_rows(n: int = 24) -> list[dict]:
    rows = []
    for rank, r in enumerate(audit_priority(n), start=1):
        why = r.get("explain") or []
        rows.append({
            "rank": rank, "stop_id": r["stop_id"], "name": r["name"], "type": r["type"],
            "risk": r["risk"], "weeks_since_audit": r.get("weeks_since_audit"),
            "last_contamination": r.get("last_contamination"),
            "top_reason": why[0]["feature"] if len(why) > 0 else "",
            "second_reason": why[1]["feature"] if len(why) > 1 else "",
        })
    return rows


def audit_queue_csv(n: int = 24) -> str:
    return _csv(audit_queue_rows(n), QUEUE_COLUMNS)
