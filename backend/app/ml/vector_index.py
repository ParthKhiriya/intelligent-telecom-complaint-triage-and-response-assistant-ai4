# Owner: M3 (ML)  [Protocol written by M1 in Step 0; M3 implements InMemoryVectorIndex]
"""Nearest-neighbour search. Exact in-memory search is enough for hundreds of vectors.
Swap point: a QdrantVectorIndex / PgVectorIndex implementing the same Protocol (future scope)."""
from __future__ import annotations

from typing import Protocol, Sequence, runtime_checkable

import numpy as np


@runtime_checkable
class VectorIndex(Protocol):
    def add(self, ids: Sequence[str], vectors: np.ndarray) -> None: ...

    def search(self, vector: Sequence[float], k: int, allowed_ids: set[str] | None = None) -> list[tuple[str, float]]:
        """Return up to k (id, cosine) pairs, best first. If allowed_ids is given, only those ids compete."""
        ...


class InMemoryVectorIndex:
    """NumPy matrix product over normalised vectors.

    Contract (tests/m3_ml/test_vector_index.py): best match first; scores are cosine; k larger than the index
    size returns everything; allowed_ids restricts results; empty index returns [].
    """

    def __init__(self) -> None:
        self._ids: list[str] = []
        self._matrix: np.ndarray | None = None

    def add(self, ids: Sequence[str], vectors: np.ndarray) -> None:
        vectors = np.atleast_2d(np.asarray(vectors, dtype=np.float32))
        if len(ids) != len(vectors):
            raise ValueError("ids and vectors must have the same length")
        self._ids.extend(ids)
        self._matrix = vectors if self._matrix is None else np.vstack([self._matrix, vectors])

    def search(self, vector: Sequence[float], k: int, allowed_ids: set[str] | None = None) -> list[tuple[str, float]]:
        if self._matrix is None or k <= 0:
            return []
        # One matrix-vector product scores every stored vector; vectors are unit length so dot product == cosine.
        scores = self._matrix @ np.asarray(vector, dtype=np.float32)
        order = np.argsort(-scores, kind="stable")
        out: list[tuple[str, float]] = []
        for pos in order:
            if allowed_ids is None or self._ids[pos] in allowed_ids:
                out.append((self._ids[pos], float(scores[pos])))
                if len(out) == k:
                    break
        return out
