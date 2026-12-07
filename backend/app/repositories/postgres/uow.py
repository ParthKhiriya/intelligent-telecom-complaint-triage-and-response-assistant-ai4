# Owner: M2 (Data)
"""PostgreSQL implementation (psycopg 3, raw parameterized SQL, one connection per UnitOfWork). Schema: backend/db/schema.sql.
EVERY query uses %s placeholders, never string formatting of user values, so user text can never become SQL."""
from __future__ import annotations

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from app.domain.enums import (
    ActionCode, CaseStatus, Category, Channel, DecisionAction, IncidentStatus, KnowledgeType, LinkType, Role, Service,
    Urgency,
)
from app.domain.models import (
    Agent, AuditEvent, Candidate, ComplaintRecord, DecisionRecord, Draft, DraftRecord, EvidenceLink, Incident,
    KnowledgeItem, Link, TriageRecord, Violation,
)
from app.repositories.base import UnitOfWorkFactory

_COMPLAINT_COLS = ("id, customer_ref, channel, service, location_raw, location_norm, reported_at, received_at, text_masked, "
                   "text_hash, embedding, status, incident_id, duplicate_of, version")


def _s(value) -> str | None:
    """Enums and UUIDs to plain str (so the driver never has to guess); None stays None."""
    return None if value is None else str(value)


def _complaint(r: dict) -> ComplaintRecord:
    return ComplaintRecord(
        id=str(r["id"]), customer_ref=r["customer_ref"], channel=Channel(r["channel"]), service=Service(r["service"]),
        location_raw=r["location_raw"], location_norm=r["location_norm"], reported_at=r["reported_at"],
        received_at=r["received_at"], text_masked=r["text_masked"], text_hash=r["text_hash"].strip(),
        embedding=list(r["embedding"]) if r["embedding"] is not None else None, status=CaseStatus(r["status"]),
        incident_id=_s(r["incident_id"]), duplicate_of=_s(r["duplicate_of"]), version=r["version"])


def _triage(r: dict) -> TriageRecord:
    return TriageRecord(
        complaint_id=str(r["complaint_id"]), category=Category(r["category"]), category_confidence=r["category_confidence"],
        category_margin=r["category_margin"], category_scores=r["category_scores"], intent=r["intent"],
        urgency=Urgency(r["urgency"]), urgency_reasons=list(r["urgency_reasons"]), needs_human=r["needs_human"],
        fallback_reasons=list(r["fallback_reasons"]), action_code=ActionCode(r["action_code"]), action_text=r["action_text"],
        action_evidence_ids=list(r["action_evidence_ids"]), model_version=r["model_version"],
        processing_ms=r["processing_ms"], top_terms=list(r["top_terms"]))


def _incident(r: dict) -> Incident:
    return Incident(id=str(r["id"]), category=Category(r["category"]), service=Service(r["service"]),
                    location_norm=r["location_norm"], status=IncidentStatus(r["status"]),
                    complaint_count=r["complaint_count"], first_seen_at=r["first_seen_at"],
                    last_seen_at=r["last_seen_at"], bulletin_id=r["bulletin_id"])


class _Base:
    def __init__(self, conn):
        self.conn = conn

    def one(self, sql: str, params: tuple = ()) -> dict | None:
        return self.conn.execute(sql, params).fetchone()

    def all(self, sql: str, params: tuple = ()) -> list[dict]:
        return self.conn.execute(sql, params).fetchall()


