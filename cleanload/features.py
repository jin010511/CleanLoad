"""Feature building shared by training and by the live planning service.

A stop's risk features are derived only from information a collection team would
already have on the morning of a pickup: earlier audits of that stop, its bin
size, its type and how long it has been since anyone looked inside.
"""
from __future__ import annotations

import math
from statistics import mean, pstdev

TYPES = ["apartment", "commercial", "school", "market", "clinic"]
FEATURES = [
    "hist_mean", "hist_last", "hist_std", "log_audits", "weeks_since_audit",
    "last_fill", "rejected_rate", *[f"type_{t}" for t in TYPES],
    "capacity_scaled", "log_rate",
]


def build(stop: dict, history: list[dict], weeks_since_audit: float) -> list[float]:
    """history: audits for this stop, oldest first, each with contamination/fill_ratio/rejected."""
    contam = [h["contamination"] for h in history]
    n = len(contam)
    hist_mean = mean(contam) if n else 0.09          # district prior when nothing is known
    hist_last = contam[-1] if n else hist_mean
    hist_std = pstdev(contam) if n > 1 else 0.0
    last_fill = history[-1]["fill_ratio"] if n else 0.5
    rejected = sum(h.get("rejected", 0) for h in history) / n if n else 0.0
    vec = [
        hist_mean, hist_last, hist_std, math.log1p(n), min(weeks_since_audit, 12.0),
        last_fill, rejected,
        *[1.0 if stop["type"] == t else 0.0 for t in TYPES],
        float(stop["capacity_kg"]) / 900.0,
        math.log1p(float(stop["base_rate_kg_day"])),
    ]
    return vec
