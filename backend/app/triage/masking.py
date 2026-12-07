# Owner: M3 (ML)
"""FR-01 / privacy: replace personal data with tokens BEFORE anything is stored or sent to an LLM."""
from __future__ import annotations

import re

from app.domain.models import MaskResult


# Order matters: email before UPI (both contain @), phone before the generic long-number rule (a phone IS 10 digits).
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_UPI = re.compile(r"(?<![\w.])[\w.-]{2,}@[A-Za-z]{2,}\b(?!\.\w)")
_PHONE = re.compile(r"(?<![\d])(?:\+91[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5}(?!\d)")
_TXN = re.compile(r"\b\d{4}[Xx*]{2,}\d{2,}\b|(?<![\d,.])\d{9,}(?![\d])|\b(?:TXN|UTR|REF|ORD|INV)[-_]?[A-Z0-9]{5,}\b", re.IGNORECASE)
_RULES = (("EMAIL", _EMAIL), ("UPI", _UPI), ("PHONE", _PHONE), ("TXN_REF", _TXN))


class PiiMasker:
    """Contract (tests/m3_ml/test_masking.py):
      - Indian mobile numbers in common formats: 9829012345, +91 98290 12345, 098290-12345  -> [PHONE]
      - emails (a.b@gmail.com) -> [EMAIL];  UPI ids (name@okhdfc, no dot after @) -> [UPI]
      - transaction / account references: 4021XXXX8812, or any run of 9+ digits -> [TXN_REF]
      - normal amounts and times (299, 1,180, 10:15) must NOT be masked
      - masked_counts counts each token type, e.g. {"PHONE": 1}
    """

    def mask(self, text: str) -> MaskResult:
        counts: dict[str, int] = {}
        for token, pattern in _RULES:
            text, n = pattern.subn(f"[{token}]", text)
            if n:
                counts[token] = n
        return MaskResult(text=text, masked_counts=counts)
