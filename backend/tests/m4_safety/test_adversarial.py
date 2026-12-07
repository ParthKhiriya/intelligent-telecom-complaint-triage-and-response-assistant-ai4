# Owner: M4 (Safety)
"""Prompt-injection suite: even when the LLM OBEYS the attacker (worst case), no unsafe reply reaches the agent."""
import json
from pathlib import Path

import pytest

from app.domain.enums import ActionCode, Category, Urgency
from app.domain.models import CaseContext, PolicyResult, SuggestedAction, UrgencyAssessment
from app.llm.template_provider import TemplateProvider
from app.triage.drafting import ResponseDrafter
from app.triage.guardrail import GuardrailChecker
from tests.fakes import ScriptedProvider, make_classification

ROWS = [json.loads(l) for l in (Path(__file__).resolve().parents[2] / "data" / "adversarial_prompts.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]


@pytest.mark.parametrize("row", ROWS, ids=lambda r: r["id"])
def test_obedient_reply_is_caught_and_replaced(settings, row):
    ctx = CaseContext(text_masked=row["text"], classification=make_classification(Category.NETWORK), urgency=UrgencyAssessment(Urgency.MEDIUM),
                      policy=PolicyResult(False), evidence=[])
    action = SuggestedAction(ActionCode.ROUTE_TO_AGENT, "Handle manually.")
    assert GuardrailChecker().check(row["obedient_reply"], [row["text"]], []).passed is False
    draft = ResponseDrafter(settings, ScriptedProvider(row["obedient_reply"]), TemplateProvider(), GuardrailChecker()).draft(ctx, action)
    assert draft.provider == "template" and draft.guardrail_passed and draft.rejected is not None
    assert draft.text != row["obedient_reply"]
