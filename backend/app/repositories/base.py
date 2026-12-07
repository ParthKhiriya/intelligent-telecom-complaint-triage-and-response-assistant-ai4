# Owner: M2 (Data)  [contract written by M1 in Step 0; M2 owns it afterwards]
"""Storage interfaces. Services see ONLY these; SQL lives in repositories/postgres, dicts in repositories/memory.

Usage pattern (Unit of Work = one transaction):

    with uow_factory() as uow:          # begins a transaction
        uow.complaints.add(record)
        uow.triage.save(triage_record)
        uow.commit()                    # without commit(), leaving the block ROLLS BACK
"""
from __future__ import annotations

from datetime import datetime
from typing import Callable, Protocol, Sequence

from app.domain.enums import Category, Service
from app.domain.models import (
    Agent, AuditEvent, Candidate, ComplaintRecord, DecisionRecord, DraftRecord, EvidenceLink, Incident,
    KnowledgeItem, Link, TriageRecord,
)


class ComplaintRepository(Protocol):
    def add(self, record: ComplaintRecord) -> None: ...
    def get(self, complaint_id: str) -> ComplaintRecord | None: ...
    def recent_candidates(self, service: Service, since: datetime, exclude_id: str | None = None) -> list[Candidate]:
        """Complaints for `service` received at/after `since`, each with its stored category."""
    def list_page(self, *, status: str | None, category: str | None, urgency: str | None,
                  needs_human: bool | None, incident_id: str | None, page: int, page_size: int
                  ) -> tuple[list[tuple[ComplaintRecord, TriageRecord | None]], int]:
        """Inbox listing: (rows, total). Sorted urgency high-first, then received_at newest-first."""
    def set_incident(self, complaint_id: str, incident_id: str) -> None: ...
    def set_duplicate_of(self, complaint_id: str, original_id: str) -> None: ...
    def mark_decided_if_version(self, complaint_id: str, expected_version: int) -> bool:
        """Atomic optimistic lock: status='decided', version+1 ONLY IF version == expected_version
        AND status != 'decided'. Returns False when nothing was updated (stale or already decided)."""


class TriageRepository(Protocol):
    def save(self, record: TriageRecord) -> None:
        """Upsert by complaint_id (1:1 with the complaint), so re-triage replaces the old opinion."""
    def get(self, complaint_id: str) -> TriageRecord | None: ...


class LinkRepository(Protocol):
    def add_all(self, complaint_id: str, links: Sequence[Link]) -> None: ...
    def list_for(self, complaint_id: str) -> list[Link]: ...


class IncidentRepository(Protocol):
    def find_open(self, service: Service, location_norm: str | None, category: Category,
                  since: datetime) -> Incident | None: ...
    def create(self, incident: Incident) -> None: ...
    def increment(self, incident_id: str, seen_at: datetime) -> None:
        """Atomically complaint_count += 1 and last_seen_at = seen_at."""
    def get(self, incident_id: str) -> Incident | None: ...
    def list_page(self, *, status: str | None, service: str | None, page: int, page_size: int
                  ) -> tuple[list[Incident], int]: ...


class KnowledgeRepository(Protocol):
    def upsert_many(self, items: Sequence[KnowledgeItem]) -> None: ...
    def list_approved(self) -> list[KnowledgeItem]: ...
    def get(self, knowledge_id: str) -> KnowledgeItem | None: ...


class EvidenceRepository(Protocol):
    def add_all(self, rows: Sequence[EvidenceLink]) -> None: ...
    def list_for(self, complaint_id: str) -> list[EvidenceLink]: ...


class DraftRepository(Protocol):
    def add(self, record: DraftRecord) -> None: ...
    def list_for(self, complaint_id: str) -> list[DraftRecord]:
        """Oldest first; the LAST one is the draft shown to the agent."""


class DecisionRepository(Protocol):
    def add(self, record: DecisionRecord) -> None: ...
    def get_for(self, complaint_id: str) -> DecisionRecord | None: ...
    def list_between(self, start: datetime, end: datetime) -> list[DecisionRecord]: ...


class AuditRepository(Protocol):
    def append(self, event: AuditEvent) -> None: ...
    def list_for(self, complaint_id: str) -> list[AuditEvent]:
        """Chronological. Append-only: there is deliberately no update or delete."""


class AgentRepository(Protocol):
    def add(self, agent: Agent) -> None: ...
    def get_by_email(self, email: str) -> Agent | None: ...
    def get(self, agent_id: str) -> Agent | None: ...


class UnitOfWork(Protocol):
    complaints: ComplaintRepository
    triage: TriageRepository
    links: LinkRepository
    incidents: IncidentRepository
    knowledge: KnowledgeRepository
    evidence: EvidenceRepository
    drafts: DraftRepository
    decisions: DecisionRepository
    audit: AuditRepository
    agents: AgentRepository

    def __enter__(self) -> "UnitOfWork": ...
    def __exit__(self, exc_type, exc, tb) -> None: ...
    def commit(self) -> None: ...
    def rollback(self) -> None: ...


UnitOfWorkFactory = Callable[[], UnitOfWork]
