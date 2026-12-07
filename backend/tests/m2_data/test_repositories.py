# Owner: M2 (Data)
"""One contract, two implementations. `uow_factory` runs these against memory always, and against PostgreSQL when
TEST_DATABASE_URL is set (PowerShell:  $env:TEST_DATABASE_URL="postgresql://postgres:postgres@localhost:5432/triage_test")."""
from datetime import timedelta

import pytest

from app.domain.enums import CaseStatus, Category, IncidentStatus, Service, Urgency
from app.domain.models import AuditEvent, DecisionRecord, EvidenceLink, Incident, Link
from app.domain.enums import DecisionAction, LinkType
from tests.conftest import FROZEN_NOW
from tests.fakes import make_complaint, make_triage, new_id, seed_case


def test_added_complaint_can_be_read_back_after_commit(uow_factory):
    with uow_factory() as uow:
        c, _ = seed_case(uow, embedding=[0.6, 0.8, 0.0])
        uow.commit()
    with uow_factory() as uow:
        got = uow.complaints.get(c.id)
    assert got is not None
    assert (got.text_masked, got.service, got.customer_ref, got.location_norm) == (c.text_masked, c.service, c.customer_ref, c.location_norm)
    assert got.reported_at == c.reported_at and got.version == 1
    assert got.embedding == pytest.approx([0.6, 0.8, 0.0])


def test_leaving_without_commit_rolls_back(uow_factory):
    with uow_factory() as uow:
        c, _ = seed_case(uow)  # no commit
    with uow_factory() as uow:
        assert uow.complaints.get(c.id) is None


def test_exception_inside_the_block_rolls_back(uow_factory):
    cid = new_id()
    with pytest.raises(RuntimeError):
        with uow_factory() as uow:
            uow.complaints.add(make_complaint(id=cid))
            raise RuntimeError("boom")
    with uow_factory() as uow:
        assert uow.complaints.get(cid) is None


def test_unknown_id_returns_none(uow_factory):
    with uow_factory() as uow:
        assert uow.complaints.get(new_id()) is None


def test_recent_candidates_filters_by_service_time_and_excludes_self(uow_factory):
    old, new = FROZEN_NOW - timedelta(days=5), FROZEN_NOW - timedelta(hours=1)
    with uow_factory() as uow:
        c_old, agent = seed_case(uow, received_at=old, reported_at=old)
        c_new, _ = seed_case(uow, agent_id=agent, received_at=new, reported_at=new)
        c_other, _ = seed_case(uow, agent_id=agent, received_at=new, reported_at=new, service=Service.BROADBAND)
        uow.commit()
    with uow_factory() as uow:
        found = uow.complaints.recent_candidates(Service.MOBILE_DATA, FROZEN_NOW - timedelta(hours=72))
        ids = {cand.complaint.id for cand in found}
        assert c_new.id in ids and c_old.id not in ids and c_other.id not in ids
        assert all(cand.category == Category.NETWORK for cand in found if cand.complaint.id == c_new.id)
        assert c_new.id not in {x.complaint.id for x in uow.complaints.recent_candidates(
            Service.MOBILE_DATA, FROZEN_NOW - timedelta(hours=72), exclude_id=c_new.id)}


def test_optimistic_lock_allows_exactly_one_decision(uow_factory):
    with uow_factory() as uow:
        c, _ = seed_case(uow)
        uow.commit()
    with uow_factory() as uow:
        assert uow.complaints.mark_decided_if_version(c.id, expected_version=7) is False  # stale version
        assert uow.complaints.mark_decided_if_version(c.id, expected_version=1) is True
        assert uow.complaints.mark_decided_if_version(c.id, expected_version=2) is False  # already decided
        uow.commit()
    with uow_factory() as uow:
        got = uow.complaints.get(c.id)
        assert got.status == CaseStatus.DECIDED and got.version == 2


def test_triage_save_is_an_upsert_and_inbox_sorts_high_urgency_first(uow_factory):
    with uow_factory() as uow:
        low, agent = seed_case(uow, received_at=FROZEN_NOW - timedelta(minutes=5))
        high, _ = seed_case(uow, agent_id=agent, received_at=FROZEN_NOW - timedelta(minutes=30))
        uow.triage.save(make_triage(low.id, urgency=Urgency.LOW))
        uow.triage.save(make_triage(high.id, urgency=Urgency.HIGH))  # replaces the earlier row for `high`
        uow.commit()
    with uow_factory() as uow:
        rows, total = uow.complaints.list_page(status=None, category=None, urgency=None, needs_human=None,
                                               incident_id=None, page=1, page_size=100000)
        ids = [r[0].id for r in rows]
        assert total >= 2 and ids.index(high.id) < ids.index(low.id)
        only_high, _ = uow.complaints.list_page(status=None, category=None, urgency="high", needs_human=None,
                                                incident_id=None, page=1, page_size=100)
        assert high.id in [r[0].id for r in only_high] and low.id not in [r[0].id for r in only_high]


