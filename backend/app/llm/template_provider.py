# Owner: M4 (Safety)
"""Offline, deterministic reply writer. The demo default: it can never hallucinate."""
from __future__ import annotations

from app.domain.models import DraftRequest


class TemplateProvider:
    """generate(request, timeout) -> str. Picks the template for request.action.code from prompts/templates.yaml
    (one safe, empathetic paragraph per ActionCode) and fills placeholders from request.context: the evidence title, the
    bulletin title, the category in plain words. Templates NEVER promise refunds, deadlines or fixes and contain no digits
    except ones copied from the evidence. Unknown action code -> the ROUTE_TO_AGENT template.
    Contract: tests/m4_safety/test_llm_providers.py"""
    name = "template"

    def __init__(self, templates_path: str = "app/prompts/templates.yaml"):
        self.templates_path = templates_path

    def generate(self, request: DraftRequest, timeout: float) -> str:
        raise NotImplementedError("M4: implement TemplateProvider.generate (and write prompts/templates.yaml)")
