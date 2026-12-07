# Owner: M1 (Platform)  [shared contract: change only by agreement of all members]
"""Plain data objects passed between pipeline steps and repositories.

They hold data and nothing else (no database or HTTP knowledge), so every member can build and test
their own part with hand-made instances. Timestamps are always timezone-aware.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.domain.enums import (
    ActionCode, CaseStatus, Category, Channel, DecisionAction, FallbackKind, IncidentStatus,
    KnowledgeType, LinkType, Role, Service, Urgency,
)


# ---------------------------------------------------------------- M3: text understanding
@dataclass
class MaskResult:
    text: str  # text with personal data replaced by tokens such as [PHONE]
    masked_counts: dict[str, int] = field(default_factory=dict)  # e.g. {"PHONE": 1}


@dataclass
class Classification:
    category: Category
    confidence: float  # probability of the top category (0..1)
    margin: float  # top probability minus second-best probability
    scores: dict[str, float]  # all five categories, summing to ~1
    intent: str  # e.g. "no_service", "recharge_not_credited"
    top_terms: list[str] = field(default_factory=list)  # words that pushed the decision (explanation)
    model_version: str = "unknown"


@dataclass
class UrgencyAssessment:
    urgency: Urgency
    reasons: list[str] = field(default_factory=list)  # e.g. ["related_incident_count>=3"]


@dataclass
class ComplaintRecord:
    """A stored complaint (facts only; machine opinions live in TriageRecord)."""
    id: str
    text_masked: str
    text_hash: str
    reported_at: datetime
    received_at: datetime
    service: Service = Service.OTHER
    channel: Channel = Channel.WEB
    customer_ref: str | None = None
    location_raw: str | None = None
    location_norm: str | None = None  # e.g. "jodhpur/sardarpura"
    embedding: list[float] | None = None
    status: CaseStatus = CaseStatus.TRIAGED
    incident_id: str | None = None
    duplicate_of: str | None = None
    version: int = 1  # optimistic lock counter


@dataclass
class Candidate:
    """A recent complaint plus the category it was given; input to duplicate detection."""
    complaint: ComplaintRecord
    category: Category


@dataclass
class Link:
    related_complaint_id: str
    link_type: LinkType
    similarity: float
    reason: str  # human-readable, shown in the UI


@dataclass
class Incident:
    id: str
    category: Category
    service: Service
    location_norm: str | None
    status: IncidentStatus
    complaint_count: int
    first_seen_at: datetime
    last_seen_at: datetime
    bulletin_id: str | None = None


@dataclass
class IncidentPlan:
    """What IncidentService decides; TriageService performs it inside the transaction."""
    action: str  # "none" | "attach" | "create"
    incident: Incident | None = None


# ---------------------------------------------------------------- M4: knowledge, action, draft
@dataclass
class KnowledgeItem:
    id: str  # citation id, e.g. "FAQ-NET-02", "BUL-JDH-03"
    type: KnowledgeType
    title: str
    body: str
    category: Category | None = None  # None = applies to any category
    service: Service | None = None
    location_norm: str | None = None  # city-level ("jodhpur") or area-level ("jodhpur/sardarpura")
    valid_from: datetime | None = None
    valid_to: datetime | None = None
    approved: bool = True
    embedding: list[float] | None = None


@dataclass
class Evidence:
    id: str
    type: KnowledgeType
    title: str
    score: float
    snippet: str


@dataclass
class PolicyResult:
    needs_human: bool
    fallback: FallbackKind | None = None
    reasons: list[str] = field(default_factory=list)  # e.g. ["low_confidence", "no_evidence"]


@dataclass
class CaseContext:
    """Everything the action recommender and the drafter need to know about one case."""
    text_masked: str
    classification: Classification
    urgency: UrgencyAssessment
    policy: PolicyResult
    service: Service = Service.OTHER
    location_norm: str | None = None
    links: list[Link] = field(default_factory=list)
    incident: Incident | None = None
    evidence: list[Evidence] = field(default_factory=list)


@dataclass
class SuggestedAction:
    code: ActionCode
    text: str
    evidence_ids: list[str] = field(default_factory=list)


@dataclass
class DraftRequest:
    """What a draft provider receives. Real LLMs use system/user; the template provider uses action+context."""
    system: str
    user: str
    action: SuggestedAction
    context: CaseContext


@dataclass
class Violation:
    rule: str  # refund_promise | time_commitment | unsupported_outage_claim | unsupported_number | pii_leak | account_action_claim
    match: str


@dataclass
class GuardrailResult:
    passed: bool
    violations: list[Violation] = field(default_factory=list)


@dataclass
class Draft:
    text: str
    provider: str  # "template" | "openrouter" | "gemini"
    prompt_version: str = "draft_v1"
    guardrail_passed: bool = True
    violations: list[Violation] = field(default_factory=list)
    rejected: "Draft | None" = None  # the unsafe first attempt, kept for audit when a fallback replaced it
    trace: list[dict] = field(default_factory=list)  # one entry per LLM/template attempt: prompts, raw output, guardrail verdict


# ---------------------------------------------------------------- M2: storage and cases
@dataclass
class TriageRecord:
    complaint_id: str
    category: Category
    category_confidence: float
    category_margin: float
    category_scores: dict[str, float]
    intent: str
    urgency: Urgency
    urgency_reasons: list[str]
    needs_human: bool
    fallback_reasons: list[str]
    action_code: ActionCode
    action_text: str
    action_evidence_ids: list[str]
    model_version: str
    processing_ms: int
    top_terms: list[str] = field(default_factory=list)


@dataclass
class DraftRecord:
    id: str
    complaint_id: str
    created_at: datetime
    draft: Draft


@dataclass
class DecisionRecord:
    id: str
    complaint_id: str
    agent_id: str
    action: DecisionAction
    final_text: str | None
    edited: bool
    edit_distance: int
    triage_seconds: int
    decided_at: datetime
    note: str | None = None


@dataclass
class AuditEvent:
    complaint_id: str
    actor: str  # "system" or an agent id
    event_type: str
    payload: dict[str, Any]
    created_at: datetime
    id: int | None = None  # assigned by storage


@dataclass
class Agent:
    id: str
    email: str
    password_hash: str
    role: Role
    created_at: datetime | None = None


@dataclass
class EvidenceLink:
    """Row of case_evidence: which knowledge item was cited for a complaint."""
    complaint_id: str
    knowledge_id: str
    rank: int
    score: float
