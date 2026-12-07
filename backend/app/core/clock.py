# Owner: M1 (Platform)
"""One place to ask "what time is it?". Tests freeze it so sample data (fixed 2026 dates) stays valid forever.
Note: JWT expiry (core/security.py) deliberately uses the REAL clock, not this one."""
from __future__ import annotations

from datetime import datetime, timezone

_fixed: datetime | None = None


def now() -> datetime:
    return _fixed if _fixed is not None else datetime.now(timezone.utc)


def set_fixed(moment: datetime | None) -> None:
    """Freeze the clock (tests only). Pass None to unfreeze."""
    global _fixed
    if moment is not None and moment.tzinfo is None:
        raise ValueError("fixed time must be timezone-aware")
    _fixed = moment
