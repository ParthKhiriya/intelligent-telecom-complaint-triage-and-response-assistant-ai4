# Owner: M2 (Data)
"""In-memory implementation of every repository in repositories/base.py. Used by ALL tests and for a database-free demo.

Transaction model: __enter__ takes a lock (one writer at a time, like a serialised transaction) and snapshots the
store with deepcopy; leaving without commit() restores the snapshot. Simple and obviously correct, which is what a
test double should be; it is O(size of store) per transaction, fine for demo-sized data.
"""
from __future__ import annotations

import copy
import threading
from dataclasses import replace
from datetime import datetime

from app.domain.enums import CaseStatus, Category, IncidentStatus, Service
from app.domain.models import (
    Agent, AuditEvent, Candidate, ComplaintRecord, DecisionRecord, DraftRecord, EvidenceLink, Incident,
    KnowledgeItem, Link, TriageRecord,
)
from app.repositories.base import UnitOfWork, UnitOfWorkFactory

_URGENCY_RANK = {"high": 0, "medium": 1, "low": 2}


class MemoryStore:
    """All the data, as plain dicts and lists. One instance is shared by every unit of work of a factory."""

    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.complaints: dict[str, ComplaintRecord] = {}
        self.triage: dict[str, TriageRecord] = {}
        self.links: dict[str, list[Link]] = {}
        self.incidents: dict[str, Incident] = {}
        self.knowledge: dict[str, KnowledgeItem] = {}
        self.evidence: dict[str, list[EvidenceLink]] = {}
        self.drafts: dict[str, list[DraftRecord]] = {}
        self.decisions: dict[str, DecisionRecord] = {}
        self.audit: dict[str, list[AuditEvent]] = {}
        self.agents: dict[str, Agent] = {}
        self.next_audit_id = 1

    def snapshot(self) -> dict:
        return {k: copy.deepcopy(v) for k, v in self.__dict__.items() if k != "lock"}

    def restore(self, snap: dict) -> None:
        for k, v in snap.items():
            setattr(self, k, v)


class _Complaints:
    def __init__(self, s: MemoryStore):
        self.s = s

    def add(self, record: ComplaintRecord) -> None:
        if record.id in self.s.complaints:
            raise ValueError(f"complaint {record.id} already exists")
        self.s.complaints[record.id] = record

    def get(self, complaint_id: str) -> ComplaintRecord | None:
        return self.s.complaints.get(complaint_id)

    def recent_candidates(self, service: Service, since: datetime, exclude_id: str | None = None) -> list[Candidate]:
        out = []
        for c in self.s.complaints.values():
            t = self.s.triage.get(c.id)
            if c.service == service and c.received_at >= since and c.id != exclude_id and t is not None:
                out.append(Candidate(complaint=c, category=t.category))
        return sorted(out, key=lambda x: x.complaint.received_at, reverse=True)

    def list_page(self, *, status, category, urgency, needs_human, incident_id, page, page_size):
        rows = []
        for c in self.s.complaints.values():
            t = self.s.triage.get(c.id)
            if status and c.status != status:
                continue
            if incident_id and c.incident_id != incident_id:
                continue
            if category and (t is None or t.category != category):
                continue
            if urgency and (t is None or t.urgency != urgency):
                continue
            if needs_human is not None and (t is None or t.needs_human != needs_human):
                continue
            rows.append((c, t))
        # high urgency first, then newest first (two stable sorts: last key applied first)
        rows.sort(key=lambda r: r[0].received_at, reverse=True)
        rows.sort(key=lambda r: _URGENCY_RANK.get(str(r[1].urgency) if r[1] else "low", 2))
        start = (page - 1) * page_size
        return rows[start:start + page_size], len(rows)

    def set_incident(self, complaint_id: str, incident_id: str) -> None:
        self.s.complaints[complaint_id].incident_id = incident_id

    def set_duplicate_of(self, complaint_id: str, original_id: str) -> None:
        self.s.complaints[complaint_id].duplicate_of = original_id

    def mark_decided_if_version(self, complaint_id: str, expected_version: int) -> bool:
        c = self.s.complaints.get(complaint_id)
        if c is None or c.version != expected_version or c.status == CaseStatus.DECIDED:
            return False
        c.status, c.version = CaseStatus.DECIDED, c.version + 1
        return True


class _Triage:
    def __init__(self, s: MemoryStore):
        self.s = s

    def save(self, record: TriageRecord) -> None:
        self.s.triage[record.complaint_id] = record  # upsert

    def get(self, complaint_id: str) -> TriageRecord | None:
        return self.s.triage.get(complaint_id)


class _Links:
    def __init__(self, s: MemoryStore):
        self.s = s

    def add_all(self, complaint_id: str, links) -> None:
        existing = self.s.links.setdefault(complaint_id, [])
        seen = {l.related_complaint_id for l in existing}
        for l in links:
            if l.related_complaint_id == complaint_id:
                raise ValueError("a complaint cannot link to itself")
            if l.related_complaint_id not in seen:  # composite primary key: no duplicate pair
                existing.append(l)
                seen.add(l.related_complaint_id)

    def list_for(self, complaint_id: str) -> list[Link]:
        return list(self.s.links.get(complaint_id, []))


