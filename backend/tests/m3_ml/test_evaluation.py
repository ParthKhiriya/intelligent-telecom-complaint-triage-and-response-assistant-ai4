# Owner: M3 (ML)
import pytest

from app.domain.enums import Category
from app.evaluation import metrics as m
from app.evaluation.baseline_rules import KeywordRulesClassifier

TRUE, PRED, LABELS = ["A", "A", "B", "B"], ["A", "B", "B", "B"], ["A", "B"]


def test_accuracy():
    assert m.accuracy(TRUE, PRED) == 0.75
    with pytest.raises(ValueError):
        m.accuracy(["A"], ["A", "B"])
    with pytest.raises(ValueError):
        m.accuracy([], [])


def test_precision_recall_f1_per_class_and_macro():
    prf = m.per_class_prf(TRUE, PRED, LABELS)
    assert prf["A"] == pytest.approx({"precision": 1.0, "recall": 0.5, "f1": 2 / 3})
    assert prf["B"] == pytest.approx({"precision": 2 / 3, "recall": 1.0, "f1": 0.8})
    assert m.macro_f1(TRUE, PRED, LABELS) == pytest.approx((2 / 3 + 0.8) / 2)


def test_class_that_is_never_predicted_scores_zero_without_crashing():
    prf = m.per_class_prf(["A", "B"], ["A", "A"], ["A", "B"])
    assert prf["B"] == {"precision": 0.0, "recall": 0.0, "f1": 0.0}


def test_confusion_matrix_has_every_label_pair():
    assert m.confusion_matrix(TRUE, PRED, LABELS) == {"A": {"A": 1, "B": 1}, "B": {"A": 0, "B": 2}}


def test_precision_and_recall_at_k():
    assert m.precision_at_k(["x", "y", "z"], {"x", "z"}, 2) == 0.5
    assert m.recall_at_k(["x", "y", "z"], {"x", "z"}, 2) == 0.5
    assert m.precision_at_k(["x"], {"x"}, 3) == pytest.approx(1 / 3)  # fewer results than k still divides by k
    assert m.recall_at_k(["x"], set(), 3) == 1.0  # nothing to find


def test_mean_reciprocal_rank():
    assert m.mean_reciprocal_rank([(["a", "b"], {"b"}), (["c"], {"z"})]) == pytest.approx(0.25)


@pytest.mark.parametrize("text,expected", [
    ("recharge done but plan not active", Category.RECHARGE),
    ("no internet since morning", Category.NETWORK),
    ("my bill amount is wrong, charged twice", Category.BILLING),
    ("new SIM not activated, KYC done", Category.ACTIVATION),
    ("hello, what are your store timings", Category.OTHER),
])
def test_keyword_baseline(text, expected):
    assert KeywordRulesClassifier().predict(text) == expected
