# Owner: M2 (Data)
"""Entry point (from backend/):  python -m scripts.seed
Seeds one agent + one supervisor (emails and passwords come from .env, never from code), and loads data/kb/*.json (M4).
Idempotent: running it twice changes nothing the second time.

Embedding note: MiniLM vectors do not depend on our data, so they are stored with the knowledge items. TF-IDF vectors
depend on the fitted vocabulary, so they would be wrong after any change; with TF-IDF the container re-embeds the
knowledge base in memory at startup (Step 2) and the stored embedding stays NULL."""
from __future__ import annotations

import logging
import sys
import uuid
from pathlib import Path

from app.core.config import Settings, get_settings
from app.core.security import hash_password
from app.domain.enums import Role
from app.domain.models import Agent
from app.knowledge.loader import load_knowledge
from app.repositories.base import UnitOfWorkFactory

log = logging.getLogger("seed")


def seed(uow_factory: UnitOfWorkFactory, settings: Settings, kb_dir: Path, embedder=None) -> dict:
    """Returns counts of what was created, e.g. {"agents": 2, "knowledge": 16}."""
    created = {"agents": 0, "knowledge": 0}
    users = ((settings.seed_agent_email, settings.seed_agent_password, Role.AGENT),
             (settings.seed_supervisor_email, settings.seed_supervisor_password, Role.SUPERVISOR))
    with uow_factory() as uow:
        for email, password, role in users:
            if not password:
                raise ValueError("SEED_AGENT_PASSWORD and SEED_SUPERVISOR_PASSWORD must be set in .env (min 8 characters)")
            if uow.agents.get_by_email(email) is None:
                uow.agents.add(Agent(id=str(uuid.uuid4()), email=email, password_hash=hash_password(password), role=role))
                created["agents"] += 1
        items = load_knowledge(kb_dir, embedder)
        uow.knowledge.upsert_many(items)  # upsert: safe to repeat
        created["knowledge"] = len(items)
        uow.commit()
    return created


def main() -> None:
    logging.basicConfig(level="INFO", format="%(levelname)s %(message)s")
    settings = get_settings()
    from app.core.container import build_uow_factory
    from app.ml.embedder import build_embedder
    embedder = build_embedder(settings.embedder, cache_dir=settings.models_dir)
    try:
        result = seed(build_uow_factory(settings), settings, Path(settings.data_dir) / "kb",
                      embedder if embedder.name == "minilm" else None)
    except ValueError as exc:
        log.error("%s", exc)
        sys.exit(1)
    log.info("seeded: %s", result)


if __name__ == "__main__":
    main()
