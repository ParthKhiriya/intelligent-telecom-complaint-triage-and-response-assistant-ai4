# Owner: M4 (Safety)
import pytest

from app.domain.enums import ActionCode, Category, FallbackKind, IncidentStatus, KnowledgeType, LinkType, Service, Urgency
from app.domain.models import CaseContext, Evidence, Incident, Link, PolicyResult, UrgencyAssessment
from app.triage.actions import ActionRecommender
from tests.conftest import FROZEN_NOW
from tests.fakes import make_classification, new_id

FAQ = Evidence("FAQ-X-01", KnowledgeType.FAQ, "A faq", 0.7, "...")
BULLETIN = Evidence("BUL-JDH-03", KnowledgeType.OUTAGE_BULLETIN, "Planned maintenance", 0.8, "...")
INCIDENT = Incident(id="INC-1", category=Category.NETWORK, service=Service.MOBILE_DATA, location_norm="jodhpur/sardarpura",
                    status=IncidentStatus.SUSPECTED, complaint_count=3, first_seen_at=FROZEN_NOW, last_seen_at=FROZEN_NOW)


def ctx(category=Category.NETWORK, policy=None, links=(), incident=None, evidence=()):
    return CaseContext(text_masked="no internet since morning", classification=make_classification(category),
                       urgency=UrgencyAssessment(Urgency.MEDIUM), policy=policy or PolicyResult(False),
                       links=list(links), incident=incident, evidence=list(evidence))


@pytest.fixture
def recommend():
    return ActionRecommender().recommend


def test_clarify_fallback_wins_over_everything(recommend):
    action = recommend(ctx(policy=PolicyResult(True, FallbackKind.CLARIFY, ["low_confidence"]), evidence=[BULLETIN]))
    assert action.code == ActionCode.ASK_CLARIFICATION and action.evidence_ids == []


def test_route_to_human_fallback(recommend):
    assert recommend(ctx(policy=PolicyResult(True, FallbackKind.ROUTE_TO_HUMAN, ["no_evidence"]))).code == ActionCode.ROUTE_TO_AGENT


@pytest.mark.parametrize("link_type", [LinkType.EXACT_DUPLICATE, LinkType.SEMANTIC_DUPLICATE])
def test_duplicates_are_merged_and_cite_the_original(recommend, link_type):
    original = new_id()
    action = recommend(ctx(links=[Link(original, link_type, 0.95, "same customer")], evidence=[BULLETIN]))
    assert action.code == ActionCode.MERGE_WITH_EXISTING and action.evidence_ids == [original]


def test_known_outage_cites_the_bulletin(recommend):
    action = recommend(ctx(evidence=[FAQ, BULLETIN], incident=INCIDENT))
    assert action.code == ActionCode.INFORM_KNOWN_OUTAGE and action.evidence_ids == ["BUL-JDH-03"]
    assert "BUL-JDH-03" in action.text


def test_suspected_incident_without_a_bulletin_is_escalated(recommend):
    action = recommend(ctx(evidence=[FAQ], incident=INCIDENT))
    assert action.code == ActionCode.ESCALATE_SUSPECTED_OUTAGE and action.evidence_ids == ["INC-1"]


def test_network_with_only_a_faq_gets_troubleshooting(recommend):
    action = recommend(ctx(evidence=[FAQ]))
    assert action.code == ActionCode.GUIDE_TROUBLESHOOTING and action.evidence_ids == ["FAQ-X-01"]


@pytest.mark.parametrize("category,code", [
    (Category.RECHARGE, ActionCode.VERIFY_RECHARGE_TRANSACTION),
    (Category.BILLING, ActionCode.EXPLAIN_OR_ESCALATE_BILLING),
    (Category.ACTIVATION, ActionCode.GUIDE_ACTIVATION_STEPS),
])
def test_other_categories_use_their_faq(recommend, category, code):
    action = recommend(ctx(category=category, evidence=[FAQ]))
    assert action.code == code and action.evidence_ids == ["FAQ-X-01"]


def test_no_matching_rule_falls_through_to_a_human(recommend):
    assert recommend(ctx(category=Category.RECHARGE, evidence=[])).code == ActionCode.ROUTE_TO_AGENT
    assert recommend(ctx(category=Category.OTHER, evidence=[FAQ])).code == ActionCode.ROUTE_TO_AGENT


def test_every_action_has_instruction_text_for_the_agent(recommend):
    for c in (ctx(evidence=[BULLETIN]), ctx(evidence=[FAQ]), ctx(category=Category.OTHER)):
        assert recommend(c).text.strip()


def test_no_action_exists_that_could_promise_money():
    assert not any("REFUND" in a.value or "CREDIT" in a.value for a in ActionCode)
