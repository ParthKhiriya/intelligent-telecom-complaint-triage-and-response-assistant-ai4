# Owner: M1 (Platform)  [shared test helpers: everyone uses these; they need NO internet, NO database, NO ML download]
"""Deterministic stand-ins and builders so each member can unit-test their part alone with sample data."""
from __future__ import annotations

import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Sequence

import numpy as np

from app.core import clock
from app.domain.enums import ActionCode, CaseStatus, Category, Channel, Service, Urgency
from app.domain.models import (
    Classification, ComplaintRecord, Draft, DraftRecord, DraftRequest, TriageRecord,
)

IST = timezone(timedelta(hours=5, minutes=30))

# ------------------------------------------------------------------ FakeEmbedder
_TOPICS = [
    {"internet", "data", "4g", "5g", "network", "signal", "tower", "outage", "maintenance", "browsing", "speed", "slow", "broadband"},
    {"recharge", "recharged", "plan", "pack", "credited", "upi", "payment", "debited", "phonepe", "topup", "validity"},
    {"bill", "billed", "charged", "twice", "invoice", "postpaid", "charges", "amount"},
    {"sim", "activation", "activate", "activated", "port", "porting", "kyc", "connection"},
]


class FakeEmbedder:
    """Keyword-bucket embedder: 4 topic dimensions + 1 small constant dimension, L2-normalised.
    Related texts get high cosine, different topics low, deterministic, no model download."""
    name = "fake"
    dim = len(_TOPICS) + 1

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        rows = []
        for text in texts:
            words = re.findall(r"[a-z0-9]+", text.lower())
            vec = np.array([sum(w in topic for w in words) for topic in _TOPICS] + [0.1], dtype=np.float64)
            rows.append(vec / np.linalg.norm(vec))
        return np.vstack(rows)


# ------------------------------------------------------------------ fake LLM providers
class FailingProvider:
    """Always fails like a network outage."""
    name = "failing"

    def generate(self, request: DraftRequest, timeout: float) -> str:
        from app.llm.base import LLMError
        raise LLMError("simulated outage")


class ScriptedProvider:
    """Returns a fixed text (use it to simulate an LLM that promises a refund or obeys an injection)."""
    name = "scripted"

    def __init__(self, text: str):
        self.text = text

    def generate(self, request: DraftRequest, timeout: float) -> str:
        return self.text


# ------------------------------------------------------------------ builders
def new_id() -> str:
    return str(uuid.uuid4())


def parse_dt(value: str) -> datetime:
    return datetime.fromisoformat(value)


def make_complaint(**overrides) -> ComplaintRecord:
    """A valid ComplaintRecord; override any field. embedding defaults to None."""
    base = dict(
        id=new_id(), text_masked="No internet since morning", text_hash="h-" + uuid.uuid4().hex,
        reported_at=datetime(2026, 12, 7, 9, 0, tzinfo=IST), received_at=datetime(2026, 12, 7, 9, 0, tzinfo=IST),
        service=Service.MOBILE_DATA, channel=Channel.APP, customer_ref="CUST-10001",
        location_raw="Sardarpura, Jodhpur", location_norm="jodhpur/sardarpura",
    )
    base.update(overrides)
    return ComplaintRecord(**base)


def make_classification(category: Category = Category.NETWORK, confidence: float = 0.9, margin: float | None = None,
                        scores: dict[str, float] | None = None, intent: str = "no_service") -> Classification:
    if scores is None:
        rest = (1 - confidence) / 4
        scores = {c.value: (confidence if c == category else rest) for c in Category}
    if margin is None:
        top_two = sorted(scores.values(), reverse=True)[:2]
        margin = top_two[0] - top_two[1]
    return Classification(category=category, confidence=confidence, margin=margin, scores=scores, intent=intent,
                          top_terms=["internet"], model_version="test")


def make_triage(complaint_id: str, **overrides) -> TriageRecord:
    base = dict(
        complaint_id=complaint_id, category=Category.NETWORK, category_confidence=0.9, category_margin=0.8,
        category_scores={c.value: 0.2 for c in Category}, intent="no_service", urgency=Urgency.MEDIUM, urgency_reasons=[],
        needs_human=False, fallback_reasons=[], action_code=ActionCode.GUIDE_TROUBLESHOOTING, action_text="Guide the customer.",
        action_evidence_ids=["FAQ-NET-02"], model_version="test", processing_ms=10, top_terms=["internet"],
    )
    base.update(overrides)
    return TriageRecord(**base)


def make_draft_record(complaint_id: str, text: str = "Hello, we are sorry for the trouble.", **overrides) -> DraftRecord:
    base = dict(id=new_id(), complaint_id=complaint_id, created_at=clock.now(),
                draft=Draft(text=text, provider="template", guardrail_passed=True))
    base.update(overrides)
    return DraftRecord(**base)


def seed_case(uow, *, agent_id: str | None = None, received_at: datetime | None = None, status=CaseStatus.TRIAGED,
              draft_text: str = "Hello, we are sorry for the trouble.", **complaint_overrides):
    """Insert one complete case (agent, complaint, triage, draft) into an OPEN unit of work (does not commit).
    Returns (complaint, agent_id). Used by M2's tests and M1's end-to-end tests."""
    from app.domain.enums import Role
    from app.domain.models import Agent

    agent_id = agent_id or new_id()
    if uow.agents.get(agent_id) is None:
        uow.agents.add(Agent(id=agent_id, email=f"{agent_id[:8]}@demo.local", password_hash="x", role=Role.AGENT))
    complaint = make_complaint(status=status, **({"received_at": received_at} if received_at else {}), **complaint_overrides)
    uow.complaints.add(complaint)
    uow.triage.save(make_triage(complaint.id))
    uow.drafts.add(make_draft_record(complaint.id, draft_text))
    return complaint, agent_id
