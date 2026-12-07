# Owner: M4 (Safety)
"""Offline, deterministic reply writer. The demo default: it can never hallucinate."""
from __future__ import annotations

from collections import defaultdict
from functools import lru_cache
from pathlib import Path

import yaml

from app.domain.enums import ActionCode, KnowledgeType
from app.domain.models import DraftRequest

_DEFAULT_PATH = str(Path(__file__).resolve().parent.parent / "prompts" / "templates.yaml")


@lru_cache(maxsize=4)
def _load(path: str) -> dict[str, str]:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


class TemplateProvider:
    """generate(request, timeout) -> str. Picks the template for request.action.code from prompts/templates.yaml
    and fills placeholders from request.context: the evidence title, the bulletin title, the category in plain words.
    Unknown action code -> the ROUTE_TO_AGENT template. `timeout` is accepted for interface compatibility only.
    Contract: tests/m4_safety/test_llm_providers.py"""
    name = "template"

    def __init__(self, templates_path: str = _DEFAULT_PATH):
        self.templates_path = templates_path

    def generate(self, request: DraftRequest, timeout: float) -> str:
        templates = _load(self.templates_path)
        template = templates.get(str(request.action.code), templates[str(ActionCode.ROUTE_TO_AGENT)])
        evidence = request.context.evidence
        faq = next((e for e in evidence if e.type != KnowledgeType.OUTAGE_BULLETIN), None)
        bulletin = next((e for e in evidence if e.type == KnowledgeType.OUTAGE_BULLETIN), None)
        values = defaultdict(str, category=str(request.context.classification.category).lower(),
                             evidence_title=faq.title if faq else "our support guide",
                             bulletin_title=bulletin.title if bulletin else "a service notice")
        return template.format_map(values).strip()
