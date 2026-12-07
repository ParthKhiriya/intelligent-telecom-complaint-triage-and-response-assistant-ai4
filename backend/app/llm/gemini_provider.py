# Owner: M4 (Safety)
"""Optional online provider via the Gemini REST API. Never needed for the demo."""
from __future__ import annotations

import httpx

from app.domain.models import DraftRequest
from app.llm.base import LLMError

URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


class GeminiProvider:
    """Calls the Gemini generateContent REST endpoint with httpx (no new SDK). Any failure raises llm.base.LLMError.
    The key travels in a header (x-goog-api-key), not in the URL, so it cannot leak into logs through the address."""
    name = "gemini"

    def __init__(self, api_key: str, model: str = "gemini-3.5-flash-lite"):
        self.api_key, self.model = api_key, model

    def generate(self, request: DraftRequest, timeout: float) -> str:
        if not self.api_key:
            raise LLMError("GEMINI_API_KEY is not set")
        body = {"systemInstruction": {"parts": [{"text": request.system}]},
                "contents": [{"role": "user", "parts": [{"text": request.user}]}],
                "generationConfig": {"temperature": 0.2, "maxOutputTokens": 600}}
        try:
            response = httpx.post(URL.format(model=self.model), json=body, timeout=timeout,
                                  headers={"x-goog-api-key": self.api_key})
            response.raise_for_status()
            text = response.json()["candidates"][0]["content"]["parts"][0]["text"]
        except (httpx.HTTPError, KeyError, IndexError, ValueError, TypeError) as exc:
            raise LLMError(f"Gemini call failed: {type(exc).__name__}") from exc
        if not isinstance(text, str) or not text.strip():
            raise LLMError("Gemini returned an empty answer")
        return text.strip()
