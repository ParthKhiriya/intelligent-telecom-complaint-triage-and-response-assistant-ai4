# Owner: M1 (Platform)  [shared API contract; M2 implements the endpoint behind it]
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.domain.enums import DecisionAction

_NEEDS_TEXT = {DecisionAction.APPROVE, DecisionAction.EDIT_APPROVE}


class DecisionIn(BaseModel):
    """POST /api/v1/complaints/{id}/decision body (FR-08)."""
    model_config = ConfigDict(extra="forbid")

    action: DecisionAction
    final_text: str | None = Field(default=None, max_length=2000)
    note: str | None = Field(default=None, max_length=500)
    expected_version: int = Field(ge=1)  # optimistic lock: must equal the case's current version

    @model_validator(mode="after")
    def _text_required_for_approvals(self) -> "DecisionIn":
        if self.action in _NEEDS_TEXT and not (self.final_text and self.final_text.strip()):
            raise ValueError("final_text is required when action is approve or edit_approve")
        return self


class DecisionOut(BaseModel):
    decision_id: str
    action: DecisionAction
    edited: bool
    edit_distance: int
    triage_seconds: int
    guardrail_warnings: list[str] = []
