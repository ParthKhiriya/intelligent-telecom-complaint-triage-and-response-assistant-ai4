# Owner: M1 (Platform)
"""The shared contracts and test helpers work, so every member can rely on them."""
import numpy as np

from app.domain.enums import ActionCode, Category, IncidentStatus
from app.ml.embedder import Embedder
from tests.fakes import FailingProvider, FakeEmbedder, ScriptedProvider, make_classification, make_complaint, make_triage


def test_there_are_exactly_five_categories():
    assert {c.value for c in Category} == {"Network", "Billing", "Recharge", "Activation", "Other"}


def test_no_action_can_promise_money_or_change_an_account():
    for code in ActionCode:
        assert not any(word in code.value for word in ("REFUND", "CREDIT", "COMPENSAT", "PLAN_CHANGE"))


def test_system_cannot_confirm_an_outage_by_default():
    assert IncidentStatus.SUSPECTED.value == "suspected"


def test_fake_embedder_is_a_valid_embedder_with_unit_vectors():
    emb = FakeEmbedder()
    assert isinstance(emb, Embedder)
    vecs = emb.embed(["no internet since morning", "recharge done but plan not active"])
    assert vecs.shape == (2, emb.dim)
    assert np.allclose(np.linalg.norm(vecs, axis=1), 1.0)


def test_fake_embedder_similarity_follows_topic():
    emb = FakeEmbedder()
    a, b, c = emb.embed(["internet not working", "4g signal data down", "recharge plan not credited"])
    assert float(a @ b) > 0.9 > float(a @ c)


def test_fake_providers_follow_the_llm_contract():
    from app.llm.base import LLMError, LLMProvider
    assert isinstance(FailingProvider(), LLMProvider) and isinstance(ScriptedProvider("hi"), LLMProvider)
    assert ScriptedProvider("hi").generate(None, 1.0) == "hi"
    import pytest
    with pytest.raises(LLMError):
        FailingProvider().generate(None, 1.0)


def test_builders_produce_consistent_objects():
    c = make_complaint(customer_ref="CUST-1234")
    assert c.customer_ref == "CUST-1234" and c.version == 1 and c.received_at.tzinfo is not None
    cls = make_classification(Category.RECHARGE, 0.8)
    assert abs(sum(cls.scores.values()) - 1.0) < 1e-9 and cls.category == Category.RECHARGE
    assert make_triage(c.id).complaint_id == c.id
