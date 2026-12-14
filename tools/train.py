"""Train the contamination-risk model from the audit log.

Split is by time, not at random: the test weeks are strictly after the training
weeks, which is the only honest way to claim the model works on a *next* pickup.
"""
from __future__ import annotations

import sys
from pathlib import Path as _Path
sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))


import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from cleanload import features
from cleanload.model import RiskModel, auc, brier, log_loss, precision_at

ROOT = Path(__file__).resolve().parent.parent
THRESHOLD = 0.15
TRAIN_UNTIL_WEEK = 39


def data_dir_for(base_dir=None) -> Path:
    if not base_dir:
        return ROOT / "data"
    base = Path(base_dir)
    return (base / "data") if (base / "data").is_dir() else base


def load(base_dir=None):
    base = data_dir_for(base_dir)
    stops = {r["stop_id"]: r for r in csv.DictReader((base / "stops.csv").open(encoding="utf-8"))}
    for s in stops.values():
        s["capacity_kg"] = float(s["capacity_kg"])
        s["base_rate_kg_day"] = float(s["base_rate_kg_day"])
        s["zone"] = int(s["zone"])
        s["x"], s["y"] = float(s["x"]), float(s["y"])
    audits = list(csv.DictReader((base / "audits.csv").open(encoding="utf-8")))
    audits.sort(key=lambda r: (int(r["week"]), r["stop_id"]))
    return stops, audits


def dataset(stops, audits):
    history = defaultdict(list)
    X, y, weeks = [], [], []
    for a in audits:
        stop = stops[a["stop_id"]]
        week = int(a["week"])
        last_week = history[stop["stop_id"]][-1]["week"] if history[stop["stop_id"]] else week - 4
        x = features.build(stop, history[stop["stop_id"]], week - last_week)
        X.append(x)
        y.append(1 if float(a["contamination"]) >= THRESHOLD else 0)
        weeks.append(week)
        history[stop["stop_id"]].append({
            "week": week, "contamination": float(a["contamination"]),
            "fill_ratio": float(a["fill_ratio"]), "rejected": int(a["rejected"]),
        })
    return np.array(X), np.array(y), np.array(weeks)


def main(base_dir=None) -> dict:
    stops, audits = load(base_dir)
    X, y, weeks = dataset(stops, audits)
    tr, te = weeks <= TRAIN_UNTIL_WEEK, weeks > TRAIN_UNTIL_WEEK
    model = RiskModel().fit(X[tr], y[tr])
    p = np.array([model.predict_proba(row) for row in X[te]])
    calibration = []
    for lo, hi in ((0.0, 0.2), (0.2, 0.5), (0.5, 0.8), (0.8, 0.95), (0.95, 1.01)):
        sel = (p >= lo) & (p < hi)
        if sel.sum() == 0:
            continue
        calibration.append({
            "bin": f"{lo:.2f}-{min(hi, 1.0):.2f}",
            "n": int(sel.sum()),
            "predicted_mean": round(float(p[sel].mean()), 3),
            "observed_rate": round(float(y[te][sel].mean()), 3),
        })

    metrics = {
        "train_rows": int(tr.sum()), "test_rows": int(te.sum()),
        "positive_rate": round(float(y.mean()), 4),
        "auc": round(auc(y[te], p), 4),
        "precision_at_10pct": round(precision_at(y[te], p, 0.10), 4),
        "brier": round(brier(y[te], p), 4),
        "log_loss": round(log_loss(y[te], p), 4),
        "threshold": THRESHOLD,
        "train_until_week": TRAIN_UNTIL_WEEK,
        "calibration": calibration,
    }
    base = data_dir_for(base_dir)
    model.save(base / "model.json")
    (base / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(json.dumps(metrics, indent=2))
    return metrics


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="train the risk model on a district's audit log")
    ap.add_argument("--data-dir", default=None,
                    help="district directory holding data/stops.csv and data/audits.csv")
    main(ap.parse_args().data_dir)
