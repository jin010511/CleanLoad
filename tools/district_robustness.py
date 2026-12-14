"""Does the result depend on our district, or on the method?

The headline numbers come from one synthetic district. This tool rebuilds the
same generator at two other district shapes (a new-town district that is almost
all apartment blocks, an old downtown of commercial streets and a traditional
market), trains a fresh risk model on each district's own audit log, and runs
the same 12-week comparison. Same method, same fleet rules, different district.

It also records two ablations a city would ask for:

* the risk-threshold sweep on that district's own log (the operating point is a
  decision, not a constant), and
* routing without the clean / risky split, to show what the separation itself
  is worth.

Output: data/robustness.json, written up in docs/ROBUSTNESS.md.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path as _Path

sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))

import time
from pathlib import Path

from cleanload import sim
from tools import generate_data, train

ROOT = Path(__file__).resolve().parent.parent
VARIANTS = ["apartment", "commercial"]
RUNS = 5
SWEEP = [0.70, 0.80, 0.88, 0.92]


def _delta(e: dict) -> dict:
    return {k: e["delta"][k] for k in ("rejected_t", "recycled_t", "recycling_rate",
                                       "hours", "km", "cost", "co2", "recycled_t_abs")}


def describe(name: str, base_dir: Path | None, runs: int) -> dict:
    e = sim.compare_ensemble(runs, base_dir=base_dir)
    b, c = e["baseline"], e["cleanload"]
    return {
        "name": name,
        "runs": runs,
        "stops": len(sim.load_data(base_dir)[0]),
        "baseline_recycling_rate_pct": b["recycling_rate_pct"],
        "cleanload_recycling_rate_pct": c["recycling_rate_pct"],
        "presort_share_pct": round(100 * c["presort_t"] / c["collected_t"], 1),
        "rejected_t": {"baseline": b["rejected_t"], "cleanload": c["rejected_t"]},
        "rejected_loads": {"baseline": b["rejected_loads"], "cleanload": c["rejected_loads"]},
        "delta": _delta(e),
        "positive_recycled_runs": e["positive_recycled_runs"],
    }


def main() -> None:
    out = {"weeks": sim.TICKET["weeks"], "note": "same generator and method; only the stop mix changes",
           "districts": {}}

    for preset in VARIANTS:
        d = ROOT / "data" / "variants" / preset
        t0 = time.time()
        n_stops, n_audits = generate_data.build(preset, d / "data")
        metrics = train.main(d)
        row = describe(preset, d, RUNS)
        row.update({
            "preset": preset,
            "audits": n_audits,
            "counts": generate_data.resolve_params(preset)["counts"],
            "auc": metrics["auc"],
            "precision_at_10pct": metrics["precision_at_10pct"],
        })
        row["threshold_sweep"] = {}
        for cut in SWEEP:
            s = sim.compare_ensemble(4, base_dir=d, risk_cut=cut)
            row["threshold_sweep"][f"{cut:.2f}"] = {
                "rejected_t_pct": s["delta"]["rejected_t"]["mean"],
                "recycled_t_pct": s["delta"]["recycled_t"]["mean"],
                "recycling_rate_pp": s["delta"]["recycling_rate"]["mean"],
            }
        abl = sim.compare_ensemble(RUNS, base_dir=d, split=False)
        row["no_split_ablation"] = {
            "rejected_t_pct": abl["delta"]["rejected_t"]["mean"],
            "recycled_t_pct": abl["delta"]["recycled_t"]["mean"],
            "hours_pct": abl["delta"]["hours"]["mean"],
        }
        row["seconds"] = round(time.time() - t0, 1)
        out["districts"][preset] = row
        print(f"{preset}: rejected {row['delta']['rejected_t']['mean']}%, "
              f"recycled {row['delta']['recycled_t']['mean']}%, {row['seconds']}s", flush=True)

    # the district the headline numbers come from, under its own 10-run protocol
    main_row = describe("main", None, 10)
    main_row["note"] = "the district behind the README and the Devpost submission"
    out["districts"]["main"] = main_row

    (ROOT / "data" / "robustness.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote data/robustness.json")


if __name__ == "__main__":
    main()
