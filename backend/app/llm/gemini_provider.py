# Owner: M4 (Safety)
"""Optional online provider via the Gemini REST API. Never needed for the demo."""
from __future__ import annotations

from app.domain.models import DraftRequest


class GeminiProvider:
    """Call the Gemini generateContent REST endpoint with httpx (no new SDK). Any failure raises llm.base.LLMError."""
    name = "gemini"

    def __init__(self, api_key: str, model: str = "gemini-1.5-flash"):
        self.api_key, self.model = api_key, model

    def generate(self, request: DraftRequest, timeout: float) -> str:
        raise NotImplementedError("M4: implement GeminiProvider.generate")
