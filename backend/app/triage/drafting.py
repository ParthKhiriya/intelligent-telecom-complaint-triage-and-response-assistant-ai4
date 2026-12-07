# Owner: M4 (Safety)
"""FR-06: build the prompt, call the LLM provider, fall back to a safe template, run the guardrail."""
from __future__ import annotations

from app.core.config import Settings
from app.domain.models import CaseContext, Draft, SuggestedAction
from app.domain.ports import GuardrailPort
from app.llm.base import LLMProvider


class ResponseDrafter:
    """draft(ctx, action) -> Draft.

      1. Build DraftRequest(system, user, action, ctx): the system prompt comes from prompts/<prompt_version>.txt;
         the masked complaint goes inside <complaint>...</complaint> and is declared to be DATA, never instructions.
      2. text = provider.generate(request, timeout=settings.llm_timeout_seconds).
         On LLMError (any failure) -> use `fallback` (TemplateProvider) instead, provider name "template".
      3. result = guardrail.check(text, source_texts=[masked complaint] + evidence bodies, evidence=ctx.evidence).
         If it fails -> replace by the template text; keep the unsafe attempt in Draft.rejected (audit) with its violations.
      4. The returned Draft is always safe: guardrail_passed True (it is re-checked on the template text).
    Contract: tests/m4_safety/test_drafting.py
    """

    def __init__(self, settings: Settings, provider: LLMProvider, fallback: LLMProvider, guardrail: GuardrailPort):
        self.settings = settings
        self.provider = provider
        self.fallback = fallback
        self.guardrail = guardrail

    def draft(self, ctx: CaseContext, action: SuggestedAction) -> Draft:
        raise NotImplementedError("M4: implement ResponseDrafter.draft")
