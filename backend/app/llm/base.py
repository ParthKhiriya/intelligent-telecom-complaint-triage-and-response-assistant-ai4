# Owner: M4 (Safety)  [written by M1 in Step 0; M4 owns it afterwards]
"""The LLM swap point. Every provider (template, OpenRouter, Gemini) implements this Protocol."""
from __future__ import annotations

from typing import Protocol, runtime_checkable

from app.domain.models import DraftRequest


class LLMError(Exception):
    """Raised by a provider on timeout, HTTP error, quota, missing key, or empty answer.
    ResponseDrafter catches it and falls back to the template provider."""


@runtime_checkable
class LLMProvider(Protocol):
    name: str  # "template" | "openrouter" | "gemini"

    def generate(self, request: DraftRequest, timeout: float) -> str:
        """Return the reply text. Must raise LLMError (not any other exception) on failure."""
        ...
