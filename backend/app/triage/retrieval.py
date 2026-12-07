# Owner: M4 (Safety)
"""FR-04: retrieve approved evidence (FAQ / outage bulletin / resolved complaint) with citable source ids."""
from __future__ import annotations

from datetime import datetime
from typing import Sequence

from app.core.config import Settings
from app.domain.enums import Category, Service
from app.domain.models import Evidence, KnowledgeItem


class EvidenceRetriever:
    """retrieve(query_vector, category, service, location_norm, reported_at) -> list[Evidence], best first.

    Filter FIRST (metadata), then rank by cosine (items carry L2-normalised embeddings; dot product = cosine):
      - item.approved must be True
      - validity window: valid_from <= reported_at <= valid_to  (a None bound is open)
      - item.category is None or equals `category`;  item.service is None or equals `service`
      - location: item.location_norm None = anywhere; "jodhpur" matches complaints in "jodhpur" and "jodhpur/sardarpura";
        "jodhpur/sardarpura" matches only that area; if the complaint has no location, location-specific items do NOT match
      - score >= evidence_min_score;  at most evidence_top_k results
    query_vector None (embedding failed) -> []. Evidence.snippet = first 160 characters of the item body.
    Contract: tests/m4_safety/test_retrieval.py
    """

    def __init__(self, settings: Settings, items: Sequence[KnowledgeItem]):
        self.settings = settings
        self.items = list(items)

    def retrieve(self, query_vector: Sequence[float] | None, category: Category, service: Service,
                 location_norm: str | None, reported_at: datetime) -> list[Evidence]:
        raise NotImplementedError("M4: implement EvidenceRetriever.retrieve")
