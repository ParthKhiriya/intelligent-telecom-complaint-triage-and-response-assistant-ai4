# Owner: M3 (ML)  [Protocol written by M1 in Step 0; M3 implements the classes below]
"""Text -> vector. Two implementations behind one interface (Strategy pattern):
 - TfidfEmbedder: works everywhere, offline, no download (fallback and test default)
 - MiniLmEmbedder: semantic (needs `pip install -r requirements-ml.txt`)
All vectors are L2-normalised, so cosine similarity == dot product."""
from __future__ import annotations

import logging
from typing import Protocol, Sequence, runtime_checkable

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

log = logging.getLogger(__name__)


@runtime_checkable
class Embedder(Protocol):
    name: str
    dim: int

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        """Return array of shape (len(texts), dim), float, each row L2-normalised (norm ~ 1)."""
        ...


class TfidfEmbedder:
    """TF-IDF vectors from scikit-learn (word 1-2 grams). Must be fitted on a corpus before use.

    Weakness to state honestly: it matches WORDS, so "no internet" and "4G is dead" look unrelated. MiniLM fixes that.
    """
    name = "tfidf"

    def __init__(self, max_features: int = 2000):
        self.max_features = max_features
        self.dim = max_features  # becomes the real dimension after fit()
        self._vec: TfidfVectorizer | None = None

    def fit(self, texts: Sequence[str]) -> "TfidfEmbedder":
        self._vec = TfidfVectorizer(ngram_range=(1, 2), max_features=self.max_features, sublinear_tf=True)
        self._vec.fit([t.lower() for t in texts])
        self.dim = len(self._vec.vocabulary_)
        return self

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        if self._vec is None:
            raise RuntimeError("TfidfEmbedder must be fitted first (call fit(corpus))")
        # TfidfVectorizer already L2-normalises rows; texts with no known word give an all-zero row (cosine 0 to all).
        return self._vec.transform([t.lower() for t in texts]).toarray().astype(np.float32)


class MiniLmEmbedder:
    """sentence-transformers all-MiniLM-L6-v2 (384-dim). The library is imported lazily so the app still starts
    when it is not installed."""
    name = "minilm"
    dim = 384

    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2", cache_dir: str = "models"):
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise ImportError("MiniLM needs sentence-transformers: pip install -r requirements-ml.txt") from exc
        self._model = SentenceTransformer(model_name, cache_folder=cache_dir)

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        return np.asarray(self._model.encode(list(texts), normalize_embeddings=True, show_progress_bar=False), dtype=np.float32)


def build_embedder(choice: str, corpus: Sequence[str] = (), cache_dir: str = "models") -> Embedder:
    """Factory. choice: 'tfidf' | 'minilm' | 'auto' (try MiniLM; on any failure warn and fall back to TF-IDF)."""
    if choice not in {"tfidf", "minilm", "auto"}:
        raise ValueError(f"unknown embedder {choice!r}; use tfidf, minilm or auto")
    if choice == "minilm":
        return MiniLmEmbedder(cache_dir=cache_dir)
    if choice == "auto":
        try:
            return MiniLmEmbedder(cache_dir=cache_dir)
        except Exception as exc:  # ImportError, no internet for the first download, corrupt cache ...
            log.warning("MiniLM unavailable (%s); falling back to TF-IDF embeddings", exc)
    return TfidfEmbedder().fit(corpus)
