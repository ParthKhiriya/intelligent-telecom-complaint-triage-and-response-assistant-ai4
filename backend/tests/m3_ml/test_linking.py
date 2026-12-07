# Owner: M3 (ML)
"""Duplicate and incident linking. Embeddings are hand-made unit vectors so the cosine is known exactly:
A=[1,0,0]; B=[0.8,0.6,0] has cosine 0.8 with A; C=[0.9,0.4359,0] has cosine 0.9 with A; D=[0,1,0] has cosine 0 with A."""
from datetime import timedelta

import pytest

from app.domain.enums import Category, IncidentStatus, LinkType, Service
from app.domain.models import Candidate, Incident, Link
from app.triage.linking import DuplicateDetector, IncidentService
from tests.conftest import FROZEN_NOW
from tests.fakes import make_complaint, new_id

A, B, C, D = [1.0, 0.0, 0.0], [0.8, 0.6, 0.0], [0.9, 0.43589, 0.0], [0.0, 1.0, 0.0]
X = [0.6, 0.8, 0.0]  # cosine 0.6 with A: below the semantic threshold (0.70), above the related one (0.45)


@pytest.fixture
def detector(settings):
    return DuplicateDetector(settings)


def cand(category=Category.NETWORK, **kw) -> Candidate:
    return Candidate(make_complaint(**kw), category)


def new(**kw):
    return make_complaint(**kw)


def types(links):
    return [l.link_type for l in links]


def test_same_customer_same_text_is_an_exact_duplicate(detector):
    old = cand(customer_ref="CUST-1", text_hash="same", embedding=A, received_at=FROZEN_NOW - timedelta(hours=2))
    links = detector.find_links(new(customer_ref="CUST-1", text_hash="same", embedding=A), Category.NETWORK, [old])
    assert types(links) == [LinkType.EXACT_DUPLICATE] and links[0].related_complaint_id == old.complaint.id
    assert links[0].reason


def test_exact_duplicate_outside_the_72_hour_window_is_ignored(detector):
    old = cand(customer_ref="CUST-1", text_hash="same", embedding=A, received_at=FROZEN_NOW - timedelta(hours=80))
    assert LinkType.EXACT_DUPLICATE not in types(detector.find_links(new(customer_ref="CUST-1", text_hash="same", embedding=A), Category.NETWORK, [old]))


def test_same_customer_similar_text_is_a_semantic_duplicate(detector):
    old = cand(customer_ref="CUST-1", text_hash="a", embedding=A)
    links = detector.find_links(new(customer_ref="CUST-1", text_hash="b", embedding=C), Category.NETWORK, [old])
    assert types(links) == [LinkType.SEMANTIC_DUPLICATE] and links[0].similarity == pytest.approx(0.9, abs=0.01)


def test_same_customer_below_the_threshold_is_not_linked(detector):
    old = cand(customer_ref="CUST-1", text_hash="a", embedding=A)
    assert detector.find_links(new(customer_ref="CUST-1", text_hash="b", embedding=X), Category.NETWORK, [old]) == []  # cosine 0.6 < 0.70


def test_different_customers_same_place_and_problem_are_a_related_incident(detector):
    old = cand(customer_ref="CUST-1", text_hash="a", embedding=A, reported_at=FROZEN_NOW - timedelta(minutes=30))
    links = detector.find_links(new(customer_ref="CUST-2", text_hash="b", embedding=B, reported_at=FROZEN_NOW), Category.NETWORK, [old])
    assert types(links) == [LinkType.RELATED_INCIDENT] and links[0].similarity == pytest.approx(0.8)


def test_hard_negative_different_category_is_never_linked(detector):
    """Same words, same place, similar embedding, but a different problem (see sample complaint D-5)."""
    old = cand(category=Category.RECHARGE, customer_ref="CUST-1", text_hash="a", embedding=B)
    assert detector.find_links(new(customer_ref="CUST-2", text_hash="b", embedding=A), Category.NETWORK, [old]) == []


@pytest.mark.parametrize("label,old_kw,new_kw", [
    ("different location", dict(location_norm="jodhpur/paota"), {}),
    ("new complaint has no location", {}, dict(location_norm=None, location_raw=None)),
    ("outside the 6 hour window", dict(reported_at=FROZEN_NOW - timedelta(hours=7)), {}),
    ("different service", dict(service=Service.BROADBAND), {}),
])
def test_related_incident_gates(detector, label, old_kw, new_kw):
    old = cand(customer_ref="CUST-1", text_hash="a", embedding=A, **old_kw)
    fresh = new(customer_ref="CUST-2", text_hash="b", embedding=B, reported_at=FROZEN_NOW, **new_kw)
    assert detector.find_links(fresh, Category.NETWORK, [old]) == [], label


def test_missing_embedding_does_not_crash_and_semantic_links_are_skipped(detector):
    old = cand(customer_ref="CUST-1", text_hash="a", embedding=None)
    assert detector.find_links(new(customer_ref="CUST-1", text_hash="b", embedding=A), Category.NETWORK, [old]) == []


def test_thresholds_come_from_settings(settings):
    lenient = DuplicateDetector(settings.model_copy(update={"semantic_dup_threshold": 0.55}))
    old = cand(customer_ref="CUST-1", text_hash="a", embedding=A)
    assert types(lenient.find_links(new(customer_ref="CUST-1", text_hash="b", embedding=X), Category.NETWORK, [old])) == [LinkType.SEMANTIC_DUPLICATE]


# ------------------------------------------------------------------ IncidentService
def related(n):
    return [Link(new_id(), LinkType.RELATED_INCIDENT, 0.8, "same area") for _ in range(n)]


@pytest.fixture
def planner(settings):
    return IncidentService(settings)


def test_two_related_complaints_plus_the_new_one_create_a_suspected_incident(planner):
    fresh = new(customer_ref="CUST-9", embedding=A)
    plan = planner.plan(fresh, Category.NETWORK, related(2), None)
    assert plan.action == "create" and plan.incident.status == IncidentStatus.SUSPECTED
    assert plan.incident.complaint_count == 3 and plan.incident.service == fresh.service
    assert plan.incident.location_norm == fresh.location_norm and plan.incident.category == Category.NETWORK


def test_a_single_related_complaint_is_not_an_incident_yet(planner):
    assert planner.plan(new(), Category.NETWORK, related(1), None).action == "none"


def test_duplicates_do_not_count_towards_an_incident(planner):
    dup_links = [Link(new_id(), LinkType.SEMANTIC_DUPLICATE, 0.9, "same customer") for _ in range(3)]
    assert planner.plan(new(), Category.NETWORK, dup_links, None).action == "none"


def test_an_existing_open_incident_is_joined(planner):
    existing = Incident(id=new_id(), category=Category.NETWORK, service=Service.MOBILE_DATA, location_norm="jodhpur/sardarpura",
                        status=IncidentStatus.SUSPECTED, complaint_count=3, first_seen_at=FROZEN_NOW, last_seen_at=FROZEN_NOW)
    plan = planner.plan(new(), Category.NETWORK, related(1), existing)
    assert plan.action == "attach" and plan.incident.id == existing.id
