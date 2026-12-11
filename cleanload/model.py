"""L2-regularised logistic regression, implemented in NumPy.

A small transparent model was chosen over a gradient-boosting library for a
reason that matters in a municipal procurement: every risk score can be shown
as a sum of named contributions, and the whole model is one JSON file that a
city can inspect, version and roll back.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from . import features


class RiskModel:
    def __init__(self, weights: np.ndarray | None = None, bias: float = 0.0,
                 mean: np.ndarray | None = None, std: np.ndarray | None = None):
        self.weights = weights
        self.bias = bias
        self.mean = mean
        self.std = std

    # ---------------------------------------------------------------- training
    def fit(self, X: np.ndarray, y: np.ndarray, l2: float = 0.05,
            lr: float = 0.35, epochs: int = 900) -> "RiskModel":
        self.mean = X.mean(axis=0)
        self.std = X.std(axis=0)
        self.std[self.std < 1e-8] = 1.0
        Z = (X - self.mean) / self.std
        n, d = Z.shape
        w = np.zeros(d)
        b = 0.0
        for _ in range(epochs):
            p = _sigmoid(Z @ w + b)
            err = p - y
            w -= lr * (Z.T @ err / n + l2 * w)
            b -= lr * float(err.mean())
        self.weights, self.bias = w, b
        return self

    # --------------------------------------------------------------- inference
    def predict_proba(self, x: list[float]) -> float:
        z = (np.asarray(x) - self.mean) / self.std
        return float(_sigmoid(z @ self.weights + self.bias))

    def explain(self, x: list[float], top: int = 3) -> list[dict]:
        """Named contributions to the log-odds, largest magnitude first."""
        z = (np.asarray(x) - self.mean) / self.std
        contrib = z * self.weights
        order = np.argsort(-np.abs(contrib))[:top]
        return [
            {"feature": features.FEATURES[i], "contribution": round(float(contrib[i]), 4),
             "value": round(float(x[i]), 4)}
            for i in order
        ]

    # ------------------------------------------------------------------- io
    def save(self, path: str | Path) -> None:
        Path(path).write_text(json.dumps({
            "weights": self.weights.tolist(), "bias": self.bias,
            "mean": self.mean.tolist(), "std": self.std.tolist(),
            "features": features.FEATURES,
        }, ensure_ascii=False, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> "RiskModel":
        blob = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(np.array(blob["weights"]), blob["bias"],
                   np.array(blob["mean"]), np.array(blob["std"]))


def _sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))


def auc(y: np.ndarray, p: np.ndarray) -> float:
    """Rank-based AUC (Mann-Whitney U)."""
    pos, neg = p[y == 1], p[y == 0]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    order = np.argsort(p)
    ranks = np.empty(len(p), float)
    ranks[order] = np.arange(1, len(p) + 1)
    return float((ranks[y == 1].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def precision_at(y: np.ndarray, p: np.ndarray, frac: float = 0.1) -> float:
    k = max(1, int(len(p) * frac))
    idx = np.argsort(-p)[:k]
    return float(y[idx].mean())


def brier(y: np.ndarray, p: np.ndarray) -> float:
    return float(np.mean((p - y) ** 2))


def log_loss(y: np.ndarray, p: np.ndarray) -> float:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
