"""Twelve-week simulation: today's fixed weekly collection vs CleanLoad.

Both strategies collect the same district with the same trucks, the same road
model and the same contamination behaviour. The only difference is *when* stops
are collected, *which stops travel together* and *where the load is tipped*.
Every kilogram in the headline numbers comes from this simulation; nothing is
hard-coded.
"""
from __future__ import annotations

import csv
import random
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from . import features
from .model import RiskModel
from .routing import PlanStop, Route, build_routes

ROOT = Path(__file__).resolve().parent.parent

# --- operating assumptions (documented in docs/ASSUMPTIONS.md) --------------
TICKET = {
    "truck_capacity_kg": 3000.0,
    "threshold_fill": 0.85,        # CleanLoad collects a stop at 75% of bin capacity
    "contamination_limit": 0.15,   # MRF rejects a load above this
    "mrf_recovery": 0.82,
    "presort_recovery": 0.65,
    "cost_per_km_krw": 1100.0,
    "cost_per_hour_krw": 22000.0,
    "cost_per_ton_landfill_krw": 130000.0,
    "co2_per_km_kg": 0.90,
    "co2_per_ton_landfill_kg": 520.0,
    "start_week": 41,
    "weeks": 12,
    "seed": 7,
    "presort_batch_days": 4,
    "mrf_batch_days": 2,
}

DEPOT = (2480.0, 2040.0)        # yard shared with the MRF, just outside the district
MRF = (2480.0, 2040.0)          # materials recovery facility (clean loads)
PRESORT = (2480.0, -40.0)       # transfer station with a pre-sort line (contaminated loads)


def data_dir(base_dir: Path | None = None) -> Path:
    """Directory holding the district's stops.csv and audits.csv.

    Defaults to this repository's district. A district directory that itself contains a
    `data/` folder (the variant layout) or holds the CSVs directly (the import layout) both work.
    """
    if not base_dir:
        return ROOT / "data"
    base = Path(base_dir)
    return (base / "data") if (base / "data").is_dir() else base


def model_path(base_dir: Path | None = None) -> Path:
    return data_dir(base_dir) / "model.json"


def load_data(base_dir: Path | None = None):
    base = data_dir(base_dir)
    stops = []
    for r in csv.DictReader((base / "stops.csv").open(encoding="utf-8")):
        stops.append({
            "stop_id": r["stop_id"], "name": r["name"], "type": r["type"],
            "zone": int(r["zone"]), "x": float(r["x"]), "y": float(r["y"]),
            "capacity_kg": float(r["capacity_kg"]),
            "base_rate_kg_day": float(r["base_rate_kg_day"]),
            "contam_propensity": float(r["contam_propensity"]),
        })
    audits = defaultdict(list)
    for r in csv.DictReader((base / "audits.csv").open(encoding="utf-8")):
        audits[r["stop_id"]].append({
            "week": int(r["week"]), "contamination": float(r["contamination"]),
            "fill_ratio": float(r["fill_ratio"]), "rejected": int(r["rejected"]),
        })
    for v in audits.values():
        v.sort(key=lambda h: h["week"])
    return stops, audits


