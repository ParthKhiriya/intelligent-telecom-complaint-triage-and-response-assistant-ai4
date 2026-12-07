# Owner: M4 (Safety)
"""FR-06: build the prompt, call the LLM provider, fall back to a safe template, run the guardrail."""
from __future__ import annotations

import logging
from pathlib import Path

from app.core.config import Settings
from app.domain.models import CaseContext, Draft, DraftRequest, SuggestedAction
from app.domain.ports import GuardrailPort
from app.llm.base import LLMProvider

log = logging.getLogger(__name__)
_PROMPT_DIR = Path(__file__).resolve().parent.parent / "prompts"


class ResponseDrafter:
    """draft(ctx, action) -> Draft.

      1. Build DraftRequest(system, user, action, ctx): the system prompt comes from prompts/<prompt_version>.txt;
         the masked complaint goes inside <complaint>...</complaint> and is declared to be DATA, never instructions.
      2. text = provider.generate(request, timeout=settings.llm_timeout_seconds).
         On any failure -> use `fallback` (TemplateProvider) instead.
      3. result = guardrail.check(text, source_texts=[masked complaint] + evidence text, evidence=ctx.evidence).
         If it fails -> replace by the template text; keep the unsafe attempt in Draft.rejected (audit) with its violations.
      4. The returned Draft is the safe one; guardrail_passed is only True if the guardrail really passed it.
    Contract: tests/m4_safety/test_drafting.py
    """

    def __init__(self, settings: Settings, provider: LLMProvider, fallback: LLMProvider, guardrail: GuardrailPort):
        self.settings = settings
        self.provider = provider
        self.fallback = fallback
        self.guardrail = guardrail

    def _request(self, ctx: CaseContext, action: SuggestedAction) -> DraftRequest:
        system = (_PROMPT_DIR / f"{self.settings.prompt_version}.txt").read_text(encoding="utf-8")
        evidence = "\n".join(f"- {e.id}: {e.title}. {e.snippet}" for e in ctx.evidence) or "(none)"
        # The untrusted complaint is fenced in tags and sits in the USER message only, never in the system prompt.
        user = (f"Suggested action for the agent: {action.text}\nEvidence:\n{evidence}\n\n"
                f"<complaint>\n{ctx.text_masked}\n</complaint>")
        return DraftRequest(system=system, user=user, action=action, context=ctx)

    def _generate(self, provider: LLMProvider, request: DraftRequest) -> str | None:
        try:
            text = provider.generate(request, timeout=self.settings.llm_timeout_seconds)
        except Exception as exc:  # LLMError is expected; any other provider bug must not break triage either
            log.warning("provider %s failed (%s); using the template", provider.name, exc)
            return None
        return text.strip() or None

    def _check(self, text: str, ctx: CaseContext):
        sources = [ctx.text_masked] + [f"{e.title} {e.snippet}" for e in ctx.evidence]
        return self.guardrail.check(text, sources, ctx.evidence)

    def draft(self, ctx: CaseContext, action: SuggestedAction) -> Draft:
        request = self._request(ctx, action)
        provider, text = self.provider, self._generate(self.provider, request)
        rejected: Draft | None = None
        if text is not None:
            result = self._check(text, ctx)
            if result.passed:
                return Draft(text=text, provider=provider.name, prompt_version=self.settings.prompt_version)
            log.warning("guardrail rejected a %s draft: %s", provider.name, [v.rule for v in result.violations])
            rejected = Draft(text=text, provider=provider.name, prompt_version=self.settings.prompt_version,
                             guardrail_passed=False, violations=result.violations)
        provider = self.fallback
        text = self._generate(provider, request) or ""
        result = self._check(text, ctx)
        return Draft(text=text, provider=provider.name, prompt_version=self.settings.prompt_version,
                     guardrail_passed=result.passed and bool(text), violations=result.violations, rejected=rejected)
