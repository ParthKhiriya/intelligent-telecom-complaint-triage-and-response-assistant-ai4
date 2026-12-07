# Owner: M4 (Safety)
from dataclasses import replace
from datetime import datetime, timedelta

import pytest

from app.domain.enums import Category, Service
from app.triage.retrieval import EvidenceRetriever
from tests.fakes import IST

AT = datetime(2026, 12, 7, 9, 0, tzinfo=IST)  # inside the BUL-JDH-03 window (07:00-13:00)
QUERY = "no internet since morning, mobile data not working"


@pytest.fixture
def retrieve(settings, knowledge_items, fake_embedder):
    def run(*, text=QUERY, category=Category.NETWORK, service=Service.MOBILE_DATA, location="jodhpur/sardarpura", at=AT,
            items=None, config=settings):
        retriever = EvidenceRetriever(config, items if items is not None else knowledge_items)
        return retriever.retrieve(fake_embedder.embed([text])[0].tolist(), category, service, location, at)
    return run


def test_finds_the_bulletin_and_the_faq_but_never_the_traps(retrieve):
    ids = [e.id for e in retrieve()]
    assert "BUL-JDH-03" in ids and "FAQ-NET-02" in ids
    assert "FAQ-NET-99" not in ids  # unapproved
    assert "BUL-JDH-01" not in ids  # expired
    assert "BUL-DEL-02" not in ids  # another city


def test_results_are_ranked_and_scored(retrieve):
    results = retrieve()
    scores = [e.score for e in results]
    assert scores == sorted(scores, reverse=True) and all(0.35 <= s <= 1.0001 for s in scores)
    assert all(e.title and 0 < len(e.snippet) <= 160 for e in results)


def test_category_filter_keeps_recharge_articles_out_of_a_network_search(retrieve):
    assert not [e for e in retrieve() if e.id.startswith(("FAQ-RCH", "FAQ-BIL", "FAQ-ACT"))]


def test_bulletin_window_is_respected(retrieve):
    assert "BUL-JDH-03" not in [e.id for e in retrieve(at=AT.replace(hour=6))]    # before 07:00
    assert "BUL-JDH-03" not in [e.id for e in retrieve(at=AT.replace(hour=14))]   # after 13:00


def test_area_specific_items_need_a_matching_location(retrieve):
    assert "BUL-JDH-03" not in [e.id for e in retrieve(location=None)]
    assert "BUL-JDH-03" not in [e.id for e in retrieve(location="jodhpur/paota")]
    assert "FAQ-NET-02" in [e.id for e in retrieve(location=None)]  # general FAQ still applies


def test_city_level_item_matches_every_area_of_that_city(retrieve, knowledge_items):
    city_item = replace(next(k for k in knowledge_items if k.id == "BUL-JDH-01"),
                        valid_from=AT - timedelta(hours=1), valid_to=AT + timedelta(hours=1))
    assert "BUL-JDH-01" in [e.id for e in retrieve(items=[city_item], location="jodhpur/paota")]
    assert "BUL-JDH-01" not in [e.id for e in retrieve(items=[city_item], location="jaipur/malviya nagar")]


def test_unrelated_query_scores_below_the_minimum_and_returns_nothing(retrieve):
    assert retrieve(text="recharge payment upi plan credited") == []


def test_top_k_comes_from_settings(retrieve, settings):
    one = retrieve(config=settings.model_copy(update={"evidence_top_k": 1}))
    assert len(one) == 1


def test_no_query_vector_means_no_evidence(settings, knowledge_items):
    retriever = EvidenceRetriever(settings, knowledge_items)
    assert retriever.retrieve(None, Category.NETWORK, Service.MOBILE_DATA, "jodhpur", AT) == []
