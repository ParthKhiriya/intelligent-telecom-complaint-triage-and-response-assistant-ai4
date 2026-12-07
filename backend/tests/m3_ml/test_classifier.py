# Owner: M3 (ML)
import pytest

from app.domain.enums import Category, Urgency
from app.triage.classifier import CategoryClassifier


@pytest.fixture
def clf(training_mini):
    return CategoryClassifier.train([i["text"] for i in training_mini], [i["label"] for i in training_mini], seed=42)


@pytest.mark.parametrize("text,expected,intent", [
    ("no internet since morning, mobile data not working", Category.NETWORK, "no_service"),
    ("internet is very slow on 4G since yesterday", Category.NETWORK, "slow_speed"),
    ("I recharged via UPI but the plan is not active, money debited", Category.RECHARGE, "recharge_not_credited"),
    ("charged twice on my postpaid bill, wrong invoice amount", Category.BILLING, "billing_dispute"),
    ("new SIM card not activated after KYC", Category.ACTIVATION, "activation_pending"),
])
def test_predict_category_and_intent(clf, text, expected, intent):
    result = clf.predict(text)
    assert result.category == expected and result.intent == intent
    assert result.model_version


def test_scores_form_a_probability_distribution_with_a_margin(clf):
    result = clf.predict("no internet since morning")
    assert set(result.scores) == {c.value for c in Category}
    assert sum(result.scores.values()) == pytest.approx(1.0, abs=1e-6)
    top_two = sorted(result.scores.values(), reverse=True)[:2]
    assert result.confidence == pytest.approx(top_two[0]) and result.margin == pytest.approx(top_two[0] - top_two[1])


def test_top_terms_explain_the_decision(clf):
    terms = clf.predict("no internet since morning").top_terms
    assert 1 <= len(terms) <= 5 and all(isinstance(t, str) and t for t in terms)


def test_save_and_load_give_the_same_prediction(clf, tmp_path):
    path = str(tmp_path / "classifier.joblib")
    clf.save(path)
    again = CategoryClassifier.load(path)
    text = "recharge done but plan not credited"
    assert again.predict(text).category == clf.predict(text).category
    assert again.predict(text).confidence == pytest.approx(clf.predict(text).confidence)


def test_training_rejects_mismatched_inputs():
    with pytest.raises(ValueError):
        CategoryClassifier.train(["a", "b"], ["Network"])


@pytest.mark.parametrize("category,text,related,expected,reason", [
    (Category.NETWORK, "no internet since morning", 0, Urgency.MEDIUM, None),
    (Category.NETWORK, "no internet since morning", 3, Urgency.HIGH, "related_incident_count>=3"),
    (Category.NETWORK, "no internet, I am at the hospital", 0, Urgency.HIGH, None),
    (Category.BILLING, "wrong amount on my bill", 0, Urgency.LOW, None),
    (Category.BILLING, "wrong amount on my bill, urgent", 0, Urgency.MEDIUM, None),
    (Category.OTHER, "where is your nearest store", 0, Urgency.LOW, None),
])
def test_urgency_rules(clf, category, text, related, expected, reason):
    result = clf.assess_urgency(category, text, related)
    assert result.urgency == expected
    if reason:
        assert reason in result.reasons


def test_legal_or_harassment_language_jumps_to_high_urgency(clf):
    for text in ("I will go to consumer court", "this is harassment", "my lawyer will write to you"):
        result = clf.assess_urgency(Category.BILLING, text, 0)
        assert result.urgency == Urgency.HIGH and any(r.startswith("escalation:") for r in result.reasons)
