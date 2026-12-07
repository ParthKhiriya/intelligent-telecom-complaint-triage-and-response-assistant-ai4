# Owner: M3 (ML)  [Protocol written by M1 in Step 0; M3 implements the classes below]
"""Text -> vector. Two implementations behind one interface (Strategy pattern):
 - TfidfEmbedder: works everywhere, offline, no download (fallback and test default)
 - MiniLmEmbedder: semantic (needs `pip install -r requirements-ml.txt`)
All vectors are L2-normalised, so cosine similarity == dot product."""
from __future__ import annotations

from typing import Protocol, Sequence, runtime_checkable

import numpy as np


@runtime_checkable
class Embedder(Protocol):
    name: str
    dim: int

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        """Return array of shape (len(texts), dim), float, each row L2-normalised (norm ~ 1)."""
        ...


class TfidfEmbedder:
    """TF-IDF vectors from scikit-learn (word 1-2 grams). Must be fitted on a corpus before use.

    Contract (tests/m3_ml/test_embedder.py):
      - fit(texts) learns the vocabulary and returns self;  embed() before fit() raises RuntimeError
      - embed() rows are L2-normalised;  identical texts -> cosine ~ 1.0;  related > unrelated
    """
    name = "tfidf"

    def __init__(self, max_features: int = 2000):
        self.max_features = max_features
        self.dim = max_features  # becomes the real dimension after fit()

    def fit(self, texts: Sequence[str]) -> "TfidfEmbedder":
        raise NotImplementedError("M3: implement TfidfEmbedder.fit (sklearn TfidfVectorizer, ngram_range=(1,2))")

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        raise NotImplementedError("M3: implement TfidfEmbedder.embed")


class MiniLmEmbedder:
    """sentence-transformers all-MiniLM-L6-v2 (384-dim). Import the library lazily INSIDE __init__ so the app
    still starts when it is not installed. Raise ImportError with a clear message if it is missing."""
    name = "minilm"
    dim = 384

    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2", cache_dir: str = "models"):
        raise NotImplementedError("M3: implement MiniLmEmbedder (lazy import, normalize_embeddings=True)")

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        raise NotImplementedError("M3: implement MiniLmEmbedder.embed")


def build_embedder(choice: str, corpus: Sequence[str] = (), cache_dir: str = "models") -> Embedder:
    """Factory. choice: 'tfidf' | 'minilm' | 'auto' (try MiniLM, on ImportError or load failure log a warning and
    fall back to a TfidfEmbedder fitted on `corpus`)."""
    raise NotImplementedError("M3: implement build_embedder")
