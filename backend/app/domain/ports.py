# Owner: M1 (Platform)  [shared contract: change only by agreement of all members]
"""Interfaces (Protocols) of the pipeline steps. TriageService depends on THESE, never on concrete classes,
so each member can build and test their step alone, and "use technology B" means one new class + one config line.
Protocols for storage live in repositories/base.py, embeddings in ml/embedder.py, LLMs in llm/base.py."""
from __future__ import annotations

from datetime import datetime
from typing import Protocol, Sequence, runtime_checkable

from app.domain.enums import Category, Service
from app.domain.models import (
    Candidate, CaseContext, Classification, ComplaintRecord, Draft, Evidence, GuardrailResult, Incident,
    IncidentPlan, Link, MaskResult, PolicyResult, SuggestedAction, UrgencyAssessment,
)


@runtime_checkable
class MaskerPort(Protocol):  # M3
    def mask(self, text: str) -> MaskResult: ...


@runtime_checkable
class ClassifierPort(Protocol):  # M3
    def predict(self, text: str) -> Classification: ...

    def assess_urgency(self, category: Category, text: str, related_count: int) -> UrgencyAssessment: ...


@runtime_checkable
class LinkDetectorPort(Protocol):  # M3
    def find_links(self, new: ComplaintRecord, new_category: Category, candidates: Sequence[Candidate]) -> list[Link]: ...


@runtime_checkable
class IncidentPlannerPort(Protocol):  # M3
    def plan(self, new: ComplaintRecord, category: Category, links: Sequence[Link],
             existing_open_incident: Incident | None) -> IncidentPlan: ...


@runtime_checkable
class PolicyPort(Protocol):  # M3
    def evaluate(self, classification: Classification, evidence: Sequence[Evidence], text_masked: str) -> PolicyResult: ...


@runtime_checkable
class RetrieverPort(Protocol):  # M4
    def retrieve(self, query_vector: Sequence[float] | None, category: Category, service: Service,
                 location_norm: str | None, reported_at: datetime) -> list[Evidence]: ...


@runtime_checkable
class ActionRecommenderPort(Protocol):  # M4
    def recommend(self, ctx: CaseContext) -> SuggestedAction: ...


@runtime_checkable
class GuardrailPort(Protocol):  # M4
    def check(self, draft_text: str, source_texts: Sequence[str], evidence: Sequence[Evidence]) -> GuardrailResult: ...


@runtime_checkable
class DrafterPort(Protocol):  # M4
    def draft(self, ctx: CaseContext, action: SuggestedAction) -> Draft: ...
