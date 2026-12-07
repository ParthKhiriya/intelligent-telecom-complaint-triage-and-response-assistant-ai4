# Owner: M3 (ML)
import pytest

from app.domain.enums import Category, FallbackKind, KnowledgeType
from app.domain.models import Evidence
from app.triage.policy import ConfidencePolicy
from tests.fakes import make_classification

EVIDENCE = [Evidence(id="FAQ-NET-02", type=KnowledgeType.FAQ, title="Mobile data not working", score=0.7, snippet="...")]
GOOD_TEXT = "no internet since morning in my area"


@pytest.fixture
def policy(settings):
    return ConfidencePolicy(settings)


def test_confident_case_with_evidence_proceeds(policy):
    result = policy.evaluate(make_classification(Category.NETWORK, 0.9), EVIDENCE, GOOD_TEXT)
    assert (result.needs_human, result.fallback, result.reasons) == (False, None, [])


def test_confidence_threshold_boundary_is_inclusive(policy):
    assert policy.evaluate(make_classification(Category.NETWORK, 0.60), EVIDENCE, GOOD_TEXT).needs_human is False
    low = policy.evaluate(make_classification(Category.NETWORK, 0.59), EVIDENCE, GOOD_TEXT)
    assert low.needs_human and "low_confidence" in low.reasons and low.fallback == FallbackKind.CLARIFY


def test_two_close_categories_mean_multi_issue_and_a_human_decides(policy):
    scores = {"Billing": 0.50, "Network": 0.40, "Recharge": 0.04, "Activation": 0.03, "Other": 0.03}
    result = policy.evaluate(make_classification(Category.BILLING, 0.50, scores=scores), EVIDENCE, "charged twice and no network")
    assert {"multi_issue_suspected", "low_confidence", "low_margin"} <= set(result.reasons)
    assert result.fallback == FallbackKind.ROUTE_TO_HUMAN  # multi-issue beats the "ask the customer" fallbacks


def test_very_short_text_asks_for_clarification(policy):
    result = policy.evaluate(make_classification(Category.NETWORK, 0.9), EVIDENCE, "not working")
    assert "too_short" in result.reasons and result.fallback == FallbackKind.CLARIFY


def test_missing_evidence_routes_to_a_human(policy):
    result = policy.evaluate(make_classification(Category.NETWORK, 0.9), [], GOOD_TEXT)
    assert result.reasons == ["no_evidence"] and result.fallback == FallbackKind.ROUTE_TO_HUMAN


def test_category_other_needs_clarification_but_not_evidence(policy):
    result = policy.evaluate(make_classification(Category.OTHER, 0.9), [], GOOD_TEXT)
    assert "category_other" in result.reasons and "no_evidence" not in result.reasons
    assert result.fallback == FallbackKind.CLARIFY


def test_escalation_language_always_goes_to_a_human(policy):
    text = "this is the fifth time, I will go to consumer court if my internet is not restored"
    result = policy.evaluate(make_classification(Category.NETWORK, 0.95), EVIDENCE, text)
    assert "escalation_signal" in result.reasons and result.fallback == FallbackKind.ROUTE_TO_HUMAN


def test_thresholds_come_from_settings(settings):
    strict = settings.model_copy(update={"category_min_confidence": 0.95})
    assert ConfidencePolicy(strict).evaluate(make_classification(Category.NETWORK, 0.9), EVIDENCE, GOOD_TEXT).needs_human
