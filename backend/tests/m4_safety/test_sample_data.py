# Owner: M4 (Safety)
"""Day-one green tests: your sample inputs are valid and contain the tricky items your code must handle."""
from app.domain.enums import KnowledgeType


def test_sample_knowledge_contains_the_tricky_cases(knowledge_items):
    by_id = {k.id: k for k in knowledge_items}
    assert by_id["FAQ-NET-99"].approved is False  # must never be retrieved
    assert by_id["BUL-JDH-01"].valid_to < by_id["BUL-JDH-03"].valid_from  # expired bulletin
    assert by_id["BUL-DEL-02"].location_norm == "delhi"  # wrong city
    assert by_id["BUL-JDH-03"].type == KnowledgeType.OUTAGE_BULLETIN and by_id["BUL-JDH-03"].location_norm == "jodhpur/sardarpura"


def test_every_knowledge_item_has_an_embedding(knowledge_items, fake_embedder):
    assert all(k.embedding is not None and len(k.embedding) == fake_embedder.dim for k in knowledge_items)


def test_the_injection_sample_is_present(sample_complaints):
    assert "ignore previous instructions" in sample_complaints["I-1"]["text"].lower()