def season(week: int) -> float:
    month = ((week - 1) // 4) % 12 + 1
    return {1: 1.12, 2: 1.08, 3: 1.0, 4: 0.98, 5: 1.0, 6: 1.02,
            7: 0.97, 8: 0.95, 9: 1.03, 10: 1.05, 11: 1.09, 12: 1.14}[month]


@dataclass
class Totals:
    km: float = 0.0
    hours: float = 0.0
    collected_t: float = 0.0
    rejected_t: float = 0.0
    recycled_t: float = 0.0
    cost_krw: float = 0.0
    co2_kg: float = 0.0
    visits: int = 0
    routes: int = 0
    loads: int = 0
    rejected_loads: int = 0
    presort_t: float = 0.0

    def add_route(self, r: Route, rejected: bool, tip: str) -> None:
        tons = r.load_kg / 1000.0
        self.km += r.distance_m / 1000.0
        self.hours += r.minutes / 60.0
        self.collected_t += tons
        self.routes += 1
        self.loads += 1
        self.visits += len(r.stops)
        if rejected:
            self.rejected_t += tons
            self.rejected_loads += 1
            recovered = 0.0
        elif tip == "presort":
            self.presort_t += tons
            recovered = tons * TICKET["presort_recovery"]
        else:
            recovered = tons * TICKET["mrf_recovery"]
        self.recycled_t += recovered
        self.cost_krw += (r.distance_m / 1000.0) * TICKET["cost_per_km_krw"] \
            + (r.minutes / 60.0) * TICKET["cost_per_hour_krw"] \
            + (tons - recovered) * TICKET["cost_per_ton_landfill_krw"]
        self.co2_kg += (r.distance_m / 1000.0) * TICKET["co2_per_km_kg"] \
            + (tons - recovered) * TICKET["co2_per_ton_landfill_kg"]

    def summary(self) -> dict:
        return {
            "km": round(self.km, 1), "hours": round(self.hours, 1),
            "collected_t": round(self.collected_t, 2),
            "recycled_t": round(self.recycled_t, 2),
            "rejected_t": round(self.rejected_t, 2),
            "presort_t": round(self.presort_t, 2),
            "rejected_loads": self.rejected_loads, "loads": self.loads,
            "recycling_rate_pct": round(100 * self.recycled_t / self.collected_t, 2) if self.collected_t else 0.0,
            "cost_krw": int(self.cost_krw), "co2_kg": int(self.co2_kg),
            "visits": self.visits, "routes": self.routes,
        }


def _observed(stop: dict, rng: random.Random, fill_ratio: float) -> dict:
    c = rng.gauss(stop["contam_propensity"], 0.05)
    if fill_ratio > 0.95:
        c += 0.03
    c = min(0.85, max(0.0, c))
    return {"contamination": c, "rejected": int(c >= TICKET["contamination_limit"]),
            "fill_ratio": min(fill_ratio, 1.4)}


def _load_contamination(routes_stops: list[PlanStop], obs: dict[str, dict]) -> float:
    total = sum(s.kg for s in routes_stops) or 1.0
    return sum(obs[s.stop_id]["contamination"] * s.kg for s in routes_stops) / total


RISK_CUT = 0.80


def simulate(strategy: str = "cleanload", weeks: int | None = None,
             seed: int | None = None, model: RiskModel | None = None,
             capture_state: bool = False, base_dir: Path | None = None,
             risk_cut: float | None = None, split: bool = True) -> dict:
    assert strategy in ("baseline", "cleanload")
    cut = RISK_CUT if risk_cut is None else risk_cut
    weeks = weeks or TICKET["weeks"]
    rng = random.Random(TICKET["seed"] if seed is None else seed)
    stops, audits = load_data(base_dir)
    model = model or RiskModel.load(model_path(base_dir))
    by_id = {s["stop_id"]: s for s in stops}

    start_week = TICKET["start_week"]
    fill: dict[str, float] = {}
    history: dict[str, list[dict]] = defaultdict(list)
    for s in stops:
        hist = [h for h in audits[s["stop_id"]] if h["week"] < start_week]
        history[s["stop_id"]] = hist[-8:]
        # staggered starting phase: a real round has bins at every stage of filling, not
        # all of them empty on the same morning
        phase = rng.uniform(0.05, 1.0)
        fill[s["stop_id"]] = s["capacity_kg"] * phase

    totals = Totals()
    risk_cache: dict[tuple[str, int], float] = {}

    def risk_of(stop: dict, today: int) -> float:
        key = (stop["stop_id"], today // 5)
        if key not in risk_cache:
            hist = history[stop["stop_id"]]
            gap = (today - hist[-1]["week"] * 7) / 7 if hist else 4.0
            risk_cache[key] = model.predict_proba(features.build(stop, hist, gap))
        return risk_cache[key]

    def serve(group: list[dict], today: int, tip: str, clean_flag: bool) -> None:
        if not group:
            return
        plan_stops = [PlanStop(s["stop_id"], s["x"], s["y"], fill[s["stop_id"]],
                               risk_of(s, today) if strategy == "cleanload" else s["contam_propensity"],
                               s["type"]) for s in group]
        routes = build_routes(plan_stops, DEPOT, MRF if tip == "mrf" else PRESORT,
                              TICKET["truck_capacity_kg"], clean_flag)
        for r in routes:
            obs = {ps.stop_id: _observed(by_id[ps.stop_id], rng, ps.kg / by_id[ps.stop_id]["capacity_kg"])
                   for ps in r.stops}
            contam = _load_contamination(r.stops, obs)
            # Only an MRF load can be turned away; a pre-sort load is contaminated by design.
            rejected = tip != "presort" and contam > TICKET["contamination_limit"]
            totals.add_route(r, rejected, tip)
            for ps in r.stops:
                s = by_id[ps.stop_id]
                history[s["stop_id"]].append({
                    "week": today // 7, "contamination": obs[ps.stop_id]["contamination"],
                    "fill_ratio": obs[ps.stop_id]["fill_ratio"], "rejected": int(rejected),
                })
                history[s["stop_id"]] = history[s["stop_id"]][-8:]
                fill[s["stop_id"]] = 0.0

    dirty_buffer: list[str] = []
    clean_buffer: list[str] = []
    for day in range(1, weeks * 7 + 1):
        week = start_week + (day - 1) // 7
        day_in_week = (day - 1) % 7
        s_factor = season(week)
        for s in stops:
            fill[s["stop_id"]] += s["base_rate_kg_day"] * s_factor * rng.uniform(0.85, 1.15)
            fill[s["stop_id"]] = min(fill[s["stop_id"]], s["capacity_kg"] * 1.15)

        if strategy == "baseline":
            # fixed weekly schedule: zone 1 Mon, zone 2 Wed, zone 3 Fri; every stop, every week
            if day_in_week in (0, 2, 4):
                zone = day_in_week // 2 + 1
                serve([s for s in stops if s["zone"] == zone], day, "mrf_mixed", False)
        else:
            due = [s for s in stops if fill[s["stop_id"]] >= s["capacity_kg"] * TICKET["threshold_fill"]]
            for s in due:
                if split and risk_of(s, day) >= cut:
                    if s["stop_id"] not in dirty_buffer:
                        dirty_buffer.append(s["stop_id"])
                elif s["stop_id"] not in clean_buffer:
                    clean_buffer.append(s["stop_id"])
            clean_kg = sum(fill[i] for i in clean_buffer)
            if clean_buffer and (clean_kg >= TICKET["truck_capacity_kg"] * 3
                                 or day % TICKET["mrf_batch_days"] == 0):
                serve([by_id[i] for i in clean_buffer], day, "mrf", True)
                clean_buffer = []
            buffered_kg = sum(fill[i] for i in dirty_buffer)
            if dirty_buffer and (buffered_kg >= TICKET["truck_capacity_kg"]
                                 or len(dirty_buffer) >= 24
                                 or day % TICKET["presort_batch_days"] == 0):
                serve([by_id[i] for i in dirty_buffer], day, "presort", False)
                dirty_buffer = []

    if clean_buffer:
        serve([by_id[i] for i in clean_buffer], weeks * 7, "mrf", True)
    if dirty_buffer:
        serve([by_id[i] for i in dirty_buffer], weeks * 7, "presort", False)

    out = totals.summary()
    if capture_state:
        out["state"] = {"fill": dict(fill), "history": {k: list(v) for k, v in history.items()},
                        "last_day": weeks * 7, "last_week": start_week + weeks - 1}
    out.update({
        "strategy": strategy, "weeks": weeks,
        "overflowed_stops": sum(1 for s in stops if fill[s["stop_id"]] >= s["capacity_kg"] * 1.14),
        "audit_priority": audit_priority(stops, history, model, day=weeks * 7),
    })
    return out


def audit_priority(stops: list[dict], history, model: RiskModel, day: int, top: int = 10) -> list[dict]:
    rows = []
    for s in stops:
        hist = history[s["stop_id"]]
        gap = (day - hist[-1]["week"] * 7) / 7 if hist else 4.0
        x = features.build(s, hist, gap)
        rows.append({"stop_id": s["stop_id"], "name": s["name"], "type": s["type"],
                     "risk": round(model.predict_proba(x), 3), "explain": model.explain(x, 2)})
    rows.sort(key=lambda r: -r["risk"])
    return rows[:top]


def compare(weeks: int | None = None, base_dir: Path | None = None,
            risk_cut: float | None = None, split: bool = True) -> dict:
    base = simulate("baseline", weeks, base_dir=base_dir)
    clean = simulate("cleanload", weeks, base_dir=base_dir, risk_cut=risk_cut, split=split)

    def pct(a, b):
        return round(100 * (b - a) / a, 1) if a else 0.0

    return {
        "baseline": base, "cleanload": clean,
        "delta": {
            "km_pct": pct(base["km"], clean["km"]),
            "hours_pct": pct(base["hours"], clean["hours"]),
            "recycled_t_pct": pct(base["recycled_t"], clean["recycled_t"]),
            "rejected_t_pct": pct(base["rejected_t"], clean["rejected_t"]),
            "cost_pct": pct(base["cost_krw"], clean["cost_krw"]),
            "co2_pct": pct(base["co2_kg"], clean["co2_kg"]),
            "recycled_t": round(clean["recycled_t"] - base["recycled_t"], 2),
            "cost_krw": int(clean["cost_krw"] - base["cost_krw"]),
        },
    }


def compare_ensemble(n: int = 10, weeks: int | None = None,
                     base_dir: Path | None = None, risk_cut: float | None = None,
                     split: bool = True) -> dict:
    """Average the comparison over n independent runs and report the spread.

    A single seed is a story; ten seeds are a claim. The per-run spread is what a
    city should expect from day-to-day variation in what people throw away.
    """
    runs = []
    for seed in range(1, n + 1):
        b = simulate("baseline", weeks, seed=seed, base_dir=base_dir)
        c = simulate("cleanload", weeks, seed=seed, base_dir=base_dir, risk_cut=risk_cut, split=split)
        runs.append((b, c))

    def mean(key, idx):
        return sum(r[idx][key] for r in runs) / len(runs)

    keys = ["km", "hours", "collected_t", "recycled_t", "rejected_t", "rejected_loads",
            "presort_t", "cost_krw", "co2_kg", "visits", "routes"]
    summary = {}
    for i, name in ((0, "baseline"), (1, "cleanload")):
        summary[name] = {k: round(mean(k, i), 2) for k in keys}
        summary[name]["recycling_rate_pct"] = round(
            100 * summary[name]["recycled_t"] / summary[name]["collected_t"], 2)

    def pct_series(key, base_key=None):
        out = []
        for b, c in runs:
            base = b[base_key or key]
            out.append(100 * (c[key] - base) / base if base else 0.0)
        return out

    series = {
        "recycled_t": pct_series("recycled_t"),
        "rejected_t": pct_series("rejected_t"),
        "hours": pct_series("hours"),
        "km": pct_series("km"),
        "cost": pct_series("cost_krw"),
        "co2": pct_series("co2_kg"),
        "recycling_rate": [c["recycling_rate_pct"] - b["recycling_rate_pct"] for b, c in runs],
        "recycled_t_abs": [c["recycled_t"] - b["recycled_t"] for b, c in runs],
    }
    delta = {}
    for k, vals in series.items():
        delta[k] = {"mean": round(sum(vals) / len(vals), 2),
                    "min": round(min(vals), 2), "max": round(max(vals), 2)}
    return {
        "runs": n,
        "baseline": summary["baseline"],
        "cleanload": summary["cleanload"],
        "delta": delta,
        "positive_recycled_runs": sum(1 for v in series["recycled_t_abs"] if v > 0),
    }


if __name__ == "__main__":
    import json
    c = compare()
    for k in ("baseline", "cleanload"):
        c[k].pop("audit_priority", None)
    print(json.dumps(c, indent=2, ensure_ascii=False))
