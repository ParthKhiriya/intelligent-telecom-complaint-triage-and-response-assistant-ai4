# Owner: M3 (ML)
"""Keyword-rules baseline the ML classifier must beat (reported in the evaluation)."""
from __future__ import annotations

from app.domain.enums import Category


_KEYWORDS = {
    Category.RECHARGE: ("recharge", "top up", "topup", "plan not active", "upi", "credited", "debited"),
    Category.BILLING: ("bill", "charged", "invoice", "twice", "postpaid", "charges"),
    Category.ACTIVATION: ("sim", "activate", "activation", "port", "kyc"),
    Category.NETWORK: ("internet", "data", "signal", "network", "4g", "tower", "call drop", "broadband", "wifi"),
}


class KeywordRulesClassifier:
    """predict(text) -> Category. Count keyword hits per category; highest wins; no hits -> Category.OTHER.
    Suggested keywords: Network (internet, data, signal, network, 4g, tower, call drop), Recharge (recharge, top up, plan not active, upi, credited),
    Billing (bill, charged, invoice, twice, postpaid), Activation (sim, activate, activation, port, kyc).
    Contract: tests/m3_ml/test_evaluation.py"""

    def predict(self, text: str) -> Category:
        lowered = text.lower()
        hits = {cat: sum(kw in lowered for kw in kws) for cat, kws in _KEYWORDS.items()}
        best = max(hits, key=hits.get)  # ties go to the first category in _KEYWORDS (dict order is stable)
        return best if hits[best] > 0 else Category.OTHER