class _Complaints(_Base):
    def add(self, c: ComplaintRecord) -> None:
        if self.one("SELECT 1 AS x FROM complaints WHERE id = %s", (c.id,)):
            raise ValueError(f"complaint {c.id} already exists")
        self.conn.execute(
            f"INSERT INTO complaints ({_COMPLAINT_COLS}) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (c.id, c.customer_ref, _s(c.channel), _s(c.service), c.location_raw, c.location_norm, c.reported_at,
             c.received_at, c.text_masked, c.text_hash, c.embedding, _s(c.status), c.incident_id, c.duplicate_of, c.version))

    def get(self, complaint_id: str) -> ComplaintRecord | None:
        r = self.one(f"SELECT {_COMPLAINT_COLS} FROM complaints WHERE id = %s", (complaint_id,))
        return _complaint(r) if r else None

    def recent_candidates(self, service, since, exclude_id=None):
        rows = self.all(
            "SELECT c.id, t.category AS cat FROM complaints c JOIN triage_results t ON t.complaint_id = c.id "
            "WHERE c.service = %s AND c.received_at >= %s AND (%s::uuid IS NULL OR c.id <> %s::uuid) "
            "ORDER BY c.received_at DESC", (_s(service), since, exclude_id, exclude_id))
        return [Candidate(complaint=self.get(str(r["id"])), category=Category(r["cat"])) for r in rows]

    def list_page(self, *, status, category, urgency, needs_human, incident_id, page, page_size):
        # The WHERE text is assembled only from the fixed fragments below; every VALUE goes through %s.
        where, params = ["TRUE"], []
        for clause, value in (("c.status = %s", _s(status)), ("t.category = %s", _s(category)),
                              ("t.urgency = %s", _s(urgency)), ("t.needs_human = %s", needs_human),
                              ("c.incident_id = %s", incident_id)):
            if value is not None:
                where.append(clause)
                params.append(value)
        base = "FROM complaints c LEFT JOIN triage_results t ON t.complaint_id = c.id WHERE " + " AND ".join(where)
        total = self.one(f"SELECT count(*) AS n {base}", tuple(params))["n"]
        ids = self.all(
            f"SELECT c.id {base} ORDER BY CASE t.urgency WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END, "
            "c.received_at DESC LIMIT %s OFFSET %s", (*params, page_size, (page - 1) * page_size))
        # One extra query per row is fine at page size <= 100 and keeps the mapping code simple (see trade-offs).
        return [(self.get(str(r["id"])), self._triage_of(str(r["id"]))) for r in ids], total

    def _triage_of(self, complaint_id: str) -> TriageRecord | None:
        r = self.one("SELECT * FROM triage_results WHERE complaint_id = %s", (complaint_id,))
        return _triage(r) if r else None

    def set_incident(self, complaint_id, incident_id) -> None:
        self.conn.execute("UPDATE complaints SET incident_id = %s, updated_at = now() WHERE id = %s",
                          (incident_id, complaint_id))

    def set_duplicate_of(self, complaint_id, original_id) -> None:
        self.conn.execute("UPDATE complaints SET duplicate_of = %s, updated_at = now() WHERE id = %s",
                          (original_id, complaint_id))

    def mark_decided_if_version(self, complaint_id, expected_version) -> bool:
        # One atomic UPDATE: the WHERE clause is the lock check, so two racing decisions cannot both succeed.
        cur = self.conn.execute(
            "UPDATE complaints SET status = 'decided', version = version + 1, updated_at = now() "
            "WHERE id = %s AND version = %s AND status <> 'decided'", (complaint_id, expected_version))
        return cur.rowcount == 1


