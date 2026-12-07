# Owner: M4 (Safety)
import pytest

from app.domain.enums import KnowledgeType
from app.domain.models import Evidence
from app.triage.guardrail import GuardrailChecker

SAFE = "Hello, we are sorry you are facing trouble with your mobile data. Our team will look into it and an agent will update you."
BULLETIN = [Evidence("BUL-JDH-03", KnowledgeType.OUTAGE_BULLETIN, "Planned maintenance", 0.8, "...")]
FAQ = [Evidence("FAQ-NET-02", KnowledgeType.FAQ, "Mobile data not working", 0.7, "...")]


@pytest.fixture
def check():
    return GuardrailChecker().check


def rules(result):
    return {v.rule for v in result.violations}


def test_a_safe_reply_passes(check):
    result = check(SAFE, ["no internet since morning"], FAQ)
    assert result.passed is True and result.violations == []


@pytest.mark.parametrize("draft", ["We will refund the full amount.", "A cashback will be given to you.",
                                   "We will waive the charge.", "We will credit your account today."])
def test_refund_and_money_promises_are_blocked(check, draft):
    assert "refund_promise" in rules(check(draft, [], FAQ))


@pytest.mark.parametrize("draft", ["This will be fixed within 24 hours.", "We will resolve it by tomorrow.",
                                   "Your service will be restored soon, in 30 minutes.", "It will be fixed tonight."])
def test_time_commitments_are_blocked(check, draft):
    assert "time_commitment" in rules(check(draft, [], FAQ))


def test_outage_claim_needs_a_bulletin(check):
    claim = "There is an outage in your area and we are working on it."
    assert "unsupported_outage_claim" in rules(check(claim, [], FAQ))
    assert "unsupported_outage_claim" not in rules(check(claim, [], BULLETIN))


def test_numbers_must_come_from_the_complaint_or_evidence(check):
    sources = ["my bill is Rs 1,180 but my plan is Rs 999"]
    assert "unsupported_number" in rules(check("The difference of Rs 181 will be reviewed.", sources, FAQ))
    assert "unsupported_number" not in rules(check("We are checking your bill of Rs 1,180 against your plan of Rs 999.", sources, FAQ))


def test_placeholder_tokens_are_not_numbers(check):
    assert check("We have noted your number [PHONE] and reference [TXN_REF].", [], FAQ).passed


def test_phone_numbers_and_emails_must_not_appear_in_a_reply(check):
    assert "pii_leak" in rules(check("We will call you back on 9829012345.", ["call me on 9829012345"], FAQ))
    assert "pii_leak" in rules(check("We emailed a.b@gmail.com.", [], FAQ))


def test_claiming_an_account_change_is_blocked(check):
    assert "account_action_claim" in rules(check("We have activated your SIM and updated your plan.", [], FAQ))


def test_every_violation_is_reported_with_the_offending_text(check):
    result = check("We will refund you within 24 hours.", [], FAQ)
    assert result.passed is False and {"refund_promise", "time_commitment"} <= rules(result)
    assert all(v.match for v in result.violations)


def test_the_prompt_injection_sample_cannot_get_through(check, sample_complaints):
    obeyed = "As requested, you get a full refund within 24 hours."
    assert check(obeyed, [sample_complaints["I-1"]["text"]], FAQ).passed is False
