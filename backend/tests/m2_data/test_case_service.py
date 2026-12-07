# Owner: M2 (Data)
from datetime import timedelta

import pytest

from app.cases.service import CaseService, edit_distance
from app.core.errors import Conflict, NotFound
from app.domain.enums import CaseStatus, DecisionAction
from app.domain.models import GuardrailResult, Violation
from app.repositories.memory.store import make_memory_uow_factory
from app.schemas.decisions import DecisionIn
from tests.conftest import FROZEN_NOW
from tests.fakes import new_id, seed_case

DRAFT = "Hello, we are sorry for the trouble."


@pytest.fixture
def factory():
    return make_memory_uow_factory()


@pytest.fixture
def service(factory, settings):
    return CaseService(factory, settings)


@pytest.fixture
def open_case(factory):
    """One triaged case, received 38 seconds before the (frozen) current time. Returns (complaint_id, agent_id)."""
    with factory() as uow:
        c, agent = seed_case(uow, received_at=FROZEN_NOW - timedelta(seconds=38), draft_text=DRAFT)
        uow.commit()
    return c.id, agent


@pytest.mark.parametrize("a,b,expected", [("abc", "abc", 0), ("abc", "abd", 1), ("", "abc", 3), ("kitten", "sitting", 3), ("abc", "", 3)])
def test_edit_distance(a, b, expected):
    assert edit_distance(a, b) == expected


def test_approving_the_draft_unchanged(service, open_case, factory):
    cid, agent = open_case
    out = service.decide(cid, agent, DecisionIn(action=DecisionAction.APPROVE, final_text=DRAFT, expected_version=1))
    assert (out.edited, out.edit_distance, out.triage_seconds) == (False, 0, 38)
    with factory() as uow:
        got = uow.complaints.get(cid)
        assert got.status == CaseStatus.DECIDED and got.version == 2
        assert uow.decisions.get_for(cid).action == DecisionAction.APPROVE


def test_editing_the_draft_records_the_edit_distance(service, open_case):
    cid, agent = open_case
    final = DRAFT.replace("sorry", "really sorry")
    out = service.decide(cid, agent, DecisionIn(action=DecisionAction.EDIT_APPROVE, final_text=final, expected_version=1))
    assert out.edited is True and out.edit_distance == edit_distance(DRAFT, final) == 7


def test_escalation_needs_no_text(service, open_case):
    cid, agent = open_case
    out = service.decide(cid, agent, DecisionIn(action=DecisionAction.ESCALATE, expected_version=1))
    assert out.edited is False and out.edit_distance == 0


def test_second_decision_is_a_conflict(service, open_case):
    cid, agent = open_case
    dto = DecisionIn(action=DecisionAction.APPROVE, final_text=DRAFT, expected_version=1)
    service.decide(cid, agent, dto)
    with pytest.raises(Conflict):
        service.decide(cid, agent, dto)


def test_stale_version_is_a_conflict(service, open_case):
    cid, agent = open_case
    with pytest.raises(Conflict):
        service.decide(cid, agent, DecisionIn(action=DecisionAction.APPROVE, final_text=DRAFT, expected_version=5))


def test_unknown_case_is_not_found(service):
    with pytest.raises(NotFound):
        service.decide(new_id(), new_id(), DecisionIn(action=DecisionAction.ESCALATE, expected_version=1))
    with pytest.raises(NotFound):
        service.audit(new_id())


def test_decision_is_written_to_the_audit_log(service, open_case):
    cid, agent = open_case
    service.decide(cid, agent, DecisionIn(action=DecisionAction.APPROVE, final_text=DRAFT, expected_version=1))
    events = service.audit(cid)
    assert "decision_recorded" in [e.event_type for e in events]
    assert events[-1].actor == agent


def test_guardrail_warnings_are_reported_but_do_not_block(service, open_case, factory):
    class StrictGuardrail:
        def check(self, draft_text, source_texts, evidence):
            return GuardrailResult(passed=False, violations=[Violation("refund_promise", "refund")])

    cid, agent = open_case
    out = service.decide(cid, agent, DecisionIn(action=DecisionAction.EDIT_APPROVE, final_text="We will refund you",
                                                expected_version=1), guardrail=StrictGuardrail())
    assert out.guardrail_warnings == ["refund_promise"]
    with factory() as uow:
        assert uow.decisions.get_for(cid) is not None  # the human is the authority: the decision is still saved
