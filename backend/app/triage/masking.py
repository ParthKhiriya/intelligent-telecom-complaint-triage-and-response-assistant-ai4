# Owner: M3 (ML)
"""FR-01 / privacy: replace personal data with tokens BEFORE anything is stored or sent to an LLM."""
from __future__ import annotations

from app.domain.models import MaskResult


class PiiMasker:
    """Contract (tests/m3_ml/test_masking.py):
      - Indian mobile numbers in common formats: 9829012345, +91 98290 12345, 098290-12345  -> [PHONE]
      - emails (a.b@gmail.com) -> [EMAIL];  UPI ids (name@okhdfc, no dot after @) -> [UPI]
      - transaction / account references: 4021XXXX8812, or any run of 9+ digits -> [TXN_REF]
      - normal amounts and times (299, 1,180, 10:15) must NOT be masked
      - masked_counts counts each token type, e.g. {"PHONE": 1}
    """

    def mask(self, text: str) -> MaskResult:
        raise NotImplementedError("M3: implement PiiMasker.mask (regexes, see docstring)")
