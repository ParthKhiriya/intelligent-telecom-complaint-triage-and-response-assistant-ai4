# Owner: M3 (ML)
import numpy as np
import pytest

from app.ml.vector_index import InMemoryVectorIndex, VectorIndex

VECS = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.6, 0.8, 0.0]])


@pytest.fixture
def index():
    idx = InMemoryVectorIndex()
    idx.add(["a", "b", "c"], VECS)
    return idx


def test_it_satisfies_the_protocol(index):
    assert isinstance(index, VectorIndex)


def test_best_match_first_with_cosine_scores(index):
    results = index.search([0.0, 1.0, 0.0], k=3)
    assert [i for i, _ in results] == ["b", "c", "a"]
    assert results[0][1] == pytest.approx(1.0) and results[1][1] == pytest.approx(0.8)


def test_k_larger_than_the_index_returns_everything(index):
    assert len(index.search([1.0, 0.0, 0.0], k=50)) == 3


def test_allowed_ids_restrict_the_competition(index):
    assert [i for i, _ in index.search([0.0, 1.0, 0.0], k=3, allowed_ids={"a", "c"})] == ["c", "a"]


def test_empty_index_returns_nothing():
    assert InMemoryVectorIndex().search([1.0, 0.0], k=3) == []


def test_adding_more_vectors_later_works(index):
    index.add(["d"], np.array([[0.0, 0.0, 1.0]]))
    assert index.search([0.0, 0.0, 1.0], k=1)[0][0] == "d"
