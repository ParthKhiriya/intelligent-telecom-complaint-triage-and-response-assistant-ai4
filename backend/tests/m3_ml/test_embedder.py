# Owner: M3 (ML)
import numpy as np
import pytest

from app.ml.embedder import Embedder, TfidfEmbedder, build_embedder


@pytest.fixture
def corpus(training_mini):
    return [i["text"] for i in training_mini]


def test_embed_before_fit_is_an_error():
    with pytest.raises(RuntimeError):
        TfidfEmbedder().embed(["no internet"])


def test_tfidf_vectors_are_unit_length_and_have_the_declared_dimension(corpus):
    emb = TfidfEmbedder().fit(corpus)
    assert isinstance(emb, Embedder) and emb.name == "tfidf"
    vecs = emb.embed(["no internet since morning", "recharge done but plan not active"])
    assert vecs.shape == (2, emb.dim)
    assert np.allclose(np.linalg.norm(vecs, axis=1), 1.0)


def test_identical_texts_have_cosine_one_and_related_beats_unrelated(corpus):
    emb = TfidfEmbedder().fit(corpus)
    a, a2, related, unrelated = emb.embed(["no internet since morning", "no internet since morning",
                                           "mobile data not working internet", "recharge plan not credited"])
    assert float(a @ a2) == pytest.approx(1.0)
    assert float(a @ related) > float(a @ unrelated)


def test_factory_builds_tfidf_and_auto_never_fails(corpus):
    assert build_embedder("tfidf", corpus).name == "tfidf"
    assert build_embedder("auto", corpus).name in {"tfidf", "minilm"}  # falls back when MiniLM is not installed
    with pytest.raises(ValueError):
        build_embedder("word2vec", corpus)


def test_minilm_gives_384_unit_vectors_when_installed():
    pytest.importorskip("sentence_transformers", reason="optional: pip install -r requirements-ml.txt")
    emb = build_embedder("minilm")
    vecs = emb.embed(["no internet since morning", "4G is not working"])
    assert vecs.shape == (2, 384) and np.allclose(np.linalg.norm(vecs, axis=1), 1.0, atol=1e-3)
    assert float(vecs[0] @ vecs[1]) > 0.4  # paraphrases are close even with no shared words