class _Incidents:
    def __init__(self, s: MemoryStore):
        self.s = s

    def find_open(self, service, location_norm, category, since):
        best = None
        for i in self.s.incidents.values():
            if (i.service == service and i.location_norm == location_norm and i.category == category
                    and i.status != IncidentStatus.RESOLVED and i.last_seen_at >= since):
                if best is None or i.last_seen_at > best.last_seen_at:
                    best = i
        return best

    def create(self, incident: Incident) -> None:
        self.s.incidents[incident.id] = incident

    def increment(self, incident_id: str, seen_at: datetime) -> None:
        i = self.s.incidents[incident_id]
        i.complaint_count += 1
        i.last_seen_at = max(i.last_seen_at, seen_at)

    def get(self, incident_id: str) -> Incident | None:
        return self.s.incidents.get(incident_id)

    def list_page(self, *, status, service, page, page_size):
        rows = [i for i in self.s.incidents.values()
                if (not status or i.status == status) and (not service or i.service == service)]
        rows.sort(key=lambda i: i.last_seen_at, reverse=True)
        start = (page - 1) * page_size
        return rows[start:start + page_size], len(rows)


class _Knowledge:
    def __init__(self, s: MemoryStore):
        self.s = s

    def upsert_many(self, items) -> None:
        for k in items:
            self.s.knowledge[k.id] = k

    def list_approved(self) -> list[KnowledgeItem]:
        return [k for k in self.s.knowledge.values() if k.approved]

    def get(self, knowledge_id: str) -> KnowledgeItem | None:
        return self.s.knowledge.get(knowledge_id)


class _Evidence:
    def __init__(self, s: MemoryStore):
        self.s = s

    def add_all(self, rows) -> None:
        for r in rows:
            self.s.evidence.setdefault(r.complaint_id, []).append(r)

    def list_for(self, complaint_id: str) -> list[EvidenceLink]:
        return sorted(self.s.evidence.get(complaint_id, []), key=lambda r: r.rank)


class _Drafts:
    def __init__(self, s: MemoryStore):
        self.s = s

    def add(self, record: DraftRecord) -> None:
        self.s.drafts.setdefault(record.complaint_id, []).append(record)

    def list_for(self, complaint_id: str) -> list[DraftRecord]:
        return sorted(self.s.drafts.get(complaint_id, []), key=lambda d: d.created_at)


class _Decisions:
    def __init__(self, s: MemoryStore):
        self.s = s

    def add(self, record: DecisionRecord) -> None:
        if record.complaint_id in self.s.decisions:  # UNIQUE(complaint_id): one decision per case
            raise ValueError("complaint already has a decision")
        self.s.decisions[record.complaint_id] = record

    def get_for(self, complaint_id: str) -> DecisionRecord | None:
        return self.s.decisions.get(complaint_id)

    def list_between(self, start: datetime, end: datetime) -> list[DecisionRecord]:
        return [d for d in self.s.decisions.values() if start <= d.decided_at <= end]


class _Audit:
    """No update or delete method on purpose: the audit trail is append-only."""

    def __init__(self, s: MemoryStore):
        self.s = s

    def append(self, event: AuditEvent) -> None:
        stored = replace(event, id=self.s.next_audit_id)
        self.s.next_audit_id += 1
        self.s.audit.setdefault(event.complaint_id, []).append(stored)

    def list_for(self, complaint_id: str) -> list[AuditEvent]:
        return sorted(self.s.audit.get(complaint_id, []), key=lambda e: (e.created_at, e.id))


class _Agents:
    def __init__(self, s: MemoryStore):
        self.s = s

    def add(self, agent: Agent) -> None:
        if any(a.email == agent.email for a in self.s.agents.values()):
            raise ValueError("email already registered")
        self.s.agents[agent.id] = agent

    def get_by_email(self, email: str) -> Agent | None:
        return next((a for a in self.s.agents.values() if a.email == email), None)

    def get(self, agent_id: str) -> Agent | None:
        return self.s.agents.get(agent_id)


class MemoryUnitOfWork:
    def __init__(self, store: MemoryStore):
        self._store = store
        self._snapshot: dict | None = None
        self._committed = False
        self.complaints, self.triage, self.links = _Complaints(store), _Triage(store), _Links(store)
        self.incidents, self.knowledge, self.evidence = _Incidents(store), _Knowledge(store), _Evidence(store)
        self.drafts, self.decisions, self.audit = _Drafts(store), _Decisions(store), _Audit(store)
        self.agents = _Agents(store)

    def __enter__(self) -> "MemoryUnitOfWork":
        self._store.lock.acquire()
        self._snapshot, self._committed = self._store.snapshot(), False
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        try:
            if exc_type is not None or not self._committed:
                self.rollback()
        finally:
            self._snapshot = None
            self._store.lock.release()

    def commit(self) -> None:
        self._committed = True
        self._snapshot = self._store.snapshot()  # later changes in the same block roll back to this point

    def rollback(self) -> None:
        if self._snapshot is not None:
            self._store.restore(copy.deepcopy(self._snapshot))


def make_memory_uow_factory() -> UnitOfWorkFactory:
    """Each call gives a UnitOfWork that shares ONE underlying store created here."""
    store = MemoryStore()
    return lambda: MemoryUnitOfWork(store)
