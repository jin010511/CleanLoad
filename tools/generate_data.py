"""Synthetic district generator for CleanLoad.

The generator is deliberately transparent: every parameter used to create the
stops, their waste generation and their contamination behaviour is defined in
PRESETS below and documented in docs/ASSUMPTIONS.md. It is a stand-in for a
municipal collection log, which is not public at stop level.

`main` is the district used for the headline results. `apartment` and
`commercial` are the same generator pointed at two other district shapes, used
only to check that the result is not an artifact of one stop mix
(`tools/district_robustness.py`).
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path as _Path
sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))


import argparse
import csv
import math
import random
from pathlib import Path

PARAMS = {
    "seed": 20261220,
    "district_m": (2400, 2000),          # 2.4 km x 2.0 km, similar to a Korean pilot district
    "zones": 3,
    "counts": {                          # stop count and size per stop type
        "apartment": (120, 900.0, 55.0),
        "commercial": (60, 240.0, 18.0),
        "school": (20, 400.0, 22.0),
        "market": (20, 500.0, 40.0),
        "clinic": (20, 120.0, 8.0),
    },
    "weeks": 52,
    "contamination_threshold": 0.15,     # a load above this is rejected by the MRF
    "base_propensity": {"apartment": 0.075, "commercial": 0.135, "school": 0.06,
                        "market": 0.16, "clinic": 0.05},
}

# The stop mix is what actually differs between Korean districts: a new-town
# district is almost all apartment blocks, an old downtown is commercial streets
# and a traditional market. Same generator, same rules, different shape.
PRESETS: dict[str, dict] = {
    "main": {},
    "apartment": {
        "seed": 20261221,
        "counts": {"apartment": (170, 900.0, 55.0), "commercial": (30, 240.0, 18.0),
                   "school": (15, 400.0, 22.0), "market": (5, 500.0, 40.0),
                   "clinic": (20, 120.0, 8.0)},
    },
    "commercial": {
        "seed": 20261222,
        "counts": {"apartment": (70, 900.0, 55.0), "commercial": (110, 240.0, 18.0),
                   "school": (10, 400.0, 22.0), "market": (40, 500.0, 40.0),
                   "clinic": (10, 120.0, 8.0)},
    },
}

NAMES = {
    "apartment": ["새나루마을", "한빛마을", "가람마을", "도담마을", "누리마을", "해든마을"],
    "commercial": ["중앙상가", "이음플라자", "나루터상점", "푸른길상가"],
    "school": ["한솔초", "가온중", "누리고", "새봄초"],
    "market": ["중앙시장", "새벽시장", "들꽃시장"],
    "clinic": ["보건분소", "우리들의원", "한결약국"],
}


def resolve_params(preset: str = "main") -> dict:
    if preset not in PRESETS:
        raise SystemExit(f"unknown preset {preset!r}; choose from {', '.join(PRESETS)}")
    params = copy.deepcopy(PARAMS)
    params.update(copy.deepcopy(PRESETS[preset]))
    return params


def _poisson(rng: random.Random, lam: float) -> int:
    """Small-count Poisson sampler (Knuth) - fine for lambda < 12."""
    l, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= l:
            return k
        k += 1


def make_stops(rng: random.Random, params: dict | None = None) -> list[dict]:
    params = params or PARAMS
    width, height = params["district_m"]
    zone_w = width / params["zones"]
    stops, sid = [], 0
    for stype, (count, capacity, rate) in params["counts"].items():
        for i in range(count):
            sid += 1
            zone = min(int(rng.random() * params["zones"]), params["zones"] - 1)
            x = zone * zone_w + rng.uniform(60, zone_w - 60)
            y = rng.uniform(60, height - 60)
            base = params["base_propensity"][stype]
            # chronic offenders: 12% of stops carry most of the contamination
            propensity = min(0.55, max(0.01, rng.gauss(base, base * 0.55)))
            if rng.random() < 0.12:
                propensity = min(0.6, propensity * rng.uniform(2.0, 3.2))
            stops.append({
                "stop_id": f"S{sid:03d}",
                "name": f"{rng.choice(NAMES[stype])} {i + 1}",
                "type": stype,
                "zone": zone + 1,
                "x": round(x, 1),
                "y": round(y, 1),
                "capacity_kg": capacity,
                "base_rate_kg_day": round(rate * rng.uniform(0.6, 1.45), 2),
                "contam_propensity": round(propensity, 4),
            })
    return stops


def gen_weekly(rng: random.Random, week: int) -> float:
    """Seasonal multiplier: more packaging waste in winter holidays, less in late summer."""
    month = ((week - 1) // 4) % 12 + 1
    season = {1: 1.12, 2: 1.08, 3: 1.0, 4: 0.98, 5: 1.0, 6: 1.02,
              7: 0.97, 8: 0.95, 9: 1.03, 10: 1.05, 11: 1.09, 12: 1.14}[month]
    return season * rng.uniform(0.94, 1.06)


def audit_record(rng, stop, week, fill_ratio, season, params: dict | None = None):
    params = params or PARAMS
    # observed contamination is the stop's current propensity, noisy, higher when bins overflow.
    # Propensities drift (new manager, tenant mix, a district campaign) so the model cannot
    # simply memorise a stop id - it has to keep learning from recent audits.
    eff = stop["contam_propensity"] * math.exp(stop.get("drift", 0.0))
    if 30 <= week <= 38:
        eff *= 0.82  # district-wide separation campaign
    c = rng.gauss(eff, 0.055)
    if fill_ratio > 0.95:
        c += 0.03  # overflow invites illegal dumping
    c = min(0.85, max(0.0, c))
    contaminants = ["비닐류", "음식물", "종이컵", "스티로폼", "일반쓰레기", "유리조각"]
    weights = [0.3, 0.22, 0.16, 0.12, 0.14, 0.06]
    r = rng.random()
    acc = 0.0
    top = contaminants[-1]
    for name, w in zip(contaminants, weights):
        acc += w
        if r <= acc:
            top = name
            break
    return {
        "stop_id": stop["stop_id"],
        "week": week,
        "contamination": round(c, 4),
        "fill_ratio": round(fill_ratio, 3),
        "top_contaminant": top,
        "rejected": int(c >= params["contamination_threshold"]),
    }


def build(preset: str = "main", out_dir: Path | None = None) -> tuple[int, int]:
    """Write one district's stops.csv and audits.csv. Returns (stops, audits)."""
    params = resolve_params(preset)
    out = Path(out_dir) if out_dir else Path(__file__).resolve().parent.parent / "data"
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(params["seed"])
    stops = make_stops(rng, params)

    with (out / "stops.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(stops[0].keys()))
        w.writeheader()
        w.writerows(stops)

    audits = []
    for stop in stops:
        stop["drift"] = 0.0
    for week in range(1, params["weeks"] + 1):
        season = gen_weekly(rng, week)
        for stop in stops:  # slow AR(1) drift in contamination behaviour
            stop["drift"] = 0.90 * stop["drift"] + rng.gauss(0, 0.26)
        for stop in stops:
            # audits arrive at a 4-week cadence per stop, jittered
            if (week + int(stop["stop_id"][1:]) * 7) % 5:
                continue
            days = rng.uniform(1, 7)
            fill = min(1.4, stop["base_rate_kg_day"] * season * days / stop["capacity_kg"])
            audits.append(audit_record(rng, stop, week, fill, season, params))

    with (out / "audits.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(audits[0].keys()))
        w.writeheader()
        w.writerows(audits)

    return len(stops), len(audits)


def main() -> None:
    ap = argparse.ArgumentParser(description="generate a synthetic district")
    ap.add_argument("--preset", default="main", choices=sorted(PRESETS))
    ap.add_argument("--out", default=None, help="directory for stops.csv and audits.csv")
    args = ap.parse_args()
    n_stops, n_audits = build(args.preset, Path(args.out) if args.out else None)
    out = Path(args.out) if args.out else Path(__file__).resolve().parent.parent / "data"
    print(f"wrote {n_stops} stops, {n_audits} audits to {out}")


if __name__ == "__main__":
    main()
