# Owner: M2 (Data)
"""FR-08: agent decisions, optimistic locking, audit reads."""
from __future__ import annotations

from app.core.config import Settings
from app.domain.models import AuditEvent
from app.domain.ports import GuardrailPort
from app.repositories.base import UnitOfWorkFactory
from app.schemas.decisions import DecisionIn, DecisionOut


def edit_distance(a: str, b: str) -> int:
    """Levenshtein distance (minimum single-character inserts, deletes, substitutions). edit_distance("abc","abd") == 1;
    edit_distance("", "abc") == 3; identical strings -> 0."""
    raise NotImplementedError("M2: implement edit_distance (dynamic programming, O(len(a)*len(b)))")


class CaseService:
    """decide(complaint_id, agent_id, dto, guardrail=None) -> DecisionOut. Inside ONE unit of work:
      - complaint missing -> core.errors.NotFound
      - uow.complaints.mark_decided_if_version(id, dto.expected_version) False -> core.errors.Conflict (stale version OR already decided)
      - last draft text = uow.drafts.list_for(id)[-1].draft.text; edited = final_text differs from it (approve/escalate/etc. with no
        final_text -> edited False, edit_distance 0); edit_distance via edit_distance()
      - triage_seconds = int((clock.now() - complaint.received_at).total_seconds())  (use app.core.clock, not datetime.now)
      - if a guardrail is given and final_text is present: run it; violations become guardrail_warnings (saved, NOT blocking)
      - insert DecisionRecord and an AuditEvent(event_type="decision_recorded"), then commit
    audit(complaint_id) -> list[AuditEvent] chronological; NotFound if the complaint does not exist.
    Contract: tests/m2_data/test_case_service.py
    """

    def __init__(self, uow_factory: UnitOfWorkFactory, settings: Settings):
        self.uow_factory, self.settings = uow_factory, settings

    def decide(self, complaint_id: str, agent_id: str, dto: DecisionIn, guardrail: GuardrailPort | None = None) -> DecisionOut:
        raise NotImplementedError("M2: implement CaseService.decide")

    def audit(self, complaint_id: str) -> list[AuditEvent]:
        raise NotImplementedError("M2: implement CaseService.audit")
