# Owner: M3 (ML)
"""Text and location normalisation used for exact-duplicate hashing and location gating."""
from __future__ import annotations

import hashlib
import re

_NON_WORD = re.compile(r"[^a-z0-9\s]")
_SPACES = re.compile(r"\s+")
# Extend as new spellings appear in data; keys are lower-case.
LOCATION_ALIASES = {"jdh": "jodhpur"}


def normalize_text(text: str) -> str:
    """Lower-case, drop punctuation (keep letters/digits/spaces), collapse whitespace, strip.
    "No  Internet since 8 AM!!!" -> "no internet since 8 am" """
    return _SPACES.sub(" ", _NON_WORD.sub("", text.lower())).strip()


def text_hash(text: str) -> str:
    """SHA-256 hex digest (64 chars) of normalize_text(text). Same normalised text -> same hash."""
    return hashlib.sha256(normalize_text(text).encode("utf-8")).hexdigest()


def normalize_location(raw: str | None) -> str | None:
    """"Sardarpura, Jodhpur" -> "jodhpur/sardarpura"  (city first, then area; lower-case; trimmed).
    One part -> just that part. None or blank -> None. Users type area first, so the parts are reversed."""
    if raw is None:
        return None
    parts = [LOCATION_ALIASES.get(p.strip().lower(), p.strip().lower()) for p in raw.split(",")]
    parts = [_SPACES.sub(" ", p) for p in parts if p]
    return "/".join(reversed(parts)) if parts else None
