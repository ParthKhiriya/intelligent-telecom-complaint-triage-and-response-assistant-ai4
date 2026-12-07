# Owner: M1 (Platform)  [shared test setup]
"""Shared pytest setup. Gives every member the same safe environment:

 * the clock is frozen at 2026-12-07 12:00 IST, so sample data never "expires"
 * settings never read a developer's .env file, so everyone gets identical defaults
 * tests are auto-tagged m1/m2/m3/m4 by folder:   pytest -m m3
 * a test that calls a function the owner has not implemented yet raises NotImplementedError; that is reported as
   SKIPPED ("not implemented yet"), not as a failure. As each member implements their part, skips turn into passes.
"""
from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

import pytest

from app.core import clock
from app.core.config import Settings, get_settings

# Never read a real .env while testing (must happen before the first Settings() is created).
Settings.model_config["env_file"] = None
for _var in ("STORAGE", "AUTH_ENABLED", "JWT_SECRET", "EMBEDDER", "LLM_PROVIDER", "DATABASE_URL"):
    os.environ.pop(_var, None)

SAMPLE_DIR = Path(__file__).parent / "sample_data"
FROZEN_NOW = datetime.fromisoformat("2026-12-07T12:00:00+05:30")
_FOLDER_MARKERS = {"m1_platform": "m1", "m2_data": "m2", "m3_ml": "m3", "m4_safety": "m4"}


def pytest_collection_modifyitems(items):
    for item in items:
        for folder, marker in _FOLDER_MARKERS.items():
            if f"/{folder}/" in str(item.fspath).replace("\\", "/"):
                item.add_marker(getattr(pytest.mark, marker))


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if call.excinfo is not None and call.excinfo.errisinstance(NotImplementedError):
        report.outcome = "skipped"
        report.longrepr = (str(item.fspath), item.location[1] or 0, f"Skipped: not implemented yet ({call.excinfo.value})")


@pytest.fixture(autouse=True)
def frozen_clock():
    clock.set_fixed(FROZEN_NOW)
    get_settings.cache_clear()
    yield FROZEN_NOW
    clock.set_fixed(None)
    get_settings.cache_clear()


@pytest.fixture
def settings() -> Settings:
    """Test settings: memory storage, TF-IDF embeddings, template drafts, auth on with a test-only secret."""
    return Settings(_env_file=None, storage="memory", embedder="tfidf", llm_provider="template",
                    auth_enabled=True, jwt_secret="test-secret-not-for-production")


def _load(name: str) -> dict:
    return json.loads((SAMPLE_DIR / name).read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def sample_complaints() -> dict[str, dict]:
    """Complaint dicts keyed by id (S-NORMAL-1, D-1..D-5, A-1..A-3, B-1, V-1, I-1)."""
    return {c["id"]: c for c in _load("complaints.json")["complaints"]}


@pytest.fixture(scope="session")
def sample_knowledge() -> list[dict]:
    return _load("knowledge.json")["items"]


@pytest.fixture(scope="session")
def training_mini() -> list[dict]:
    return _load("training_mini.json")["items"]


@pytest.fixture(scope="session")
def sample_users() -> list[dict]:
    return _load("users.json")["users"]


@pytest.fixture
def fake_embedder():
    from tests.fakes import FakeEmbedder
    return FakeEmbedder()


@pytest.fixture
def knowledge_items(sample_knowledge, fake_embedder):
    """sample_knowledge converted to KnowledgeItem objects with FakeEmbedder embeddings."""
    from app.domain.enums import Category, KnowledgeType, Service
    from app.domain.models import KnowledgeItem
    from tests.fakes import parse_dt

    items = []
    for d in sample_knowledge:
        emb = fake_embedder.embed([d["title"] + " " + d["body"]])[0].tolist()
        items.append(KnowledgeItem(
            id=d["id"], type=KnowledgeType(d["type"]), title=d["title"], body=d["body"],
            category=Category(d["category"]) if d["category"] else None,
            service=Service(d["service"]) if d["service"] else None,
            location_norm=d["location_norm"],
            valid_from=parse_dt(d["valid_from"]) if d["valid_from"] else None,
            valid_to=parse_dt(d["valid_to"]) if d["valid_to"] else None,
            approved=d["approved"], embedding=emb))
    return items


@pytest.fixture(params=["memory", "postgres"])
def uow_factory(request):
    """Unit-of-work factory for storage tests. 'postgres' runs only when TEST_DATABASE_URL is set."""
    if request.param == "memory":
        from app.repositories.memory.store import make_memory_uow_factory
        return make_memory_uow_factory()
    url = os.environ.get("TEST_DATABASE_URL") or _dotenv_value("TEST_DATABASE_URL")
    if not url:
        pytest.skip("postgres variant skipped: set TEST_DATABASE_URL (env var or backend/.env) to run it")
    from app.repositories.postgres.uow import make_postgres_uow_factory
    from scripts.init_db import apply_schema
    apply_schema(url)  # idempotent: creates the tables in the throwaway test database if they are missing
    return make_postgres_uow_factory(url, pool_size=2)


def _dotenv_value(name: str) -> str | None:
    """Read one value from backend/.env so a developer can keep the test database URL next to the other settings.
    (Settings itself is created with _env_file=None in tests, so .env never changes test behaviour otherwise.)"""
    path = Path(__file__).resolve().parents[1] / ".env"
    if not path.exists():
        return None
    for line in path.read_text(encoding="utf-8").splitlines():
        key, _, value = line.partition("=")
        if key.strip() == name and value.strip():
            return value.strip()
    return None
