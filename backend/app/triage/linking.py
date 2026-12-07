# Owner: M3 (ML)
"""FR-03: duplicate and related-incident linking with gating rules (precision first). See ADR-006."""
from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Sequence

import numpy as np

from app.core.config import Settings
from app.domain.enums import Category, IncidentStatus, LinkType
from app.domain.models import Candidate, ComplaintRecord, Incident, IncidentPlan, Link


def _cosine(a, b) -> float | None:
    """Dot product of two unit vectors; None when either embedding is missing (semantic checks are then skipped)."""
    if a is None or b is None or len(a) != len(b):  # different lengths: stored by another embedder, not comparable
        return None
    return float(np.dot(np.asarray(a, dtype=np.float32), np.asarray(b, dtype=np.float32)))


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
        cfg, links = self.settings, []
        dup_window = timedelta(hours=cfg.duplicate_window_hours)
        inc_window = timedelta(hours=cfg.incident_window_hours)
        for cand in candidates:
            c = cand.complaint
            if c.id == new.id:
                continue
            sim = _cosine(new.embedding, c.embedding)
            same_customer = new.customer_ref is not None and new.customer_ref == c.customer_ref
            within_dup = abs(new.received_at - c.received_at) <= dup_window
            if same_customer and within_dup and new.text_hash == c.text_hash:
                links.append(Link(c.id, LinkType.EXACT_DUPLICATE, 1.0, "same customer, identical text"))
            elif same_customer and within_dup and cand.category == new_category and sim is not None                     and sim >= cfg.semantic_dup_threshold:
                links.append(Link(c.id, LinkType.SEMANTIC_DUPLICATE, sim, f"same customer, similar text ({sim:.2f})"))
            elif (not same_customer and c.service == new.service and new.location_norm is not None
                  and c.location_norm == new.location_norm and cand.category == new_category
                  and abs(new.reported_at - c.reported_at) <= inc_window
                  and sim is not None and sim >= cfg.related_threshold):
                minutes = int(abs(new.reported_at - c.reported_at).total_seconds() // 60)
                links.append(Link(c.id, LinkType.RELATED_INCIDENT, sim,
                                  f"different customer, same service and area, {minutes} min apart, similarity {sim:.2f}"))
        return sorted(links, key=lambda l: -l.similarity)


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
        if existing_open_incident is not None:
            return IncidentPlan(action="attach", incident=existing_open_incident)
        related = sum(l.link_type == LinkType.RELATED_INCIDENT for l in links)
        if related + 1 >= self.settings.incident_min_complaints:
            # SUSPECTED, never confirmed: we have no network telemetry, only a pattern in complaints.
            incident = Incident(id=str(uuid.uuid4()), category=category, service=new.service, location_norm=new.location_norm,
                                status=IncidentStatus.SUSPECTED, complaint_count=related + 1,
                                first_seen_at=new.reported_at, last_seen_at=new.reported_at)
            return IncidentPlan(action="create", incident=incident)
        return IncidentPlan(action="none")