def test_links_and_evidence_round_trip(uow_factory):
    with uow_factory() as uow:
        a, agent = seed_case(uow)
        b, _ = seed_case(uow, agent_id=agent)
        uow.knowledge.upsert_many([])  # empty list must not crash
        uow.links.add_all(b.id, [Link(a.id, LinkType.RELATED_INCIDENT, 0.82, "same area")])
        uow.commit()
    with uow_factory() as uow:
        links = uow.links.list_for(b.id)
        assert len(links) == 1 and links[0].related_complaint_id == a.id and links[0].similarity == pytest.approx(0.82)


def test_incident_create_find_and_increment(uow_factory):
    place = f"jodhpur/{new_id()[:8]}"  # unique per run: the Postgres test database keeps rows between runs
    inc = Incident(id=new_id(), category=Category.NETWORK, service=Service.MOBILE_DATA, location_norm=place,
                   status=IncidentStatus.SUSPECTED, complaint_count=3, first_seen_at=FROZEN_NOW, last_seen_at=FROZEN_NOW)
    with uow_factory() as uow:
        uow.incidents.create(inc)
        uow.commit()
    with uow_factory() as uow:
        found = uow.incidents.find_open(Service.MOBILE_DATA, place, Category.NETWORK, FROZEN_NOW - timedelta(hours=6))
        assert found is not None and found.id == inc.id
        assert uow.incidents.find_open(Service.MOBILE_DATA, "delhi", Category.NETWORK, FROZEN_NOW - timedelta(hours=6)) is None
        uow.incidents.increment(inc.id, FROZEN_NOW + timedelta(minutes=10))
        uow.commit()
    with uow_factory() as uow:
        assert uow.incidents.get(inc.id).complaint_count == 4


def test_knowledge_upsert_is_idempotent_and_hides_unapproved(uow_factory, knowledge_items):
    with uow_factory() as uow:
        uow.knowledge.upsert_many(knowledge_items)
        uow.knowledge.upsert_many(knowledge_items)  # twice: no duplicate-key error
        uow.commit()
    with uow_factory() as uow:
        ids = {k.id for k in uow.knowledge.list_approved()}
        assert "FAQ-NET-02" in ids and "BUL-JDH-03" in ids and "FAQ-NET-99" not in ids
        item = uow.knowledge.get("BUL-JDH-03")
        assert item.valid_from is not None and item.embedding is not None and len(item.embedding) == 5


def test_audit_is_chronological_and_append_only(uow_factory):
    with uow_factory() as uow:
        c, _ = seed_case(uow)
        for i, kind in enumerate(["complaint_received", "classified", "draft_generated"]):
            uow.audit.append(AuditEvent(complaint_id=c.id, actor="system", event_type=kind, payload={"i": i},
                                        created_at=FROZEN_NOW + timedelta(seconds=i)))
        uow.commit()
    with uow_factory() as uow:
        events = uow.audit.list_for(c.id)
        assert [e.event_type for e in events] == ["complaint_received", "classified", "draft_generated"]
        assert events[0].payload == {"i": 0} and events[0].id is not None
        assert not hasattr(uow.audit, "update") and not hasattr(uow.audit, "delete")


def test_decisions_and_drafts_round_trip(uow_factory):
    with uow_factory() as uow:
        c, agent = seed_case(uow, draft_text="first draft")
        uow.decisions.add(DecisionRecord(id=new_id(), complaint_id=c.id, agent_id=agent, action=DecisionAction.APPROVE,
                                         final_text="final", edited=True, edit_distance=5, triage_seconds=30, decided_at=FROZEN_NOW))
        uow.commit()
    with uow_factory() as uow:
        assert uow.decisions.get_for(c.id).edit_distance == 5
        assert [d.draft.text for d in uow.drafts.list_for(c.id)] == ["first draft"]
        in_range = uow.decisions.list_between(FROZEN_NOW - timedelta(hours=1), FROZEN_NOW + timedelta(hours=1))
        assert c.id in [d.complaint_id for d in in_range]


def test_agent_lookup_by_email(uow_factory):
    from app.domain.enums import Role
    from app.domain.models import Agent
    email = f"{new_id()[:8]}@demo.local"
    with uow_factory() as uow:
        uow.agents.add(Agent(id=new_id(), email=email, password_hash="hash", role=Role.SUPERVISOR))
        uow.commit()
    with uow_factory() as uow:
        assert uow.agents.get_by_email(email).role == Role.SUPERVISOR
        assert uow.agents.get_by_email("nobody@demo.local") is None
