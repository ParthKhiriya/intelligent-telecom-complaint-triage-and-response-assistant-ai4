# Owner: M1 (Platform)
"""Orchestrator: runs the pipeline steps for ONE complaint and saves everything in ONE transaction (Step 2 and 4)."""
from __future__ import annotations

import logging
import time
import uuid
from datetime import timedelta

from app.core import clock
from app.core.config import Settings
from app.core.errors import NotFound
from app.domain.enums import CaseStatus, LinkType
from app.domain.models import (
    AuditEvent, CaseContext, ComplaintRecord, DraftRecord, EvidenceLink, TriageRecord,
)
from app.domain.ports import (
    ActionRecommenderPort, ClassifierPort, DrafterPort, IncidentPlannerPort, LinkDetectorPort, MaskerPort, PolicyPort,
    RetrieverPort,
)
from app.ml.embedder import Embedder
from app.repositories.base import UnitOfWork, UnitOfWorkFactory
from app.schemas.complaints import (
    ActionOut, CaseSummary, CaseView, ClassificationOut, ComplaintIn, DraftOut, EvidenceOut, IncidentOut, LinkOut, Page,
    ViolationOut,
)
from app.triage.normalize import normalize_location, text_hash

log = logging.getLogger(__name__)
_DUPLICATE_TYPES = (LinkType.EXACT_DUPLICATE, LinkType.SEMANTIC_DUPLICATE)


