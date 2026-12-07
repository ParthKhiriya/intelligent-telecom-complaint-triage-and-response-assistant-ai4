# Owner: M2 (Data)
"""PostgreSQL implementation (psycopg 3, raw parameterized SQL, one connection per UnitOfWork). Schema: backend/db/schema.sql."""
from __future__ import annotations

from app.repositories.base import UnitOfWorkFactory


def make_postgres_uow_factory(database_url: str, pool_size: int = 5) -> UnitOfWorkFactory:
    """Return a factory backed by a psycopg_pool.ConnectionPool. __enter__ takes a connection and starts a transaction;
    commit() commits; __exit__ without commit() rolls back. EVERY query uses %s placeholders (never string formatting).
    Embeddings are stored as REAL[]. Must pass the SAME tests as the memory version (tests/m2_data/test_repositories.py)
    when the environment variable TEST_DATABASE_URL is set."""
    raise NotImplementedError("M2: implement make_postgres_uow_factory")
