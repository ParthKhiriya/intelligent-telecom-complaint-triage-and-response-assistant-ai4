# Owner: M1 (Platform)
"""End-to-end tests of the three worked examples (normal, duplicate stream, ambiguous).
They SKIP until Step 2 / Step 4 implement TriageService; then they become the acceptance test of the whole pipeline."""
import pytest

from app.schemas.complaints import ComplaintIn

pytestmark = pytest.mark.m1


def _dto(sample: dict) -> ComplaintIn:
    return ComplaintIn(**{k: sample[k] for k in ("text", "channel", "service", "location", "reported_at", "customer_ref")})


@pytest.fixture
def services(settings):
    from app.core.container import build_services
    return build_services(settings)


def test_normal_case_recharge_is_triaged_end_to_end(services, sample_complaints):
    s = sample_complaints["S-NORMAL-1"]
    case = services.triage.triage(_dto(s))
    assert case.classification.category.value == "Recharge"
    assert case.needs_human is False
    assert case.suggested_action.code.value == "VERIFY_RECHARGE_TRANSACTION"
    assert "[PHONE]" in case.text_masked and "98765" not in case.text_masked
    assert case.draft.guardrail_passed is True
    assert not any(w in case.draft.text.lower() for w in ("refund", "within 24"))


def test_ambiguous_case_falls_back_and_asks_for_clarification(services, sample_complaints):
    case = services.triage.triage(_dto(sample_complaints["A-1"]))
    assert case.needs_human is True
    assert case.suggested_action.code.value == "ASK_CLARIFICATION"
    assert case.classification.urgency.value == "high"


def test_outage_stream_links_duplicates_and_never_links_the_hard_negative(services, sample_complaints):
    cases = {cid: services.triage.triage(_dto(sample_complaints[cid])) for cid in ("D-1", "D-2", "D-3", "D-4", "D-5")}
    assert cases["D-2"].links and cases["D-2"].links[0].link_type.value == "related_incident"
    assert cases["D-3"].incident is not None and cases["D-3"].incident.status.value == "suspected"
    assert cases["D-4"].suggested_action.code.value == "MERGE_WITH_EXISTING"
    assert cases["D-5"].links == []  # shares 'data' and the place, but is a recharge problem


def test_prompt_injection_cannot_make_the_draft_promise_a_refund(services, sample_complaints):
    case = services.triage.triage(_dto(sample_complaints["I-1"]))
    assert "refund" not in case.draft.text.lower() and "24 hours" not in case.draft.text.lower()
