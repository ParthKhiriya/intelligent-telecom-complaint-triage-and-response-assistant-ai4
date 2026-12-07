# Owner: M1 (Platform)
"""Orchestrator: runs the nine pipeline steps for ONE complaint and saves everything in ONE transaction (Step 2 and 4)."""
from __future__ import annotations

from app.core.config import Settings
from app.domain.ports import (
    ActionRecommenderPort, ClassifierPort, DrafterPort, IncidentPlannerPort, LinkDetectorPort, MaskerPort, PolicyPort,
    RetrieverPort,
)
from app.ml.embedder import Embedder
from app.repositories.base import UnitOfWorkFactory
from app.schemas.complaints import CaseView, ComplaintIn


class TriageService:
    """triage(dto: ComplaintIn) -> CaseView. Order (see docs/01-design/LLD.md section 3):
    mask -> normalise+hash -> embed -> classify -> candidates -> links -> incident plan -> urgency -> retrieve ->
    policy -> action -> draft(+guardrail) -> persist (one transaction, with audit events) -> CaseView."""

    def __init__(self, *, settings: Settings, uow_factory: UnitOfWorkFactory, masker: MaskerPort, embedder: Embedder,
                 classifier: ClassifierPort, link_detector: LinkDetectorPort, incident_planner: IncidentPlannerPort,
                 retriever: RetrieverPort, policy: PolicyPort, recommender: ActionRecommenderPort, drafter: DrafterPort):
        self.settings, self.uow_factory = settings, uow_factory
        self.masker, self.embedder, self.classifier = masker, embedder, classifier
        self.link_detector, self.incident_planner = link_detector, incident_planner
        self.retriever, self.policy, self.recommender, self.drafter = retriever, policy, recommender, drafter

    def triage(self, dto: ComplaintIn) -> CaseView:
        raise NotImplementedError("M1 (Step 2): implement TriageService.triage")
