# Owner: M1 (Platform)
"""Single source of configuration. Every tunable value in the system lives here.

Values come from environment variables or a `.env` file (see `.env.example`).
Changing a threshold in front of the panel is a one-line edit in `.env`, no code change.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # ---- server ----
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:5173"  # comma separated

    # ---- storage ----
    storage: Literal["memory", "postgres"] = "memory"  # memory = no database needed (tests, quick demo)
    database_url: str = "postgresql://postgres:postgres@localhost:5432/triage"
    db_pool_size: int = Field(default=5, ge=1, le=50)

    # ---- auth ----
    auth_enabled: bool = True
    jwt_secret: str = ""  # REQUIRED when auth_enabled; never commit a real value
    jwt_expiry_minutes: int = Field(default=60, ge=1)
    # only used by scripts/seed.py to create the two demo users (no real default passwords in code)
    seed_agent_email: str = "agent@demo.local"
    seed_agent_password: str = ""
    seed_supervisor_email: str = "lead@demo.local"
    seed_supervisor_password: str = ""

    # ---- request validation ----
    text_min_len: int = Field(default=10, ge=1)
    text_max_len: int = Field(default=2000, ge=10)
    location_min_len: int = 2
    location_max_len: int = 100
    max_body_bytes: int = 16_384
    clock_skew_minutes: int = 5
    max_complaint_age_days: int = 30

    # ---- classification / policy (FR-02, FR-07) ----
    classifier: Literal["sklearn", "rules"] = "sklearn"
    category_min_confidence: float = Field(default=0.60, ge=0.0, le=1.0)
    category_min_margin: float = Field(default=0.15, ge=0.0, le=1.0)
    multi_issue_second_score: float = Field(default=0.30, ge=0.0, le=1.0)
    min_informative_tokens: int = Field(default=4, ge=1)

    # ---- duplicate / incident linking (FR-03) ----
    duplicate_window_hours: int = Field(default=72, ge=1)
    incident_window_hours: int = Field(default=6, ge=1)
    semantic_dup_threshold: float = Field(default=0.70, ge=0.0, le=1.0)
    related_threshold: float = Field(default=0.45, ge=0.0, le=1.0)
    incident_min_complaints: int = Field(default=3, ge=2)

    # ---- retrieval (FR-04) ----
    embedder: Literal["auto", "minilm", "tfidf"] = "auto"  # auto = MiniLM if installed, else TF-IDF
    vector_index: Literal["memory"] = "memory"
    evidence_top_k: int = Field(default=3, ge=1, le=10)
    evidence_min_score: float = Field(default=0.35, ge=0.0, le=1.0)

    # ---- drafting (FR-06) ----
    llm_provider: Literal["template", "openrouter", "gemini"] = "template"
    llm_model: str = "openai/gpt-4o-mini"  # OpenRouter model id
    gemini_model: str = "gemini-3.5-flash-lite"  # Gemini model id (separate: the two vendors name models differently)
    llm_timeout_seconds: float = Field(default=8.0, gt=0)
    openrouter_api_key: str = ""
    gemini_api_key: str = ""
    prompt_version: str = "draft_v1"

    # ---- paging ----
    page_size_default: int = 20
    page_size_max: int = 100

    # ---- metrics (FR-09) ----
    manual_baseline_triage_seconds: float = 120.0  # replace with the stopwatch-measured median

    # ---- paths (relative to the backend folder) ----
    models_dir: str = "models"
    data_dir: str = "data"
    prompts_dir: str = "app/prompts"

    def require_jwt_secret(self) -> str:
        """Fail fast (not at first login) if auth is on but no secret was provided."""
        if self.auth_enabled and not self.jwt_secret:
            raise RuntimeError("JWT_SECRET must be set in .env when AUTH_ENABLED=true")
        return self.jwt_secret

    def redacted(self) -> dict:
        """Safe-to-log view of the settings (secrets hidden)."""
        data = self.model_dump()
        for key in ("jwt_secret", "openrouter_api_key", "gemini_api_key", "database_url"):
            if data.get(key):
                data[key] = "***"
        return data


@lru_cache
def get_settings() -> Settings:
    return Settings()
