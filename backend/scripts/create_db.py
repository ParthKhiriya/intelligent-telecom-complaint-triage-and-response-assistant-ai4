# Owner: M2 (Data)
"""Entry point (from backend/):  python -m scripts.create_db
Creates the databases named in DATABASE_URL and TEST_DATABASE_URL (from backend/.env) if they do not exist yet.
It connects to the built-in 'postgres' database to do that. Safe to repeat. Does not touch existing data."""
from __future__ import annotations

import logging
import sys
from pathlib import Path

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo

log = logging.getLogger("create_db")


def _env_value(name: str) -> str | None:
    path = Path(__file__).resolve().parents[1] / ".env"
    if not path.exists():
        return None
    for line in path.read_text(encoding="utf-8").splitlines():
        key, _, value = line.partition("=")
        if key.strip() == name and value.strip():
            return value.strip()
    return None


def ensure_database(url: str) -> bool:
    """Create the database named in `url` if missing. Returns True when it was created."""
    name = conninfo_to_dict(url)["dbname"]
    admin_url = make_conninfo(url, dbname="postgres")
    with psycopg.connect(admin_url, autocommit=True) as conn:  # CREATE DATABASE cannot run inside a transaction
        if conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone():
            return False
        conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))  # Identifier quotes the name safely
        return True


def main() -> None:
    logging.basicConfig(level="INFO", format="%(levelname)s %(message)s")
    urls = [u for u in (_env_value("DATABASE_URL"), _env_value("TEST_DATABASE_URL")) if u]
    if not urls:
        log.error("Set DATABASE_URL (and TEST_DATABASE_URL) in backend/.env first")
        sys.exit(1)
    for url in urls:
        try:
            made = ensure_database(url)
        except psycopg.OperationalError as exc:
            log.error("Cannot connect to PostgreSQL (check user, password and that the service is running): %s",
                      str(exc).splitlines()[0])
            sys.exit(1)
        log.info("%s: %s", conninfo_to_dict(url)["dbname"], "created" if made else "already exists")


if __name__ == "__main__":
    main()
