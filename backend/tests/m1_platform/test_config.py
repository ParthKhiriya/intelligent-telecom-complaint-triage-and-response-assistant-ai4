# Owner: M1 (Platform)
import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_defaults_match_the_design():
    s = Settings(_env_file=None)
    assert (s.category_min_confidence, s.category_min_margin) == (0.60, 0.15)
    assert (s.semantic_dup_threshold, s.related_threshold) == (0.70, 0.45)
    assert (s.duplicate_window_hours, s.incident_window_hours, s.incident_min_complaints) == (72, 6, 3)
    assert (s.evidence_top_k, s.evidence_min_score, s.llm_timeout_seconds) == (3, 0.35, 8.0)
    assert s.storage == "memory" and s.llm_provider == "template"


def test_environment_variable_overrides_a_threshold(monkeypatch):
    monkeypatch.setenv("SEMANTIC_DUP_THRESHOLD", "0.9")
    assert Settings(_env_file=None).semantic_dup_threshold == 0.9


def test_out_of_range_threshold_is_rejected():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, related_threshold=1.5)


def test_unknown_storage_choice_is_rejected():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, storage="mongodb")


def test_jwt_secret_required_only_when_auth_is_on():
    with pytest.raises(RuntimeError):
        Settings(_env_file=None, auth_enabled=True, jwt_secret="").require_jwt_secret()
    assert Settings(_env_file=None, auth_enabled=False, jwt_secret="").require_jwt_secret() == ""
    assert Settings(_env_file=None, auth_enabled=True, jwt_secret="abc").require_jwt_secret() == "abc"


def test_redacted_hides_secrets():
    shown = Settings(_env_file=None, jwt_secret="top-secret", openrouter_api_key="k-123").redacted()
    assert shown["jwt_secret"] == "***" and shown["openrouter_api_key"] == "***"
    assert "top-secret" not in str(shown)
