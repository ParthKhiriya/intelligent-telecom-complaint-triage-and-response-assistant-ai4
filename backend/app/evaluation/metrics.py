# Owner: M3 (ML)
"""Pure metric functions for the evaluation report (no I/O, easy to unit-test and to explain)."""
from __future__ import annotations

from typing import Sequence


def accuracy(y_true: Sequence[str], y_pred: Sequence[str]) -> float:
    """Share of equal pairs. Raise ValueError on length mismatch or empty input."""
    if len(y_true) != len(y_pred) or not y_true:
        raise ValueError("y_true and y_pred must be non-empty and the same length")
    return sum(t == p for t, p in zip(y_true, y_pred)) / len(y_true)


def per_class_prf(y_true: Sequence[str], y_pred: Sequence[str], labels: Sequence[str]) -> dict[str, dict[str, float]]:
    """precision = TP/(TP+FP), recall = TP/(TP+FN), f1 = harmonic mean. Zero denominators give 0.0, never a crash."""
    out = {}
    for label in labels:
        tp = sum(t == label and p == label for t, p in zip(y_true, y_pred))
        fp = sum(t != label and p == label for t, p in zip(y_true, y_pred))
        fn = sum(t == label and p != label for t, p in zip(y_true, y_pred))
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        out[label] = {"precision": precision, "recall": recall, "f1": f1}
    return out


def macro_f1(y_true: Sequence[str], y_pred: Sequence[str], labels: Sequence[str]) -> float:
    """Unweighted mean of per-class F1: a rare class counts as much as a common one."""
    prf = per_class_prf(y_true, y_pred, labels)
    return sum(v["f1"] for v in prf.values()) / len(labels)


def confusion_matrix(y_true: Sequence[str], y_pred: Sequence[str], labels: Sequence[str]) -> dict[str, dict[str, int]]:
    """matrix[true_label][predicted_label] = count (all label pairs present, zeros included)."""
    matrix = {t: {p: 0 for p in labels} for t in labels}
    for t, p in zip(y_true, y_pred):
        if t in matrix and p in matrix[t]:
            matrix[t][p] += 1
    return matrix


def precision_at_k(ranked: Sequence[str], relevant: set[str], k: int) -> float:
    """Share of the top-k ranked ids that are relevant (divide by k, even if fewer than k returned)."""
    return sum(r in relevant for r in ranked[:k]) / k


def recall_at_k(ranked: Sequence[str], relevant: set[str], k: int) -> float:
    """Share of relevant ids found in the top-k. Empty `relevant` -> 1.0 by convention (nothing to find)."""
    if not relevant:
        return 1.0
    return len(set(ranked[:k]) & relevant) / len(relevant)


def mean_reciprocal_rank(queries: Sequence[tuple[Sequence[str], set[str]]]) -> float:
    """Average of 1/rank of the first relevant id per query (0 when none is found)."""
    total = 0.0
    for ranked, relevant in queries:
        total += next((1 / i for i, r in enumerate(ranked, start=1) if r in relevant), 0.0)
    return total / len(queries) if queries else 0.0
