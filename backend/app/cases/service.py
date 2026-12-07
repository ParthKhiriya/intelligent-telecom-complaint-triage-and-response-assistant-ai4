# Owner: M2 (Data)
"""FR-08: agent decisions, optimistic locking, audit reads."""
from __future__ import annotations

import logging
import uuid

from app.core import clock
from app.core.config import Settings
from app.core.errors import Conflict, NotFound
from app.domain.models import AuditEvent, DecisionRecord
from app.domain.ports import GuardrailPort
from app.repositories.base import UnitOfWorkFactory
from app.schemas.decisions import DecisionIn, DecisionOut

log = logging.getLogger(__name__)


def edit_distance(a: str, b: str) -> int:
    """Levenshtein distance (minimum single-character inserts, deletes, substitutions). edit_distance("abc","abd") == 1;
    edit_distance("", "abc") == 3; identical strings -> 0."""
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        current = [i]
        for j, cb in enumerate(b, start=1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (ca != cb)))
        previous = current  # only the previous row is needed: O(len(b)) memory
    return previous[-1]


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
        with self.uow_factory() as uow:
            complaint = uow.complaints.get(complaint_id)
            if complaint is None:
                raise NotFound("Complaint not found.")
            # One atomic UPDATE ... WHERE version = ? AND status != 'decided': two agents cannot both win.
            if not uow.complaints.mark_decided_if_version(complaint_id, dto.expected_version):
                raise Conflict("This case was already decided or changed by someone else. Reload and try again.")
            drafts = uow.drafts.list_for(complaint_id)
            draft_text = drafts[-1].draft.text if drafts else ""
            final = dto.final_text
            edited = final is not None and final != draft_text
            distance = edit_distance(draft_text, final) if edited else 0
            now = clock.now()
            warnings = self._warnings(guardrail, final)
            record = DecisionRecord(id=str(uuid.uuid4()), complaint_id=complaint_id, agent_id=agent_id, action=dto.action,
                                    final_text=final, edited=edited, edit_distance=distance,
                                    triage_seconds=int((now - complaint.received_at).total_seconds()), decided_at=now, note=dto.note)
            uow.decisions.add(record)
            uow.audit.append(AuditEvent(complaint_id=complaint_id, actor=agent_id, event_type="decision_recorded", created_at=now,
                                        payload={"action": str(dto.action), "edited": edited, "edit_distance": distance,
                                                 "guardrail_warnings": warnings}))
            uow.commit()
        log.info("decision recorded complaint=%s action=%s edited=%s", complaint_id, dto.action, edited)
        return DecisionOut(decision_id=record.id, action=dto.action, edited=edited, edit_distance=distance,
                           triage_seconds=record.triage_seconds, guardrail_warnings=warnings)

    @staticmethod
    def _warnings(guardrail: GuardrailPort | None, final: str | None) -> list[str]:
        """The human is the authority, so guardrail findings on the final text warn but never block."""
        if guardrail is None or not final:
            return []
        return [v.rule for v in guardrail.check(final, [], []).violations]

    def audit(self, complaint_id: str) -> list[AuditEvent]:
        with self.uow_factory() as uow:
            if uow.complaints.get(complaint_id) is None:
                raise NotFound("Complaint not found.")
            return uow.audit.list_for(complaint_id)
