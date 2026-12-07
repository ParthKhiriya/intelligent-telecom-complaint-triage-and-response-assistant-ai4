# Owner: M3 (ML)
"""Day-one green tests: your sample inputs are valid."""
from collections import Counter

from app.domain.enums import Category


def test_training_mini_has_enough_examples_of_every_category(training_mini):
    counts = Counter(item["label"] for item in training_mini)
    assert set(counts) == {c.value for c in Category}
    assert min(counts.values()) >= 5


def test_sample_complaints_cover_the_three_worked_examples(sample_complaints):
    assert {"S-NORMAL-1", "D-1", "D-2", "D-3", "D-4", "D-5", "A-1", "A-2", "A-3"} <= set(sample_complaints)
    assert sample_complaints["D-5"]["expect"]["links"] == 0  # the hard negative
