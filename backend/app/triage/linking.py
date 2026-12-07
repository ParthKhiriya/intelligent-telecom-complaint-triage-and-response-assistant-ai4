# Owner: M3 (ML)
"""FR-03: duplicate and related-incident linking with gating rules (precision first). See ADR-006."""
from __future__ import annotations

from typing import Sequence

from app.core.config import Settings
from app.domain.enums import Category
from app.domain.models import Candidate, ComplaintRecord, Incident, IncidentPlan, Link


class DuplicateDetector:
    """find_links(new, new_category, candidates) -> list[Link]. Rules for each candidate c (embeddings are
    L2-normalised lists, cosine = dot product; skip semantic checks when either embedding is None):

      EXACT_DUPLICATE    same customer_ref (not None) AND same text_hash AND c received within duplicate_window_hours
      SEMANTIC_DUPLICATE same customer_ref AND cosine >= semantic_dup_threshold AND same category (and not already exact)
      RELATED_INCIDENT   (customer differs or is missing) AND same service AND same non-None location_norm
                         AND |reported_at difference| <= incident_window_hours AND cosine >= related_threshold
                         AND same category
      otherwise NO link (a shared keyword is not the same incident).
    Each Link carries similarity and a human-readable reason. Contract: tests/m3_ml/test_linking.py
    """

    def __init__(self, settings: Settings):
        self.settings = settings

    def find_links(self, new: ComplaintRecord, new_category: Category, candidates: Sequence[Candidate]) -> list[Link]:
        raise NotImplementedError("M3: implement DuplicateDetector.find_links")


class IncidentService:
    """plan(new, category, links, existing_open_incident) -> IncidentPlan (pure decision, no database):
      existing_open_incident given            -> action "attach" (incident = that one)
      else related links + 1 >= incident_min_complaints -> action "create": a NEW Incident with status SUSPECTED
                                                 (never confirmed), complaint_count = related links + 1
      else                                    -> action "none"
    """

    def __init__(self, settings: Settings):
        self.settings = settings

    def plan(self, new: ComplaintRecord, category: Category, links: Sequence[Link],
             existing_open_incident: Incident | None) -> IncidentPlan:
        raise NotImplementedError("M3: implement IncidentService.plan")
