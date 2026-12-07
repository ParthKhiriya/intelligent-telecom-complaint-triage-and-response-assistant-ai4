# Owner: M3 (ML)
"""FR-07: decide whether the case is safe to auto-suggest or must fall back to a human."""
from __future__ import annotations

from typing import Sequence

from app.core.config import Settings
from app.domain.models import Classification, Evidence, PolicyResult


class ConfidencePolicy:
    """evaluate(classification, evidence, text_masked) -> PolicyResult.

    Reasons (each a config threshold):
      low_confidence       confidence < category_min_confidence                      (0.60 passes, 0.59 fails)
      low_margin           margin < category_min_margin
      multi_issue_suspected the two best scores are both >= multi_issue_second_score
      too_short            fewer than min_informative_tokens words after masking
      category_other       category is Other
      no_evidence          no evidence AND category is not Other
      escalation_signal    text mentions: legal, consumer court, lawyer, harassment, police, threat
    Fallback kind, FIRST match wins:  escalation_signal -> ROUTE_TO_HUMAN;  multi_issue_suspected -> ROUTE_TO_HUMAN;
      any of low_confidence/low_margin/too_short/category_other -> CLARIFY;  no_evidence -> ROUTE_TO_HUMAN.
    No reasons -> PolicyResult(needs_human=False, fallback=None, reasons=[]).  Contract: tests/m3_ml/test_policy.py
    """

    def __init__(self, settings: Settings):
        self.settings = settings

    def evaluate(self, classification: Classification, evidence: Sequence[Evidence], text_masked: str) -> PolicyResult:
        raise NotImplementedError("M3: implement ConfidencePolicy.evaluate")
