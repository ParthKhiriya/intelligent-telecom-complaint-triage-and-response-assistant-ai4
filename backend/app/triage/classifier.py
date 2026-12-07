# Owner: M3 (ML)
"""FR-02: category (ML) + intent and urgency (transparent rules), each with a reason. See ADR-004."""
from __future__ import annotations

import re
from typing import Sequence

import joblib
from scipy.sparse import hstack
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.linear_model import LogisticRegression

from app.core.config import Settings
from app.domain.enums import Category, Urgency
from app.domain.models import Classification, UrgencyAssessment

_WORDS = re.compile(r"[a-z0-9]+")
_NEGATIONS = {"no", "not", "stopped", "down", "nahi", "without"}
_SERVICE_WORDS = {"internet", "data", "signal", "network", "4g", "5g"}
_SIGNALS = ("urgent", "emergency", "work from home", "hospital", "business", "port out", "third time")
# Language that means "a human must look at this now": legal threats, harassment, regulators. Jumps straight to HIGH.
_ESCALATION = ("consumer court", "legal", "lawyer", "harassment", "police", "ombudsman", "trai complaint")
_BASE_URGENCY = {Category.NETWORK: Urgency.MEDIUM, Category.RECHARGE: Urgency.MEDIUM, Category.ACTIVATION: Urgency.MEDIUM,
                 Category.BILLING: Urgency.LOW, Category.OTHER: Urgency.LOW}
_LEVELS = [Urgency.LOW, Urgency.MEDIUM, Urgency.HIGH]
_INTENT_BY_CATEGORY = {Category.RECHARGE: "recharge_not_credited", Category.BILLING: "billing_dispute",
                       Category.ACTIVATION: "activation_pending", Category.OTHER: "general_query"}
_CATEGORIES = [c.value for c in Category]


class CategoryClassifier:
    """TF-IDF (word 1-2 grams + char 3-5 grams) + LogisticRegression(class_weight="balanced").

    Why this model (ADR-004): a few hundred short texts, five classes, no GPU. Linear models on TF-IDF are fast to
    train, give calibrated-ish probabilities (needed for the confidence gate) and are explainable through their
    weights. Char n-grams make it robust to typos ("recharg", "interent").

    Intent and urgency are plain rules on purpose: every output carries a human-readable reason.
    """

    def __init__(self, settings: Settings | None = None):
        self.settings = settings
        self._word: TfidfVectorizer | None = None
        self._char: TfidfVectorizer | None = None
        self._model: LogisticRegression | None = None
        self.model_version = "untrained"

    # ------------------------------------------------------------------ training
    @classmethod
    def train(cls, texts: Sequence[str], labels: Sequence[str], seed: int = 42) -> "CategoryClassifier":
        if len(texts) != len(labels):
            raise ValueError("texts and labels must have the same length")
        unknown = sorted({str(l) for l in labels} - set(_CATEGORIES))
        if unknown:
            raise ValueError(f"unknown labels: {unknown}")
        if len(set(labels)) < 2:
            raise ValueError("need at least two different categories to train")
        self = cls()
        lowered = [t.lower() for t in texts]
        self._word = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1)
        self._char = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, min_df=1)
        features = hstack([self._word.fit_transform(lowered), self._char.fit_transform(lowered)]).tocsr()
        self._model = LogisticRegression(C=10.0, class_weight="balanced", max_iter=2000, random_state=seed)
        self._model.fit(features, [str(l) for l in labels])
        self.model_version = f"tfidf-lr-v1-n{len(texts)}-seed{seed}"
        return self

    def save(self, path: str) -> None:
        joblib.dump({"word": self._word, "char": self._char, "model": self._model, "version": self.model_version}, path)

    @classmethod
    def load(cls, path: str, settings: Settings | None = None) -> "CategoryClassifier":
        data = joblib.load(path)
        self = cls(settings)
        self._word, self._char, self._model, self.model_version = data["word"], data["char"], data["model"], data["version"]
        return self

    # ------------------------------------------------------------------ prediction
    def _features(self, text: str):
        lowered = text.lower()
        return hstack([self._word.transform([lowered]), self._char.transform([lowered])]).tocsr()

    def predict(self, text: str) -> Classification:
        if self._model is None:
            raise RuntimeError("classifier is not trained or loaded")
        probs = self._model.predict_proba(self._features(text))[0]
        scores = {c: 0.0 for c in _CATEGORIES}
        scores.update({str(cls_): float(p) for cls_, p in zip(self._model.classes_, probs)})
        ranked = sorted(scores.values(), reverse=True)
        top = max(scores, key=scores.get)
        category = Category(top)
        return Classification(category=category, confidence=ranked[0], margin=ranked[0] - ranked[1], scores=scores,
                              intent=self._intent(category, text), top_terms=self._top_terms(text, top),
                              model_version=self.model_version)

    def _top_terms(self, text: str, label: str, limit: int = 5) -> list[str]:
        """Words of the text whose learned weight pushes towards `label` most (the explanation shown to the agent)."""
        if label not in self._model.classes_:
            return []
        row = int(list(self._model.classes_).index(label))
        vocab = self._word.vocabulary_
        n_word = len(vocab)
        weights = self._model.coef_[row] if len(self._model.classes_) > 2 else self._model.coef_[0] * (1 if row == 1 else -1)
        scored = {}
        for token in _WORDS.findall(text.lower()):
            idx = vocab.get(token)
            if token in ENGLISH_STOP_WORDS and token not in _NEGATIONS:
                continue  # 'but', 'is' carry no meaning for the agent reading the explanation
            if idx is not None and idx < n_word and weights[idx] > 0:
                scored[token] = max(scored.get(token, 0.0), float(weights[idx]))
        return [t for t, _ in sorted(scored.items(), key=lambda kv: -kv[1])[:limit]]

    # ------------------------------------------------------------------ rules (transparent, no ML)
    @staticmethod
    def _intent(category: Category, text: str) -> str:
        if category != Category.NETWORK:
            return _INTENT_BY_CATEGORY[category]
        words = set(_WORDS.findall(text.lower()))
        if words & {"slow", "speed"}:
            return "slow_speed"
        if words & _NEGATIONS and words & _SERVICE_WORDS:
            return "no_service"
        return "network_issue"

    def assess_urgency(self, category: Category, text: str, related_count: int) -> UrgencyAssessment:
        level = _BASE_URGENCY[category]
        reasons = [f"base_{category.value.lower()}"]
        lowered = text.lower()
        hit = next((s for s in _SIGNALS if s in lowered), None)
        if hit:
            level = _LEVELS[min(_LEVELS.index(level) + 1, 2)]
            reasons.append(f"signal:{hit}")
        escalation = next((s for s in _ESCALATION if s in lowered), None)
        if escalation:
            level = Urgency.HIGH
            reasons.append(f"escalation:{escalation}")
        if related_count >= 3:  # NFR: a cluster of similar complaints is the strongest urgency signal we have
            level = Urgency.HIGH
            reasons.append("related_incident_count>=3")
        return UrgencyAssessment(urgency=level, reasons=reasons)
