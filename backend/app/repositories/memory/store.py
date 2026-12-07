# Owner: M2 (Data)
"""In-memory implementation of every repository in repositories/base.py. Used by ALL tests and for a database-free demo."""
from __future__ import annotations

from app.repositories.base import UnitOfWorkFactory


def make_memory_uow_factory() -> UnitOfWorkFactory:
    """Return a factory; each call gives a UnitOfWork that shares ONE underlying store (dicts/lists) created here.

    Transaction behaviour that tests rely on (tests/m2_data/test_repositories.py):
      - `with factory() as uow:` snapshots the store; leaving the block WITHOUT uow.commit() restores the snapshot (rollback)
      - an exception inside the block also rolls back
      - after commit() the changes are visible to the next `with factory()` block
    Behave like the Postgres version: add() of an existing complaint id raises ValueError; list orderings follow base.py docstrings;
    mark_decided_if_version is all-or-nothing; AuditRepository has no update/delete.
    """
    raise NotImplementedError("M2: implement make_memory_uow_factory (MemoryStore + MemoryUnitOfWork + repository classes)")