class _Triage(_Base):
    def save(self, t: TriageRecord) -> None:
        self.conn.execute(
            "INSERT INTO triage_results (complaint_id, category, category_confidence, category_margin, category_scores, "
            "intent, urgency, urgency_reasons, top_terms, needs_human, fallback_reasons, action_code, action_text, "
            "action_evidence_ids, model_version, processing_ms) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
            "ON CONFLICT (complaint_id) DO UPDATE SET category=EXCLUDED.category, "
            "category_confidence=EXCLUDED.category_confidence, category_margin=EXCLUDED.category_margin, "
            "category_scores=EXCLUDED.category_scores, intent=EXCLUDED.intent, urgency=EXCLUDED.urgency, "
            "urgency_reasons=EXCLUDED.urgency_reasons, top_terms=EXCLUDED.top_terms, needs_human=EXCLUDED.needs_human, "
            "fallback_reasons=EXCLUDED.fallback_reasons, action_code=EXCLUDED.action_code, "
            "action_text=EXCLUDED.action_text, action_evidence_ids=EXCLUDED.action_evidence_ids, "
            "model_version=EXCLUDED.model_version, processing_ms=EXCLUDED.processing_ms",
            (t.complaint_id, _s(t.category), t.category_confidence, t.category_margin, Jsonb(t.category_scores), t.intent,
             _s(t.urgency), t.urgency_reasons, t.top_terms, t.needs_human, t.fallback_reasons, _s(t.action_code),
             t.action_text, t.action_evidence_ids, t.model_version, t.processing_ms))

    def get(self, complaint_id: str) -> TriageRecord | None:
        r = self.one("SELECT * FROM triage_results WHERE complaint_id = %s", (complaint_id,))
        return _triage(r) if r else None


class _Links(_Base):
    def add_all(self, complaint_id, links) -> None:
        for l in links:
            self.conn.execute(
                "INSERT INTO complaint_links (complaint_id, related_complaint_id, link_type, similarity, reason) "
                "VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                (complaint_id, l.related_complaint_id, _s(l.link_type), l.similarity, l.reason))

    def list_for(self, complaint_id) -> list[Link]:
        rows = self.all("SELECT * FROM complaint_links WHERE complaint_id = %s ORDER BY similarity DESC", (complaint_id,))
        return [Link(str(r["related_complaint_id"]), LinkType(r["link_type"]), r["similarity"], r["reason"]) for r in rows]


class _Incidents(_Base):
    def find_open(self, service, location_norm, category, since):
        r = self.one(
            "SELECT * FROM incidents WHERE service = %s AND location_norm IS NOT DISTINCT FROM %s AND category = %s "
            "AND status <> 'resolved' AND last_seen_at >= %s ORDER BY last_seen_at DESC LIMIT 1",
            (_s(service), location_norm, _s(category), since))
        return _incident(r) if r else None

    def create(self, i: Incident) -> None:
        self.conn.execute(
            "INSERT INTO incidents (id, category, service, location_norm, status, complaint_count, first_seen_at, "
            "last_seen_at, bulletin_id) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (i.id, _s(i.category), _s(i.service), i.location_norm, _s(i.status), i.complaint_count, i.first_seen_at,
             i.last_seen_at, i.bulletin_id))

    def increment(self, incident_id, seen_at) -> None:
        # Atomic in the database: two concurrent complaints cannot both read 3 and both write 4.
        self.conn.execute("UPDATE incidents SET complaint_count = complaint_count + 1, "
                          "last_seen_at = GREATEST(last_seen_at, %s) WHERE id = %s", (seen_at, incident_id))

    def get(self, incident_id) -> Incident | None:
        r = self.one("SELECT * FROM incidents WHERE id = %s", (incident_id,))
        return _incident(r) if r else None

    def list_page(self, *, status, service, page, page_size):
        where, params = ["TRUE"], []
        for clause, value in (("status = %s", _s(status)), ("service = %s", _s(service))):
            if value is not None:
                where.append(clause)
                params.append(value)
        cond = " AND ".join(where)
        total = self.one(f"SELECT count(*) AS n FROM incidents WHERE {cond}", tuple(params))["n"]
        rows = self.all(f"SELECT * FROM incidents WHERE {cond} ORDER BY last_seen_at DESC LIMIT %s OFFSET %s",
                        (*params, page_size, (page - 1) * page_size))
        return [_incident(r) for r in rows], total


