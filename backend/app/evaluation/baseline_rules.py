# Owner: M3 (ML)
"""Keyword-rules baseline the ML classifier must beat (reported in the evaluation)."""
from __future__ import annotations

from app.domain.enums import Category


class KeywordRulesClassifier:
    """predict(text) -> Category. Count keyword hits per category; highest wins; no hits -> Category.OTHER.
    Suggested keywords: Network (internet, data, signal, network, 4g, tower, call drop), Recharge (recharge, top up, plan not active, upi, credited),
    Billing (bill, charged, invoice, twice, postpaid), Activation (sim, activate, activation, port, kyc).
    Contract: tests/m3_ml/test_evaluation.py"""

    def predict(self, text: str) -> Category:
        raise NotImplementedError("M3: implement KeywordRulesClassifier.predict")
