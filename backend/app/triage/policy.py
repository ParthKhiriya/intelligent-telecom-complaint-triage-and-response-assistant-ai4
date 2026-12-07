# Owner: M3 (ML)
"""FR-07: decide whether the case is safe to auto-suggest or must fall back to a human."""
from __future__ import annotations

import re
from typing import Sequence

from app.core.config import Settings
from app.domain.enums import Category, FallbackKind
from app.domain.models import Classification, Evidence, PolicyResult

ESCALATION_TERMS = ("legal", "consumer court", "lawyer", "harassment", "police", "threat")
_TOKEN = re.compile(r"[a-z0-9]+")
_MASK_TOKEN = re.compile(r"\[[A-Z_]+\]")  # [PHONE] etc. are not informative words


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
        cfg = self.settings
        ranked = sorted(classification.scores.values(), reverse=True)
        words = _TOKEN.findall(_MASK_TOKEN.sub(" ", text_masked).lower())
        lowered = text_masked.lower()
        checks = [
            ("low_confidence", classification.confidence < cfg.category_min_confidence),
            ("low_margin", classification.margin < cfg.category_min_margin),
            ("multi_issue_suspected", len(ranked) > 1 and ranked[1] >= cfg.multi_issue_second_score),
            ("too_short", len(words) < cfg.min_informative_tokens),
            ("category_other", classification.category == Category.OTHER),
            ("no_evidence", not evidence and classification.category != Category.OTHER),
            ("escalation_signal", any(re.search(rf"\b{re.escape(t)}\b", lowered) for t in ESCALATION_TERMS)),
        ]
        reasons = [name for name, hit in checks if hit]
        if not reasons:
            return PolicyResult(needs_human=False, fallback=None, reasons=[])
        # First match wins. Human-only situations (anger, two issues) outrank "ask the customer" because a
        # clarification question to someone threatening legal action would make things worse.
        if "escalation_signal" in reasons or "multi_issue_suspected" in reasons:
            fallback = FallbackKind.ROUTE_TO_HUMAN
        elif {"low_confidence", "low_margin", "too_short", "category_other"} & set(reasons):
            fallback = FallbackKind.CLARIFY
        else:
            fallback = FallbackKind.ROUTE_TO_HUMAN
        return PolicyResult(needs_human=True, fallback=fallback, reasons=reasons)