class _Knowledge(_Base):
    def upsert_many(self, items) -> None:
        for k in items:
            self.conn.execute(
                "INSERT INTO knowledge_items (id, type, title, body, category, service, location_norm, valid_from, "
                "valid_to, approved, embedding) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
                "ON CONFLICT (id) DO UPDATE SET type=EXCLUDED.type, title=EXCLUDED.title, body=EXCLUDED.body, "
                "category=EXCLUDED.category, service=EXCLUDED.service, location_norm=EXCLUDED.location_norm, "
                "valid_from=EXCLUDED.valid_from, valid_to=EXCLUDED.valid_to, approved=EXCLUDED.approved, "
                "embedding=EXCLUDED.embedding",
                (k.id, _s(k.type), k.title, k.body, _s(k.category), _s(k.service), k.location_norm, k.valid_from,
                 k.valid_to, k.approved, k.embedding))

    @staticmethod
    def _item(r: dict) -> KnowledgeItem:
        return KnowledgeItem(
            id=r["id"], type=KnowledgeType(r["type"]), title=r["title"], body=r["body"],
            category=Category(r["category"]) if r["category"] else None,
            service=Service(r["service"]) if r["service"] else None, location_norm=r["location_norm"],
            valid_from=r["valid_from"], valid_to=r["valid_to"], approved=r["approved"],
            embedding=list(r["embedding"]) if r["embedding"] is not None else None)

    def list_approved(self) -> list[KnowledgeItem]:
        return [self._item(r) for r in self.all("SELECT * FROM knowledge_items WHERE approved ORDER BY id")]

    def get(self, knowledge_id) -> KnowledgeItem | None:
        r = self.one("SELECT * FROM knowledge_items WHERE id = %s", (knowledge_id,))
        return self._item(r) if r else None


class _Evidence(_Base):
    def add_all(self, rows) -> None:
        for e in rows:
            self.conn.execute("INSERT INTO case_evidence (complaint_id, knowledge_id, rank, score) VALUES (%s,%s,%s,%s) "
                              "ON CONFLICT DO NOTHING", (e.complaint_id, e.knowledge_id, e.rank, e.score))

    def list_for(self, complaint_id) -> list[EvidenceLink]:
        rows = self.all("SELECT * FROM case_evidence WHERE complaint_id = %s ORDER BY rank", (complaint_id,))
        return [EvidenceLink(str(r["complaint_id"]), r["knowledge_id"], r["rank"], r["score"]) for r in rows]


class _Drafts(_Base):
    def add(self, d: DraftRecord) -> None:
        x = d.draft
        self.conn.execute(
            "INSERT INTO drafts (id, complaint_id, provider, prompt_version, text, guardrail_passed, "
            "guardrail_violations, created_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
            (d.id, d.complaint_id, x.provider, x.prompt_version, x.text, x.guardrail_passed,
             Jsonb([{"rule": v.rule, "match": v.match} for v in x.violations]), d.created_at))

    def list_for(self, complaint_id) -> list[DraftRecord]:
        rows = self.all("SELECT * FROM drafts WHERE complaint_id = %s ORDER BY created_at, id", (complaint_id,))
        return [DraftRecord(id=str(r["id"]), complaint_id=str(r["complaint_id"]), created_at=r["created_at"],
                            draft=Draft(text=r["text"], provider=r["provider"], prompt_version=r["prompt_version"],
                                        guardrail_passed=r["guardrail_passed"],
                                        violations=[Violation(**v) for v in r["guardrail_violations"]]))
                for r in rows]


