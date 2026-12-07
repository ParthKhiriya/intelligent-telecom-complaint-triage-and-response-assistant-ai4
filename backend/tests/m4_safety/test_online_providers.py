# Owner: M4 (Safety)
"""The online providers are tested WITHOUT internet: httpx.post is replaced by a stub."""
import httpx
import pytest

from app.domain.enums import ActionCode
from app.llm import gemini_provider, openrouter_provider
from app.llm.base import LLMError
from tests.m4_safety.test_llm_providers import request_for

REQ = request_for(ActionCode.ROUTE_TO_AGENT, [])


class FakeResponse:
    def __init__(self, payload, status=200):
        self.payload, self.status = payload, status

    def raise_for_status(self):
        if self.status >= 400:
            raise httpx.HTTPStatusError("bad", request=None, response=None)

    def json(self):
        return self.payload


CASES = [(openrouter_provider, openrouter_provider.OpenRouterProvider("k", "m"), {"choices": [{"message": {"content": " Hello "}}]}),
         (gemini_provider, gemini_provider.GeminiProvider("k"), {"candidates": [{"content": {"parts": [{"text": " Hello "}]}}]})]


@pytest.mark.parametrize("module,provider,payload", CASES)
def test_success_returns_trimmed_text_and_sends_the_key_in_a_header(monkeypatch, module, provider, payload):
    seen = {}
    monkeypatch.setattr(module.httpx, "post", lambda url, **kw: seen.update(url=url, **kw) or FakeResponse(payload))
    assert provider.generate(REQ, 2.0) == "Hello"
    assert "k" not in seen["url"].split("?")[-1] and seen["timeout"] == 2.0 and any("k" in v for v in seen["headers"].values())


@pytest.mark.parametrize("module,provider,payload", CASES)
@pytest.mark.parametrize("failure", ["timeout", "http500", "bad_shape", "empty"])
def test_every_failure_is_an_llm_error(monkeypatch, module, provider, payload, failure):
    def post(url, **kw):
        if failure == "timeout":
            raise httpx.ReadTimeout("slow")
        return FakeResponse({} if failure == "bad_shape" else ({"choices": [{"message": {"content": ""}}]} if module is openrouter_provider
                            else {"candidates": [{"content": {"parts": [{"text": ""}]}}]}) if failure == "empty" else payload,
                            500 if failure == "http500" else 200)
    monkeypatch.setattr(module.httpx, "post", post)
    with pytest.raises(LLMError):
        provider.generate(REQ, 1.0)
