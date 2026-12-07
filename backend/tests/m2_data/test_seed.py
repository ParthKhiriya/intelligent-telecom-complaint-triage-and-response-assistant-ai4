# Owner: M2 (Data)
"""The seed script: creates users and the knowledge base once, and is safe to run twice."""
from pathlib import Path

import pytest

from app.core.config import Settings
from app.core.security import verify_password
from app.domain.enums import Role
from app.repositories.memory.store import make_memory_uow_factory
from scripts.seed import seed

KB_DIR = Path(__file__).resolve().parents[2] / "data" / "kb"


@pytest.fixture
def seed_settings():
    return Settings(_env_file=None, seed_agent_password="agent-pass-123", seed_supervisor_password="lead-pass-123")


def test_seed_creates_two_users_and_the_knowledge_base(seed_settings):
    factory = make_memory_uow_factory()
    result = seed(factory, seed_settings, KB_DIR)
    assert result["agents"] == 2 and result["knowledge"] >= 15
    with factory() as uow:
        agent = uow.agents.get_by_email(seed_settings.seed_agent_email)
        assert agent.role == Role.AGENT and verify_password("agent-pass-123", agent.password_hash)
        assert agent.password_hash != "agent-pass-123"
        assert uow.agents.get_by_email(seed_settings.seed_supervisor_email).role == Role.SUPERVISOR
        assert "BUL-JDH-03" in {k.id for k in uow.knowledge.list_approved()}


def test_seed_twice_changes_nothing_the_second_time(seed_settings):
    factory = make_memory_uow_factory()
    seed(factory, seed_settings, KB_DIR)
    again = seed(factory, seed_settings, KB_DIR)
    assert again["agents"] == 0


def test_seed_refuses_to_run_without_passwords():
    with pytest.raises(ValueError):
        seed(make_memory_uow_factory(), Settings(_env_file=None), KB_DIR)
