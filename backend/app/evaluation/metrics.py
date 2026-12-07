# Owner: M3 (ML)
"""Pure metric functions for the evaluation report (no I/O, easy to unit-test and to explain)."""
from __future__ import annotations

from typing import Sequence


def accuracy(y_true: Sequence[str], y_pred: Sequence[str]) -> float:
    """Share of equal pairs. Raise ValueError on length mismatch or empty input."""
    raise NotImplementedError("M3: implement accuracy")


def per_class_prf(y_true: Sequence[str], y_pred: Sequence[str], labels: Sequence[str]) -> dict[str, dict[str, float]]:
    """{label: {"precision": p, "recall": r, "f1": f}}. A class with zero predictions has precision 0.0 (no crash)."""
    raise NotImplementedError("M3: implement per_class_prf")


def macro_f1(y_true: Sequence[str], y_pred: Sequence[str], labels: Sequence[str]) -> float:
    """Unweighted mean of per-class F1 over `labels`."""
    raise NotImplementedError("M3: implement macro_f1")


def confusion_matrix(y_true: Sequence[str], y_pred: Sequence[str], labels: Sequence[str]) -> dict[str, dict[str, int]]:
    """matrix[true_label][predicted_label] = count (all label pairs present, zeros included)."""
    raise NotImplementedError("M3: implement confusion_matrix")


def precision_at_k(ranked: Sequence[str], relevant: set[str], k: int) -> float:
    """Share of the top-k ranked ids that are relevant (divide by k, even if fewer than k returned)."""
    raise NotImplementedError("M3: implement precision_at_k")


def recall_at_k(ranked: Sequence[str], relevant: set[str], k: int) -> float:
    """Share of relevant ids found in the top-k. Empty `relevant` -> 1.0 by convention (nothing to find)."""
    raise NotImplementedError("M3: implement recall_at_k")


def mean_reciprocal_rank(queries: Sequence[tuple[Sequence[str], set[str]]]) -> float:
    """Average of 1/rank of the first relevant id per query (0 when none is found)."""
    raise NotImplementedError("M3: implement mean_reciprocal_rank")
