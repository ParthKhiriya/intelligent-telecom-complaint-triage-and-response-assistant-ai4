# Owner: M3 (ML)
"""Text and location normalisation used for exact-duplicate hashing and location gating."""
from __future__ import annotations


def normalize_text(text: str) -> str:
    """Lower-case, drop punctuation (keep letters/digits/spaces), collapse whitespace, strip.
    "No  Internet since 8 AM!!!" -> "no internet since 8 am" """
    raise NotImplementedError("M3: implement normalize_text")


def text_hash(text: str) -> str:
    """SHA-256 hex digest (64 chars) of normalize_text(text). Same normalised text -> same hash."""
    raise NotImplementedError("M3: implement text_hash")


def normalize_location(raw: str | None) -> str | None:
    """"Sardarpura, Jodhpur" -> "jodhpur/sardarpura"  (city first, then area; lower-case; trimmed).
    One part -> just that part ("jodhpur"). None or blank -> None. Alias map: {"jdh": "jodhpur"} (extend as needed)."""
    raise NotImplementedError("M3: implement normalize_location")
