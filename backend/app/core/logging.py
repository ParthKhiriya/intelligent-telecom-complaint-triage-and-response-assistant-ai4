# Owner: M1 (Platform)
"""Logging setup and a request-id contextvar, so every log line of one request can be tied together."""
from __future__ import annotations

import logging
from contextvars import ContextVar

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")


class _RequestIdFilter(logging.Filter):
    """Why a filter: it stamps the current request id on every record without each caller passing it around."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get()
        return True


def setup_logging(level: str = "INFO") -> None:
    root = logging.getLogger()
    root.setLevel(level.upper())
    if any(getattr(h, "_triage", False) for h in root.handlers):
        return  # idempotent: create_app may run many times in tests
    handler = logging.StreamHandler()
    handler._triage = True  # type: ignore[attr-defined]
    handler.addFilter(_RequestIdFilter())
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s [%(request_id)s] %(name)s: %(message)s"))
    root.addHandler(handler)
