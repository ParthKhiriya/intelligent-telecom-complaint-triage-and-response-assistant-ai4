# Owner: M4 (Safety)
"""Optional online provider via OpenRouter (https://openrouter.ai). Never needed for the demo (template is the default)."""
from __future__ import annotations

import logging

import httpx

from app.domain.models import DraftRequest
from app.llm.base import LLMError

log = logging.getLogger(__name__)
URL = "https://openrouter.ai/api/v1/chat/completions"


class OpenRouterProvider:
    """POST chat/completions with httpx, Authorization: Bearer <api key from settings>.
    Any failure (no key, timeout, non-200, empty content) raises llm.base.LLMError. The key is never logged."""
    name = "openrouter"

    def __init__(self, api_key: str, model: str):
        self.api_key, self.model = api_key, model

    def generate(self, request: DraftRequest, timeout: float) -> str:
        if not self.api_key:
            raise LLMError("OPENROUTER_API_KEY is not set")
        body = {"model": self.model, "temperature": 0.2, "max_tokens": 300,
                "messages": [{"role": "system", "content": request.system}, {"role": "user", "content": request.user}]}
        try:
            response = httpx.post(URL, json=body, timeout=timeout, headers={"Authorization": f"Bearer {self.api_key}"})
            response.raise_for_status()
            text = response.json()["choices"][0]["message"]["content"]
        except (httpx.HTTPError, KeyError, IndexError, ValueError, TypeError) as exc:
            raise LLMError(f"OpenRouter call failed: {type(exc).__name__}") from exc  # type only: URLs/keys stay out of logs
        if not isinstance(text, str) or not text.strip():
            raise LLMError("OpenRouter returned an empty answer")
        return text.strip()