class TriageService:
    """triage(dto: ComplaintIn) -> CaseView. Order (see docs/01-design/LLD.md section 3):
    mask -> normalise+hash -> embed -> classify -> candidates -> links -> incident plan -> urgency -> retrieve ->
    policy -> action -> draft(+guardrail) -> persist (one transaction, with audit events) -> CaseView.

    Why the view is rebuilt from storage after saving: one code path then serves both POST and GET, so what the agent
    sees right after submitting is exactly what a later reload shows."""

    def __init__(self, *, settings: Settings, uow_factory: UnitOfWorkFactory, masker: MaskerPort, embedder: Embedder,
                 classifier: ClassifierPort, link_detector: LinkDetectorPort, incident_planner: IncidentPlannerPort,
                 retriever: RetrieverPort, policy: PolicyPort, recommender: ActionRecommenderPort, drafter: DrafterPort):
        self.settings, self.uow_factory = settings, uow_factory
        self.masker, self.embedder, self.classifier = masker, embedder, classifier
        self.link_detector, self.incident_planner = link_detector, incident_planner
        self.retriever, self.policy, self.recommender, self.drafter = retriever, policy, recommender, drafter

    # ------------------------------------------------------------------ write path
    def triage(self, dto: ComplaintIn) -> CaseView:
        started = time.perf_counter()
        now = clock.now()
        masked = self.masker.mask(dto.text)  # privacy first: nothing below ever sees the raw text
        embedding = self._embed(masked.text)
        classification = self.classifier.predict(masked.text)
        record = ComplaintRecord(
            id=str(uuid.uuid4()), text_masked=masked.text, text_hash=text_hash(masked.text),
            reported_at=dto.reported_at or now, received_at=now, service=dto.service, channel=dto.channel,
            customer_ref=dto.customer_ref, location_raw=dto.location, location_norm=normalize_location(dto.location),
            embedding=embedding)

        with self.uow_factory() as uow:
            since = now - timedelta(hours=max(self.settings.duplicate_window_hours, self.settings.incident_window_hours))
            candidates = uow.complaints.recent_candidates(record.service, since)
            links = self.link_detector.find_links(record, classification.category, candidates)
            open_incident = uow.incidents.find_open(record.service, record.location_norm, classification.category,
                                                    now - timedelta(hours=self.settings.incident_window_hours))
            plan = self.incident_planner.plan(record, classification.category, links, open_incident)
            incident = plan.incident if plan.action != "none" else None
            urgency = self.classifier.assess_urgency(classification.category, masked.text,
                                                     self._related_count(plan, open_incident))
            evidence = self.retriever.retrieve(embedding, classification.category, record.service,
                                               record.location_norm, record.reported_at)
            policy = self.policy.evaluate(classification, evidence, masked.text)
            ctx = CaseContext(text_masked=masked.text, classification=classification, urgency=urgency, policy=policy,
                              service=record.service, location_norm=record.location_norm, links=links,
                              incident=incident, evidence=evidence)
            action = self.recommender.recommend(ctx)
            draft = self.drafter.draft(ctx, action)

            record.status = CaseStatus.NEEDS_HUMAN if policy.needs_human else CaseStatus.TRIAGED
            record.incident_id = incident.id if incident else None
            record.duplicate_of = next((l.related_complaint_id for l in links if l.link_type in _DUPLICATE_TYPES), None)
            processing_ms = int((time.perf_counter() - started) * 1000)
            triage_row = TriageRecord(
                complaint_id=record.id, category=classification.category, category_confidence=classification.confidence,
                category_margin=classification.margin, category_scores=classification.scores, intent=classification.intent,
                urgency=urgency.urgency, urgency_reasons=urgency.reasons, needs_human=policy.needs_human,
                fallback_reasons=policy.reasons, action_code=action.code, action_text=action.text,
                action_evidence_ids=action.evidence_ids, model_version=classification.model_version,
                processing_ms=processing_ms, top_terms=classification.top_terms)
            self._persist(uow, record, triage_row, plan, links, evidence, draft, masked.masked_counts, now)
            uow.commit()
            view = self._view(uow, record.id)
        log.info("triaged complaint %s category=%s urgency=%s needs_human=%s in %d ms", record.id,
                 classification.category, urgency.urgency, policy.needs_human, processing_ms)
        return view

    def _embed(self, text: str) -> list[float] | None:
        try:
            return self.embedder.embed([text])[0].tolist()
        except Exception:  # an embedding failure must degrade the case (no linking/evidence), never lose the complaint
            log.exception("embedding failed; continuing without a vector")
            return None

    @staticmethod
    def _related_count(plan, open_incident) -> int:
        """How many complaints the incident has INCLUDING this one (drives the 'related_incident_count>=3' urgency rule)."""
        if plan.action == "create" and plan.incident:
            return plan.incident.complaint_count
        if plan.action == "attach" and open_incident:
            return open_incident.complaint_count + 1
        return 0

    def _persist(self, uow: UnitOfWork, record, triage_row, plan, links, evidence, draft, masked_counts, now) -> None:
        # Order respects foreign keys: incident, then complaint, then rows that point at the complaint.
        if plan.action == "create":
            uow.incidents.create(plan.incident)
        elif plan.action == "attach":
            uow.incidents.increment(plan.incident.id, record.reported_at)
        uow.complaints.add(record)
        uow.triage.save(triage_row)
        uow.links.add_all(record.id, links)
        for link in links:  # earlier complaints of a newly created incident join it too
            if plan.action == "create" and link.link_type == LinkType.RELATED_INCIDENT:
                uow.complaints.set_incident(link.related_complaint_id, plan.incident.id)
        uow.evidence.add_all([EvidenceLink(record.id, e.id, rank, e.score) for rank, e in enumerate(evidence, 1)])
        if draft.rejected is not None:  # keep the unsafe attempt for the audit trail, shown only to auditors
            uow.drafts.add(DraftRecord(str(uuid.uuid4()), record.id, now, draft.rejected))
        uow.drafts.add(DraftRecord(str(uuid.uuid4()), record.id, now + timedelta(milliseconds=1), draft))
        events = [("complaint_received", {"masked_counts": masked_counts}),
                  ("classified", {"category": str(triage_row.category), "confidence": round(triage_row.category_confidence, 3),
                                  "urgency": str(triage_row.urgency), "needs_human": triage_row.needs_human,
                                  "fallback_reasons": triage_row.fallback_reasons}),
                  ("action_suggested", {"code": str(triage_row.action_code), "evidence_ids": triage_row.action_evidence_ids}),
                  ("draft_generated", {"provider": draft.provider, "guardrail_passed": draft.guardrail_passed})]
        events.append(("llm_trace", {"attempts": draft.trace}))  # full prompts and outputs, so every draft is traceable
        if links:
            events.insert(2, ("linked", {"links": [{"id": l.related_complaint_id, "type": str(l.link_type)} for l in links]}))
        if draft.rejected is not None:
            events.append(("guardrail_rejected", {"rules": [v.rule for v in draft.rejected.violations]}))
        for n, (kind, payload) in enumerate(events):
            uow.audit.append(AuditEvent(complaint_id=record.id, actor="system", event_type=kind, payload=payload,
                                        created_at=now + timedelta(microseconds=n)))

    # ------------------------------------------------------------------ read path
    def get_case(self, complaint_id: str) -> CaseView:
        with self.uow_factory() as uow:
            return self._view(uow, complaint_id)

    def list_cases(self, *, status=None, category=None, urgency=None, needs_human=None, incident_id=None,
                   page: int = 1, page_size: int | None = None) -> Page:
        size = min(page_size or self.settings.page_size_default, self.settings.page_size_max)
        with self.uow_factory() as uow:
            rows, total = uow.complaints.list_page(status=status, category=category, urgency=urgency,
                                                   needs_human=needs_human, incident_id=incident_id, page=page, page_size=size)
        items = [CaseSummary(id=c.id, status=str(c.status), received_at=c.received_at, category=t.category, urgency=t.urgency,
                             needs_human=t.needs_human, snippet=c.text_masked[:120], incident_id=c.incident_id)
                 for c, t in rows if t is not None]
        return Page(items=items, page=page, page_size=size, total=total)

    def _view(self, uow: UnitOfWork, complaint_id: str) -> CaseView:
        c, t = uow.complaints.get(complaint_id), uow.triage.get(complaint_id)
        if c is None or t is None:
            raise NotFound("Complaint not found.")
        drafts = uow.drafts.list_for(complaint_id)
        d = drafts[-1].draft  # the last draft is the one the agent sees
        incident = uow.incidents.get(c.incident_id) if c.incident_id else None
        evidence = []
        for link in uow.evidence.list_for(complaint_id):
            item = uow.knowledge.get(link.knowledge_id)
            if item is not None:
                evidence.append(EvidenceOut(id=item.id, type=item.type, title=item.title, score=link.score, snippet=item.body[:160]))
        missing = [name for name, value in (("customer_ref", c.customer_ref), ("location", c.location_raw)) if value is None]
        return CaseView(
            id=c.id, status=str(c.status), version=c.version, received_at=c.received_at, text_masked=c.text_masked,
            service=c.service, location=c.location_raw, customer_ref=c.customer_ref, missing_fields=missing,
            classification=ClassificationOut(
                category=t.category, confidence=t.category_confidence, margin=t.category_margin, scores=t.category_scores,
                top_terms=t.top_terms, intent=t.intent, urgency=t.urgency, urgency_reasons=t.urgency_reasons),
            links=[LinkOut(complaint_id=l.related_complaint_id, link_type=l.link_type, similarity=l.similarity, reason=l.reason)
                   for l in uow.links.list_for(complaint_id)],
            incident=IncidentOut(id=incident.id, status=incident.status, complaint_count=incident.complaint_count) if incident else None,
            evidence=evidence, needs_human=t.needs_human, fallback_reasons=t.fallback_reasons,
            suggested_action=ActionOut(code=t.action_code, text=t.action_text, evidence_ids=t.action_evidence_ids),
            draft=DraftOut(text=d.text, provider=d.provider, guardrail_passed=d.guardrail_passed,
                           violations=[ViolationOut(rule=v.rule, match=v.match) for v in d.violations]),
            processing_ms=t.processing_ms, llm_trace=self._trace(uow, complaint_id), decision=self._decision(uow, complaint_id))

    @staticmethod
    def _trace(uow: UnitOfWork, complaint_id: str) -> list[dict]:
        for event in uow.audit.list_for(complaint_id):
            if event.event_type == "llm_trace":
                return event.payload.get("attempts", [])
        return []

    @staticmethod
    def _decision(uow: UnitOfWork, complaint_id: str) -> dict | None:
        d = uow.decisions.get_for(complaint_id)
        if d is None:
            return None
        return {"action": str(d.action), "edited": d.edited, "edit_distance": d.edit_distance,
                "triage_seconds": d.triage_seconds, "final_text": d.final_text, "decided_at": d.decided_at.isoformat()}
