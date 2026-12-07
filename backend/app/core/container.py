# Owner: M1 (Platform)
"""Factory / dependency-injection root: reads Settings and builds the concrete classes (Step 1d, extended in Steps 2-4).
Swap point: "use technology B" = write one class + change one value in .env."""
from __future__ import annotations

from app.core.config import Settings
from app.repositories.base import UnitOfWorkFactory


def build_uow_factory(settings: Settings) -> UnitOfWorkFactory:
    """STORAGE=memory (no database) or STORAGE=postgres (DATABASE_URL). Imports are lazy so the memory mode never
    needs a database driver to be configured."""
    if settings.storage == "postgres":
        from app.repositories.postgres.uow import make_postgres_uow_factory
        return make_postgres_uow_factory(settings.database_url, settings.db_pool_size)
    from app.repositories.memory.store import make_memory_uow_factory
    return make_memory_uow_factory()


def build_services(settings: Settings):
    raise NotImplementedError("M1 (Step 2): implement build_services (classifier, embedder, retriever, drafter, TriageService)")
