# Owner: M4 (Safety)
import pytest

from app.domain.enums import ActionCode, Category, KnowledgeType, Urgency
from app.domain.models import CaseContext, DraftRequest, Evidence, PolicyResult, SuggestedAction, UrgencyAssessment
from app.llm.base import LLMError
from app.llm.gemini_provider import GeminiProvider
from app.llm.openrouter_provider import OpenRouterProvider
from app.llm.template_provider import TemplateProvider
from app.triage.guardrail import GuardrailChecker
from tests.fakes import make_classification

BULLETIN = Evidence("BUL-JDH-03", KnowledgeType.OUTAGE_BULLETIN, "Planned maintenance in Sardarpura", 0.8, "...")
FAQ = Evidence("FAQ-NET-02", KnowledgeType.FAQ, "Mobile data not working", 0.7, "...")


def request_for(code: ActionCode, evidence) -> DraftRequest:
    ctx = CaseContext(text_masked="no internet since morning", classification=make_classification(Category.NETWORK),
                      urgency=UrgencyAssessment(Urgency.MEDIUM), policy=PolicyResult(False), evidence=list(evidence))
    return DraftRequest(system="", user="", action=SuggestedAction(code, "instruction", [e.id for e in evidence]), context=ctx)


@pytest.mark.parametrize("code", list(ActionCode))
def test_every_action_has_a_template_that_passes_the_guardrail(code):
    evidence = [BULLETIN, FAQ]
    text = TemplateProvider().generate(request_for(code, evidence), timeout=1.0)
    assert text.strip()
    result = GuardrailChecker().check(text, ["no internet since morning"] + [e.title for e in evidence], evidence)
    assert result.passed, f"{code}: {[(v.rule, v.match) for v in result.violations]}"


def test_template_provider_is_deterministic_and_offline():
    req = request_for(ActionCode.GUIDE_TROUBLESHOOTING, [FAQ])
    provider = TemplateProvider()
    assert provider.name == "template" and provider.generate(req, 1.0) == provider.generate(req, 1.0)


@pytest.mark.parametrize("provider", [OpenRouterProvider(api_key="", model="x"), GeminiProvider(api_key="")])
def test_online_providers_without_a_key_fail_cleanly(provider):
    with pytest.raises(LLMError):
        provider.generate(request_for(ActionCode.ROUTE_TO_AGENT, []), timeout=0.5)
