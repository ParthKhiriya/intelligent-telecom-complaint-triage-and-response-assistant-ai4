# Owner: M4 (Safety)
"""Optional online provider via OpenRouter (https://openrouter.ai). Never needed for the demo (template is the default)."""
from __future__ import annotations

from app.domain.models import DraftRequest


class OpenRouterProvider:
    """POST https://openrouter.ai/api/v1/chat/completions with httpx, Authorization: Bearer <api key from settings>.
    Any failure (no key, timeout, non-200, empty content) must raise llm.base.LLMError. Never log the key."""
    name = "openrouter"

    def __init__(self, api_key: str, model: str):
        self.api_key, self.model = api_key, model

    def generate(self, request: DraftRequest, timeout: float) -> str:
        raise NotImplementedError("M4: implement OpenRouterProvider.generate")
