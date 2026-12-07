# Owner: M4 (Safety)
"""FR-04: retrieve approved evidence (FAQ / outage bulletin / resolved complaint) with citable source ids."""
from __future__ import annotations

from datetime import datetime
from typing import Sequence

import numpy as np

from app.core.config import Settings
from app.domain.enums import Category, Service
from app.domain.models import Evidence, KnowledgeItem

SNIPPET_CHARS = 160


def location_matches(item_location: str | None, complaint_location: str | None) -> bool:
    """None on the item = applies anywhere. 'jodhpur' covers 'jodhpur' and 'jodhpur/sardarpura'; an area-level item
    covers only that area. A complaint with no location never matches a location-specific item (we must not guess
    that an outage in some city affects a customer whose city we do not know)."""
    if item_location is None:
        return True
    if complaint_location is None:
        return False
    return complaint_location == item_location or complaint_location.startswith(item_location + "/")


class EvidenceRetriever:
    """retrieve(query_vector, category, service, location_norm, reported_at) -> list[Evidence], best first.

    Filter FIRST (metadata), then rank by cosine. Why filter first: a perfectly worded article about the WRONG city or
    an EXPIRED outage is worse than no article, and similarity alone cannot tell (ADR-006). Contract:
    tests/m4_safety/test_retrieval.py
    """

    def __init__(self, settings: Settings, items: Sequence[KnowledgeItem]):
        self.settings = settings
        self.items = list(items)

    def _eligible(self, item: KnowledgeItem, category: Category, service: Service, location_norm: str | None,
                  reported_at: datetime) -> bool:
        return (item.approved and item.embedding is not None
                and (item.valid_from is None or item.valid_from <= reported_at)
                and (item.valid_to is None or reported_at <= item.valid_to)
                and (item.category is None or item.category == category)
                and (item.service is None or item.service == service)
                and location_matches(item.location_norm, location_norm))

    def retrieve(self, query_vector: Sequence[float] | None, category: Category, service: Service,
                 location_norm: str | None, reported_at: datetime) -> list[Evidence]:
        if query_vector is None:  # embedding failed upstream: answer "no evidence", never crash the pipeline
            return []
        query = np.asarray(query_vector, dtype=np.float32)
        scored = []
        for item in self.items:
            if self._eligible(item, category, service, location_norm, reported_at):
                score = float(np.dot(query, np.asarray(item.embedding, dtype=np.float32)))
                if score >= self.settings.evidence_min_score:
                    scored.append((score, item))
        scored.sort(key=lambda pair: -pair[0])
        return [Evidence(id=i.id, type=i.type, title=i.title, score=s, snippet=i.body[:SNIPPET_CHARS])
                for s, i in scored[: self.settings.evidence_top_k]]
