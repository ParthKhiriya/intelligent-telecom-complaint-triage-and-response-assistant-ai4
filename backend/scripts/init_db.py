# Owner: M2 (Data)
"""Entry point (from backend/):  python -m scripts.init_db
Applies db/schema.sql to DATABASE_URL. Idempotent (CREATE ... IF NOT EXISTS), so running it twice is harmless."""
from __future__ import annotations

import logging
import sys
from pathlib import Path

import psycopg

from app.core.config import get_settings

SCHEMA_FILE = Path(__file__).resolve().parent.parent / "db" / "schema.sql"
log = logging.getLogger("init_db")


def apply_schema(database_url: str) -> None:
    sql = SCHEMA_FILE.read_text(encoding="utf-8")
    with psycopg.connect(database_url) as conn:  # the with-block commits on success, rolls back on error
        conn.execute(sql)


def main() -> None:
    logging.basicConfig(level="INFO", format="%(levelname)s %(message)s")
    settings = get_settings()
    try:
        apply_schema(settings.database_url)
    except psycopg.OperationalError as exc:
        log.error("Cannot reach the database (check DATABASE_URL and that the database exists): %s", exc)
        sys.exit(1)
    log.info("schema applied")


if __name__ == "__main__":
    main()
