# Owner: M1 (Platform)  [shared API contract: the frontend (M2) codes against these shapes, see docs/01-design/API.md]
"""Request/response DTOs for complaints. Validation happens HERE, at the boundary, so everything inside can trust the data."""
from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core import clock
from app.core.config import get_settings
from app.domain.enums import ActionCode, Category, Channel, IncidentStatus, KnowledgeType, LinkType, Service, Urgency

_CONTROL_CHARS = re.compile(r"[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f​-‍﻿]")
_HAS_WORD_CHAR = re.compile(r"\w", re.UNICODE)
_LOCATION_OK = re.compile(r"^[\w\s,\-/.'()]+$", re.UNICODE)
_CUSTOMER_REF = re.compile(r"^CUST-[0-9]{4,10}$")


class ComplaintIn(BaseModel):
    """POST /api/v1/complaints body (FR-01)."""
    model_config = ConfigDict(extra="forbid")  # unknown fields (typos like "servce") -> 422

    text: str
    channel: Channel = Channel.WEB
    service: Service = Service.OTHER
    location: str | None = None
    reported_at: datetime | None = None  # default: now (set by the service)
    customer_ref: str | None = None

    @field_validator("text")
    @classmethod
    def _clean_text(cls, v: str) -> str:
        s = get_settings()
        v = _CONTROL_CHARS.sub("", v).strip()
        if not _HAS_WORD_CHAR.search(v):
            raise ValueError("must contain words, not only punctuation")
        if len(v) < s.text_min_len:
            raise ValueError(f"must be at least {s.text_min_len} characters")
        if len(v) > s.text_max_len:
            raise ValueError(f"must be at most {s.text_max_len} characters")
        return v

    @field_validator("location")
    @classmethod
    def _check_location(cls, v: str | None) -> str | None:
        if v is None:
            return None
        s = get_settings()
        v = v.strip()
        if not (s.location_min_len <= len(v) <= s.location_max_len):
            raise ValueError(f"must be {s.location_min_len}-{s.location_max_len} characters")
        if not _LOCATION_OK.match(v):
            raise ValueError("contains characters that are not allowed")
        return v

    @field_validator("customer_ref")
    @classmethod
    def _check_customer_ref(cls, v: str | None) -> str | None:
        if v is not None and not _CUSTOMER_REF.match(v):
            raise ValueError("must look like CUST-12345 (4-10 digits)")
        return v

    @field_validator("reported_at")
    @classmethod
    def _check_reported_at(cls, v: datetime | None) -> datetime | None:
        if v is None:
            return None
        if v.tzinfo is None:
            raise ValueError("must include a timezone, e.g. 2026-12-07T08:15:00+05:30")
        s, now = get_settings(), clock.now()
        if v > now + timedelta(minutes=s.clock_skew_minutes):
            raise ValueError("must not be in the future")
        if v < now - timedelta(days=s.max_complaint_age_days):
            raise ValueError(f"must not be older than {s.max_complaint_age_days} days")
        return v


# ----------------------------------------------------------------------------- responses
class ClassificationOut(BaseModel):
    category: Category
    confidence: float
    margin: float
    scores: dict[str, float]
    top_terms: list[str] = []
    intent: str
    urgency: Urgency
    urgency_reasons: list[str] = []


class LinkOut(BaseModel):
    complaint_id: str
    link_type: LinkType
    similarity: float
    reason: str


class IncidentOut(BaseModel):
    id: str
    status: IncidentStatus
    complaint_count: int


class EvidenceOut(BaseModel):
    id: str
    type: KnowledgeType
    title: str
    score: float
    snippet: str


class ActionOut(BaseModel):
    code: ActionCode
    text: str
    evidence_ids: list[str] = []


class ViolationOut(BaseModel):
    rule: str
    match: str


class DraftOut(BaseModel):
    text: str
    provider: str
    guardrail_passed: bool
    violations: list[ViolationOut] = []


class CaseView(BaseModel):
    """Full case returned by POST /complaints (201) and GET /complaints/{id}."""
    id: str
    status: Literal["triaged", "needs_human", "decided"]
    version: int
    received_at: datetime
    text_masked: str
    service: Service
    location: str | None = None
    customer_ref: str | None = None
    missing_fields: list[str] = []
    classification: ClassificationOut
    links: list[LinkOut] = []
    incident: IncidentOut | None = None
    evidence: list[EvidenceOut] = []
    needs_human: bool
    fallback_reasons: list[str] = []
    suggested_action: ActionOut
    draft: DraftOut
    processing_ms: int = 0
    llm_trace: list[dict] = []
    decision: dict | None = None


class CaseSummary(BaseModel):
    """One row of the inbox list."""
    id: str
    status: str
    received_at: datetime
    category: Category
    urgency: Urgency
    needs_human: bool
    snippet: str
    incident_id: str | None = None


class Page(BaseModel):
    items: list[CaseSummary]
    page: int
    page_size: int
    total: int
