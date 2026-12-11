import json
from pathlib import Path

import numpy as np
import pytest

from cleanload import features
from cleanload.model import RiskModel, auc, precision_at

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def model():
    return RiskModel.load(ROOT / "data" / "model.json")


def test_metrics_meet_the_bar():
    m = json.loads((ROOT / "data" / "metrics.json").read_text(encoding="utf-8"))
    assert m["test_rows"] > 300
    assert m["auc"] >= 0.75, f"held-out AUC too low: {m['auc']}"
    assert m["precision_at_10pct"] >= 0.80


def test_probability_is_bounded(model):
    stop = {"type": "commercial", "capacity_kg": 240.0, "base_rate_kg_day": 18.0}
    hist = [{"contamination": 0.2, "fill_ratio": 0.8, "rejected": 1}]
    p = model.predict_proba(features.build(stop, hist, 2.0))
    assert 0.0 <= p <= 1.0


def test_chronic_offender_scores_higher_than_clean_stop(model):
    stop = {"type": "apartment", "capacity_kg": 900.0, "base_rate_kg_day": 55.0}
    dirty = [{"contamination": 0.4, "fill_ratio": 0.7, "rejected": 1}] * 4
    clean = [{"contamination": 0.04, "fill_ratio": 0.7, "rejected": 0}] * 4
    assert model.predict_proba(features.build(stop, dirty, 1)) > \
        model.predict_proba(features.build(stop, clean, 1)) + 0.2


def test_explanation_is_ranked_and_named(model):
    stop = {"type": "market", "capacity_kg": 500.0, "base_rate_kg_day": 40.0}
    hist = [{"contamination": 0.3, "fill_ratio": 0.9, "rejected": 1}]
    x = features.build(stop, hist, 3.0)
    exp = model.explain(x, 3)
    assert len(exp) == 3
    assert all(e["feature"] in features.FEATURES for e in exp)
    mags = [abs(e["contribution"]) for e in exp]
    assert mags == sorted(mags, reverse=True)


def test_auc_handles_perfect_and_reversed_scores():
    y = np.array([0, 0, 1, 1])
    assert auc(y, np.array([0.1, 0.2, 0.8, 0.9])) == pytest.approx(1.0)
    assert auc(y, np.array([0.9, 0.8, 0.2, 0.1])) == pytest.approx(0.0)
    assert precision_at(y, np.array([0.1, 0.2, 0.8, 0.9]), 0.5) == pytest.approx(1.0)


def test_fit_separates_a_simple_signal():
    rng = np.random.default_rng(0)
    X = rng.normal(size=(400, 4))
    y = (X[:, 0] + 0.4 * X[:, 1] > 0).astype(float)
    m = RiskModel().fit(X, y, epochs=600)
    p = np.array([m.predict_proba(row) for row in X])
    assert auc(y, p) > 0.95
