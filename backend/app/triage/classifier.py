# Owner: M3 (ML)
"""FR-02: category (ML) + intent and urgency (transparent rules), each with a reason. See ADR-004."""
from __future__ import annotations

from typing import Sequence

from app.core.config import Settings
from app.domain.enums import Category
from app.domain.models import Classification, UrgencyAssessment


class CategoryClassifier:
    """TF-IDF (word 1-2 grams + char 3-5 grams) + LogisticRegression(class_weight="balanced").

    Contract (tests/m3_ml/test_classifier.py):
      - CategoryClassifier.train(texts, labels, seed=42) -> fitted classifier (labels are Category values)
      - predict(text) -> Classification: scores for ALL five categories sum to ~1; confidence = top score;
        margin = top - second; top_terms = up to 5 words from the text that pushed towards the winner;
        intent from IntentRules (below); model_version non-empty
      - save(path) / load(path) with joblib
      - assess_urgency(category, text, related_count) -> UrgencyAssessment (UrgencyRules, below)

    IntentRules (keyword lookup inside the predicted category):
      Network: "slow_speed" if text has slow/speed; "no_service" if no/not/stopped/down + internet/data/signal/network/4g; else "network_issue"
      Recharge: "recharge_not_credited"; Billing: "billing_dispute"; Activation: "activation_pending"; Other: "general_query"

    UrgencyRules: base Network/Recharge/Activation = medium, Billing/Other = low;
      +1 level if a signal phrase is present (urgent, emergency, work from home, hospital, business, port out, third time);
      always HIGH when related_count >= 3 (reason "related_incident_count>=3"). Reasons list says why.
    """

    def __init__(self, settings: Settings | None = None):
        self.settings = settings

    @classmethod
    def train(cls, texts: Sequence[str], labels: Sequence[str], seed: int = 42) -> "CategoryClassifier":
        raise NotImplementedError("M3: implement CategoryClassifier.train")

    def save(self, path: str) -> None:
        raise NotImplementedError("M3: implement save")

    @classmethod
    def load(cls, path: str, settings: Settings | None = None) -> "CategoryClassifier":
        raise NotImplementedError("M3: implement load")

    def predict(self, text: str) -> Classification:
        raise NotImplementedError("M3: implement CategoryClassifier.predict")

    def assess_urgency(self, category: Category, text: str, related_count: int) -> UrgencyAssessment:
        raise NotImplementedError("M3: implement CategoryClassifier.assess_urgency")