class _Decisions(_Base):
    @staticmethod
    def _rec(r: dict) -> DecisionRecord:
        return DecisionRecord(id=str(r["id"]), complaint_id=str(r["complaint_id"]), agent_id=str(r["agent_id"]),
                              action=DecisionAction(r["action"]), final_text=r["final_text"], edited=r["edited"],
                              edit_distance=r["edit_distance"], triage_seconds=r["triage_seconds"],
                              decided_at=r["decided_at"], note=r["note"])

    def add(self, d: DecisionRecord) -> None:
        self.conn.execute(
            "INSERT INTO decisions (id, complaint_id, agent_id, action, final_text, edited, edit_distance, "
            "triage_seconds, decided_at, note) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (d.id, d.complaint_id, d.agent_id, _s(d.action), d.final_text, d.edited, d.edit_distance,
             d.triage_seconds, d.decided_at, d.note))

    def get_for(self, complaint_id) -> DecisionRecord | None:
        r = self.one("SELECT * FROM decisions WHERE complaint_id = %s", (complaint_id,))
        return self._rec(r) if r else None

    def list_between(self, start, end) -> list[DecisionRecord]:
        rows = self.all("SELECT * FROM decisions WHERE decided_at BETWEEN %s AND %s ORDER BY decided_at", (start, end))
        return [self._rec(r) for r in rows]


class _Audit(_Base):
    """INSERT and SELECT only: there is deliberately no update or delete method."""

    def append(self, e: AuditEvent) -> None:
        self.conn.execute(
            "INSERT INTO audit_events (complaint_id, actor, event_type, payload, created_at) VALUES (%s,%s,%s,%s,%s)",
            (e.complaint_id, e.actor, e.event_type, Jsonb(e.payload), e.created_at))

    def list_for(self, complaint_id) -> list[AuditEvent]:
        rows = self.all("SELECT * FROM audit_events WHERE complaint_id = %s ORDER BY created_at, id", (complaint_id,))
        return [AuditEvent(complaint_id=str(r["complaint_id"]), actor=r["actor"], event_type=r["event_type"],
                           payload=r["payload"], created_at=r["created_at"], id=r["id"]) for r in rows]


class _Agents(_Base):
    @staticmethod
    def _rec(r: dict) -> Agent:
        return Agent(id=str(r["id"]), email=r["email"], password_hash=r["password_hash"], role=Role(r["role"]),
                     created_at=r["created_at"])

    def add(self, a: Agent) -> None:
        self.conn.execute("INSERT INTO agents (id, email, password_hash, role) VALUES (%s,%s,%s,%s)",
                          (a.id, a.email.lower(), a.password_hash, _s(a.role)))

    def get_by_email(self, email) -> Agent | None:
        r = self.one("SELECT * FROM agents WHERE email = %s", (email.lower(),))
        return self._rec(r) if r else None

    def get(self, agent_id) -> Agent | None:
        r = self.one("SELECT * FROM agents WHERE id = %s", (agent_id,))
        return self._rec(r) if r else None


class PostgresUnitOfWork:
    """One pooled connection = one transaction. Nothing is saved unless commit() is called."""

    def __init__(self, pool: ConnectionPool):
        self._pool, self._cm, self.conn = pool, None, None

    def __enter__(self) -> "PostgresUnitOfWork":
        self._cm = self._pool.connection()
        self.conn = self._cm.__enter__()
        self.conn.row_factory = dict_row
        c = self.conn
        self.complaints, self.triage, self.links = _Complaints(c), _Triage(c), _Links(c)
        self.incidents, self.knowledge, self.evidence = _Incidents(c), _Knowledge(c), _Evidence(c)
        self.drafts, self.decisions, self.audit, self.agents = _Drafts(c), _Decisions(c), _Audit(c), _Agents(c)
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        try:
            self.conn.rollback()  # no-op after commit(); undoes everything when commit() was never called
        finally:
            self._cm.__exit__(None, None, None)

    def commit(self) -> None:
        self.conn.commit()

    def rollback(self) -> None:
        self.conn.rollback()


def make_postgres_uow_factory(database_url: str, pool_size: int = 5) -> UnitOfWorkFactory:
    """Return a factory backed by a psycopg_pool.ConnectionPool (connections are reused, not opened per request)."""
    pool = ConnectionPool(database_url, min_size=1, max_size=pool_size, open=True, kwargs={"autocommit": False})
    return lambda: PostgresUnitOfWork(pool)
